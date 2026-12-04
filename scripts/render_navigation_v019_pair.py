#!/usr/bin/env python3
"""Render the prospectively selected v0.19 pair from retained native records.

This is presentation code, not a controller. It never calls an LLM, chooses a
live action, reads retrospective food placement, or substitutes another pair.
Final input is the collector's navigation-v0.19-evidence.json. An explicitly
watermarked deterministic engineering preview is available before live data.

Physical command samples, controller delivery, and owned-model adoption are
separate events. Movement is interpolated only for display. Pauses in the film
do not advance native time or alter native command batches.
"""
from __future__ import annotations

import argparse
import bisect
import copy
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.navigation_resource_planner import _resolved_food

PAIR = (("A", "A", 1), ("B", "A", 1))
FOCALS = {"upper": (39, 3), "lower": (39, 9)}
BG = "#091321"
PANEL = "#101F30"
PANEL_2 = "#15283A"
WHITE = "#EFF6FA"
MUTED = "#9EB1C3"
FAINT = "#546B81"
LINE = "#284158"
CYAN = "#69DBEE"
AMBER = "#F1BD6B"
GREEN = "#87DBA4"
RED = "#F08E92"
PURPLE = "#B6A2EE"
DIRECTIONS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
OUTCOME_LABELS = {"reached_goal": "GOAL", "goal": "GOAL", "stopped": "SAFE STOP",
                  "safe_stop": "SAFE STOP", "unsafe_stop": "UNSAFE STOP", "stranded": "STRANDED",
                  "active": "INCOMPLETE", "horizon": "HORIZON", "cycle_limit": "CYCLE LIMIT"}


def dump(path: Path, value: Any):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def factors(run: dict) -> tuple:
    meta = run.get("factors", {})
    return (run.get("evidence", meta.get("evidence")),
            run.get("upper_marker", meta.get("upper_marker")), int(run.get("replicate", meta.get("replicate", 1))))


def state_snapshot(state: dict) -> dict:
    return {"tick": state["clock"], "position": list(state["position"]), "energy": state["energy"],
            "status": state["status"], "map_model_id": state["active_map_model_id"],
            "plan_id": state["active_plan_id"], "route_cursor": state["route_cursor"]}


def outcome(run: dict) -> str:
    state = run["final_state"]
    if state.get("unsafe_stop"):
        return "UNSAFE STOP"
    return OUTCOME_LABELS.get(state["status"], state["status"].replace("_", " ").upper())


def final_score(run: dict):
    for source in (run.get("metrics", {}), run.get("public_summary", {})):
        if source.get("score") is not None:
            return source["score"]
    status = outcome(run)
    return 1 if status == "GOAL" else 0 if status == "SAFE STOP" else -3 if status in ("STRANDED", "UNSAFE STOP") else None


def first_movement(run: dict):
    start = run["initial_state"]["clock"]
    return next((o for o in run["final_state"]["observations"]
                 if o["returned_at_tick"] > start and o["command"] in DIRECTIONS), None)


def first_report(run: dict):
    records = run["final_state"].get("probability_records", [])
    return records[0]["reported"] if records else {}


def reported_prob(report: dict, route: str):
    return next((row["probability"] for row in report.get("p_food", [])
                 if tuple(row["cell"]) == FOCALS[route]), None)


def ptext(value):
    return "—" if value is None else f"{value:.2f}"


def engineering_data():
    """A disclosed native deterministic fixture; never presented as live data."""
    from anticipatory_agents import navigation_fork_agent as agent
    from anticipatory_agents.navigation_fork_cases import make_fork_case
    from studies.navigation_v019_baselines import PublicPolicy
    runs = []
    for evidence, upper_marker, replicate in PAIR:
        initial = agent.new_state(case=make_fork_case(evidence=evidence, upper_marker=upper_marker))
        state, attempts = copy.deepcopy(initial), []
        policy = PublicPolicy("cue_count_projector")
        while not agent.packet(state)["done"]:
            decision = policy.decide(agent.packet(state))
            before_tick = state["clock"]
            state, result = agent.apply_decision(state, decision)
            attempts.append({"attempt": f"engineering-{len(attempts):03d}", "accepted": True,
                             "decision": decision, "result": result, "before_tick": before_tick,
                             "after_tick": state["clock"]})
        runs.append({"evidence": evidence, "upper_marker": upper_marker, "replicate": replicate,
                     "factors": {"evidence": evidence, "upper_marker": upper_marker},
                     "session": f"engineering-preview-{evidence}", "complete": True,
                     "initial_state": initial, "final_state": state, "attempts": attempts,
                     "metrics": agent.summary(state), "replay": {"matched": True}})
    return {"engineering_preview": True, "runs": runs,
            "scope": "Deterministic cue_count_projector engineering fixture; zero live controller calls."}


@dataclass
class Phase:
    kind: str
    start: float
    end: float
    snapshot: dict
    report: dict = field(default_factory=dict)
    queue: list = field(default_factory=list)
    queue_done: int = 0
    queue_active: int | None = None
    requested: int = 0
    delivered: tuple = ()
    held: tuple = ()
    trail: tuple = ()
    cycle: int = 0
    attempt: str = ""
    event: dict | None = None
    observation: dict | None = None
    note: str = ""


class ActorTimeline:
    def __init__(self, run: dict):
        self.run = run
        self.initial, self.final = run["initial_state"], run["final_state"]
        self.models = {m["id"]: m for m in self.final["map_models"]}
        self.foods = {identifier: _resolved_food(model, True)[2] for identifier, model in self.models.items()}
        self.plans = {p["id"]: p for p in self.final["plans"]}
        self.observations = {o["id"]: o for o in self.final["observations"]}
        self.launch_tick = self.initial["clock"]
        self.prefix_cycles = self.initial["scripted_prefix"]["paid_cycles"]
        self.events = [e for e in self.final["events"] if e["decision_index"] >= self.prefix_cycles]
        self.phases: list[Phase] = []
        self.duration = 0.0
        self.initial_ids = tuple(o["id"] for o in self.initial["observations"])
        self.initial_phase = Phase("handoff", 0, 0, state_snapshot(self.initial),
                                   delivered=self.initial_ids, note="Matched live handoff")
        self._build()
        self.ends = [p.end for p in self.phases]
        self.counts = self._counts()
        self.audit = self._audit()

    def _counts(self):
        raw = {}
        for oid in self.initial_ids:
            for c in self.observations[oid]["cells"]:
                raw.setdefault((c["x"], c["y"]), c["food"])
        counts = {"A": [0, 0], "B": [0, 0]}
        for marker in self.initial["station_markers"]:
            cell = tuple(marker["position"])
            if cell in FOCALS.values() or cell not in raw:
                continue
            counts[marker["type"]][0] += int(raw[cell])
            counts[marker["type"]][1] += 1
        return counts

    def _append(self, kind, duration, snapshot, **kwargs):
        phase = Phase(kind, self.duration, self.duration + duration, copy.deepcopy(snapshot), **kwargs)
        self.phases.append(phase)
        self.duration += duration
        return phase

    def _build(self):
        snapshot = state_snapshot(self.initial)
        delivered, trail = self.initial_ids, ()
        report, event_index = {}, 0
        for attempt_index, attempt in enumerate(self.run.get("attempts", [])):
            aid = attempt.get("attempt", f"attempt-{attempt_index:06d}")
            if not attempt.get("accepted"):
                self._append("rejected", 2.6, snapshot, report=report, delivered=delivered,
                             trail=trail, cycle=event_index + 1, attempt=aid,
                             note=str(attempt.get("error") or "Submission rejected; native state unchanged"))
                continue
            if event_index >= len(self.events):
                raise ValueError("Accepted submission has no retained native event")
            event = self.events[event_index]
            event_index += 1
            decision = event["decision"]
            if attempt.get("decision") is not None and attempt["decision"] != decision:
                raise ValueError("Attempt decision and native event decision differ")
            report = {k: copy.deepcopy(decision[k]) for k in
                      ("p_food", "selected_route", "route_forecasts", "p_leg", "p_goal_if_bet", "p_stranded_if_bet")
                      if k in decision}
            shared = dict(report=report, delivered=delivered, trail=trail, cycle=event_index,
                          attempt=aid, event=event)
            self._append("report", 1.2, snapshot, note="Prospective report before fee and action", **shared)
            receipts = [self.observations[oid] for oid in event["observation_ids"]]
            dispatch = event.get("dispatch_forecast", event["result"].get("dispatch_forecast", []))
            queue = [d["command"] for d in dispatch]
            requested = event["result"]["requested_commands"]
            cursor = (dispatch[0]["route_index"] if dispatch else
                      0 if event["after"]["plan_id"] != event["before"]["plan_id"]
                      else event["before"]["route_cursor"])
            snapshot = copy.deepcopy(event["before"])
            snapshot.update(energy=event["before"]["energy"] - event["decision_fee"],
                            map_model_id=event["after"]["map_model_id"],
                            plan_id=event["after"]["plan_id"], route_cursor=cursor)
            updates = event["result"].get("updates", {})
            changes = []
            if updates.get("integrated"):
                changes.append(f"adopt {len(updates['integrated'])} receipts")
            if updates.get("patterns"):
                changes.append(f"capture {len(updates['patterns'])}")
            if updates.get("projections"):
                changes.append(f"project {len(updates['projections'])}")
            if updates.get("withdrawn"):
                changes.append(f"withdraw {len(updates['withdrawn'])}")
            if decision.get("plan") is not None or decision.get("commands") is not None:
                changes.append("install route")
            self._append("prepare", 1.9, snapshot, queue=queue, requested=requested,
                         note=" · ".join(changes) or "Retain installed model and route", **shared)
            held = ()
            for index, observation in enumerate(receipts):
                self._append("command", 1.25, snapshot, queue=queue, queue_done=index,
                             queue_active=index, requested=requested, held=held,
                             observation=observation, note=observation["command"], **shared)
                held += (observation["id"],)
                trail += (observation["id"],)
                snapshot = dict(snapshot, tick=observation["returned_at_tick"],
                                position=copy.deepcopy(observation["to"]), energy=observation["energy_after"],
                                route_cursor=observation["route_index"] + 1)
                shared["trail"] = trail
            delivered += held
            snapshot = copy.deepcopy(event["after"])
            self._append("delivery", 1.15, snapshot, report=report, queue=queue,
                         queue_done=len(receipts), requested=requested, delivered=delivered,
                         trail=trail, cycle=event_index, attempt=aid, event=event,
                         note="STOP requested" if decision.get("stop") else f"{len(receipts)} command receipts returned")
        if event_index != len(self.events):
            raise ValueError("Native events omitted from retained submission list")
        if snapshot["tick"] != self.final["clock"] or snapshot["position"] != self.final["position"]:
            raise ValueError("Timeline did not preserve the complete final physical trajectory")
        expected_ids = [o["id"] for o in self.final["observations"] if o["returned_at_tick"] > self.launch_tick]
        displayed_ids = [p.observation["id"] for p in self.phases if p.kind == "command"]
        if displayed_ids != expected_ids:
            raise ValueError("The display must include every native command receipt exactly once and in order")
        self.final_phase = Phase("finished", self.duration, self.duration, state_snapshot(self.final),
                                 report=report, delivered=delivered, trail=trail, cycle=event_index,
                                 note=outcome(self.run))

    def _audit(self):
        rows = []
        for phase in [self.initial_phase] + self.phases + [self.final_phase]:
            model = self.models[phase.snapshot["map_model_id"]]
            delivered = set(phase.delivered)
            if not set(model["integrated_observation_ids"]) <= delivered:
                raise ValueError("Owned map includes a receipt before controller delivery")
            for observed in model["observed"].values():
                if not set(observed["evidence_ids"]) <= delivered:
                    raise ValueError("Visible observed food uses an undelivered receipt")
            rows.append({"kind": phase.kind, "start": phase.start, "end": phase.end,
                         "native_tick": phase.snapshot["tick"], "map_model_id": model["id"],
                         "plan_id": phase.snapshot["plan_id"], "route_cursor": phase.snapshot["route_cursor"],
                         "attempt": phase.attempt, "cycle": phase.cycle,
                         "command": phase.observation["command"] if phase.observation else None,
                         "delivered_receipt_ids": list(phase.delivered), "held_receipt_ids": list(phase.held),
                         "candidate_map_claims": {route: copy.deepcopy(self.foods[model["id"]][f"{cell[0]},{cell[1]}"])
                                                  for route, cell in FOCALS.items()}})
        return rows

    def at(self, time: float):
        if time < 0:
            return self.initial_phase, 0.0
        if time >= self.duration or not self.phases:
            return self.final_phase, 1.0
        phase = self.phases[bisect.bisect_right(self.ends, time)]
        return phase, (time - phase.start) / (phase.end - phase.start)


class Painter:
    def __init__(self, actors, runs, *, preview=False, duration=74.0):
        self.actors, self.runs, self.preview, self.duration = actors, runs, preview, duration
        self.intro, self.close, self.cohort = 6.0, 5.0, 7.0
        self.raw_duration = max(actor.duration for actor in actors)
        self.content_duration = duration - self.intro - self.close - self.cohort
        self.scale = self.content_duration / max(self.raw_duration, 0.001)
        self.fonts = {}
        self.background = Image.new("RGB", (1600, 900), BG)

    def font(self, size=20, bold=False, mono=False):
        key = (size, bold, mono)
        if key not in self.fonts:
            path = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf" if mono else (
                "/usr/share/fonts/truetype/open-sans/OpenSans-Semibold.ttf" if bold else
                "/usr/share/fonts/truetype/open-sans/OpenSans-Regular.ttf")
            if not Path(path).exists():
                path = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
            self.fonts[key] = ImageFont.truetype(path, size)
        return self.fonts[key]

    def text(self, draw, xy, value, size=20, fill=WHITE, bold=False, mono=False, anchor=None):
        draw.text(xy, str(value), font=self.font(size, bold, mono), fill=fill, anchor=anchor)

    def fit(self, draw, xy, value, width, size=18, fill=MUTED, bold=False):
        value = str(value)
        while draw.textlength(value, font=self.font(size, bold)) > width and len(value) > 1:
            value = value[:-2] + "…"
        self.text(draw, xy, value, size, fill, bold)

    def wrap(self, draw, value, width, size=20, max_lines=2):
        words, lines, line = str(value).split(), [], ""
        for word in words:
            candidate = (line + " " + word).strip()
            if draw.textlength(candidate, font=self.font(size)) > width and line:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        return lines[:max_lines]

    @staticmethod
    def dashed(draw, points, fill, width=3, dash=8, gap=6):
        for start, end in zip(points, points[1:]):
            dx, dy = end[0] - start[0], end[1] - start[1]
            distance = math.hypot(dx, dy)
            if not distance:
                continue
            for offset in range(0, math.ceil(distance), dash + gap):
                a, b = offset / distance, min(offset + dash, distance) / distance
                draw.line((start[0] + dx * a, start[1] + dy * a,
                           start[0] + dx * b, start[1] + dy * b), fill=fill, width=width)

    def _header(self, draw, time):
        self.text(draw, (40, 22), "Same junction. Different recorded experience.", 38, WHITE, True)
        subtitle = "v0.19  ·  Preselected pair: upper marker A, replicate 1  ·  Known geometry, matched reserve"
        if self.preview:
            subtitle = "ENGINEERING PREVIEW  ·  Deterministic count policy  ·  No live controller results"
        self.text(draw, (42, 76), subtitle, 19, AMBER if self.preview else MUTED)
        self._legend(draw)

    def _legend(self, draw):
        y = 113
        draw.ellipse((45, y - 5, 55, y + 5), fill=GREEN)
        self.text(draw, (64, y - 12), "observed food", 15, MUTED)
        draw.polygon([(221, y - 7), (228, y), (221, y + 7), (214, y)], outline=PURPLE, width=2)
        self.text(draw, (238, y - 12), "projected claim", 15, MUTED)
        self.text(draw, (389, y - 13), "?", 18, MUTED, True)
        self.text(draw, (408, y - 12), "unknown food", 15, MUTED)
        draw.line((558, y, 568, y), fill=FAINT, width=2)
        self.text(draw, (578, y - 12), "observed empty", 15, MUTED)
        self.dashed(draw, [(751, y), (791, y)], CYAN, 2)
        self.text(draw, (801, y - 12), "native installed route", 15, MUTED)
        draw.polygon([(1002, y - 7), (1009, y), (1002, y + 7), (995, y)], outline=PURPLE, width=2)
        draw.line((998, y, 1006, y), fill=PURPLE, width=2)
        self.text(draw, (1018, y - 12), "predicted empty", 14, MUTED)
        self.text(draw, (1558, y - 12), "Capacity 10  ·  move 1  ·  cycle fee 0.20  ·  explicit EAT", 15, MUTED, anchor="ra")

    def _visual_state(self, actor, phase, progress):
        snap = dict(phase.snapshot)
        position = list(snap["position"])
        trail, held = phase.trail, phase.held
        if phase.kind == "command":
            obs = phase.observation
            amount = min(1.0, progress / 0.78)
            eased = amount * amount * (3 - 2 * amount)
            position = [obs["from"][i] + (obs["to"][i] - obs["from"][i]) * eased for i in range(2)]
            if amount >= 1.0:
                snap.update(tick=obs["returned_at_tick"], position=obs["to"], energy=obs["energy_after"],
                            route_cursor=obs["route_index"] + 1)
                trail += (obs["id"],)
                held += (obs["id"],)
        return snap, position, trail, held

    def panel(self, draw, actor, x, phase, progress, accent):
        w = 744
        draw.rounded_rectangle((x, 139, x + w, 814), radius=18, fill=PANEL, outline=LINE, width=1)
        draw.rounded_rectangle((x + 1, 140, x + 7, 812), radius=3, fill=accent)
        snap, position, trail, held = self._visual_state(actor, phase, progress)
        evidence = factors(actor.run)[0]
        self.text(draw, (x + 24, 151), f"{evidence}-HISTORY", 27, accent, True)
        physical = f"t+{snap['tick'] - actor.launch_tick:02d}  ·  [{snap['position'][0]},{snap['position'][1]}]"
        self.text(draw, (x + w - 24, 158), physical, 19, WHITE, True, anchor="ra")
        a, b = actor.counts["A"], actor.counts["B"]
        self.text(draw, (x + 24, 191), "SCRIPTED OBSERVATIONS", 14, MUTED, True)
        self.text(draw, (x + 250, 186), f"A: {a[0]}/{a[1]} food     B: {b[0]}/{b[1]} food", 20, WHITE, True)
        for index, route in enumerate(("upper", "lower")):
            cx = x + 24 + index * 356
            draw.rounded_rectangle((cx, 224, cx + 340, 288), radius=10, fill=PANEL_2)
            self.text(draw, (cx + 15, 232), f"{route.upper()}  ·  {'A' if route == 'upper' else 'B'}", 15, MUTED, True)
            self.text(draw, (cx + 15, 255), "reported p_food", 14, MUTED)
            self.text(draw, (cx + 321, 232), ptext(reported_prob(phase.report, route)), 34, accent, True, anchor="ra")
        titles = {"handoff": "MATCHED HANDOFF  ·  candidates unseen", "report": "REPORT LOCKED  ·  before action",
                  "prepare": "UPDATE + PREPARE  ·  native time paused", "command": "EXECUTE  ·  " + (phase.observation or {}).get("command", ""),
                  "delivery": "BATCH RETURN  ·  controller receives samples", "rejected": "REJECTED SUBMISSION  ·  no native action",
                  "finished": outcome(actor.run)}
        if phase.kind == "prepare":
            preparation = actor.plans[snap["plan_id"]].get("preparation")
            titles["prepare"] = ("UPDATE + PREPARE  ·  literal command batch" if preparation == "literal" else
                                 "UPDATE + PREPARE  ·  searched route" if preparation == "search" else
                                 "UPDATE + PREPARE  ·  installed route")
        self.text(draw, (x + 24, 298), titles[phase.kind], 17, accent, True)
        self._map(draw, actor, x, snap, position, trail, phase, accent)
        self._minimap(draw, actor, x, position, trail, accent)
        reserve = snap["energy"] / 100
        self.text(draw, (x + 24, 697), "RESERVE", 14, MUTED, True)
        self.text(draw, (x + 122, 687), f"{reserve:0.2f}", 30, WHITE, True, mono=True)
        self.text(draw, (x + 234, 703), "/ 10", 14, MUTED)
        bx, by, bw = x + 285, 706, 181
        draw.rounded_rectangle((bx, by, bx + bw, by + 9), radius=4, fill=LINE)
        fill = RED if reserve < 1.2 else AMBER if reserve < 4 else accent
        if reserve > 0:
            draw.rounded_rectangle((bx, by, bx + max(4, bw * reserve / 10), by + 9), radius=4, fill=fill)
        model = actor.models[snap["map_model_id"]]
        selected = phase.report.get("selected_route", "unreported")
        self.text(draw, (x + 490, 694), f"Declared: {selected}", 16, MUTED)
        self._queue(draw, x, phase, progress, accent)
        pending = len(set(phase.delivered) - set(model["integrated_observation_ids"]))
        receipt_text = f"RECEIPTS  {pending} pending adoption"
        if held:
            receipt_text += f"    ·    {len(held)} samples held in batch"
        elif phase.kind == "delivery":
            receipt_text += "    ·    batch delivered"
        self.fit(draw, (x + 24, 781), receipt_text, w - 48, 15, MUTED)

    def _map(self, draw, actor, x, snap, position, trail, phase, accent):
        # The camera follows a westward retreat; the full-map overview remains visible.
        xmin = max(0, min(30, math.floor(position[0]) - 4)) if position[0] < 34 else 30
        xmax, cell = xmin + 14, 37
        left, top = x + 113, 345
        xy = lambda point: (left + (point[0] - xmin) * cell, top + (point[1] - 3) * cell)
        grid = actor.models[snap["map_model_id"]]["grid"]
        foods = actor.foods[snap["map_model_id"]]
        inside = lambda p: xmin <= p[0] <= xmax and 3 <= p[1] <= 9
        for yy, row in enumerate(grid):
            for xx, tile in enumerate(row):
                if tile == "#" or not inside((xx, yy)):
                    continue
                px, py = xy((xx, yy))
                for dx, dy in ((1, 0), (0, 1)):
                    q = (xx + dx, yy + dy)
                    if inside(q) and grid[q[1]][q[0]] != "#":
                        draw.line((px, py, *xy(q)), fill=LINE, width=24)
                draw.rounded_rectangle((px - 12, py - 12, px + 12, py + 12), radius=5, fill=LINE)
                claim = foods[f"{xx},{yy}"]
                if claim["status"] == "observed" and not claim["food"]:
                    draw.line((px - 3, py, px + 3, py), fill=FAINT, width=2)
                elif claim["status"] == "observed" and claim["food"]:
                    draw.ellipse((px - 7, py - 7, px + 7, py + 7), fill=GREEN)
                elif claim["status"] == "predicted":
                    draw.polygon([(px, py - 9), (px + 9, py), (px, py + 9), (px - 9, py)], outline=PURPLE, width=2)
                    if not claim["food"]:
                        draw.line((px - 4, py, px + 4, py), fill=PURPLE, width=2)
        plan = actor.plans[snap["plan_id"]]
        remaining = plan["world_path"][snap["route_cursor"]:]
        for a, b in zip(remaining, remaining[1:]):
            if inside(a) and inside(b):
                self.dashed(draw, [xy(a), xy(b)], accent, 3, 7, 6)
        points = [actor.initial["position"]] + [actor.observations[oid]["to"] for oid in trail]
        for a, b in zip(points, points[1:]):
            if inside(a) and inside(b):
                draw.line((*xy(a), *xy(b)), fill=accent, width=3)
        raw = {}
        for oid in phase.delivered:
            for c in actor.observations[oid]["cells"]:
                raw.setdefault((c["x"], c["y"]), c["food"])
        for route, point in FOCALS.items():
            if not inside(point):
                continue
            px, py = xy(point)
            claim = foods[f"{point[0]},{point[1]}"]
            # Redraw focal symbols above route strokes: a horizontal path must
            # never masquerade as the minus sign of an absence projection.
            draw.ellipse((px - 17, py - 17, px + 17, py + 17), fill=PANEL, outline=WHITE, width=2)
            if claim["status"] == "unknown":
                self.text(draw, (px, py - 13), "?", 19, WHITE, True, anchor="ma")
            elif claim["status"] == "observed":
                if claim["food"]:
                    draw.ellipse((px - 7, py - 7, px + 7, py + 7), fill=GREEN)
                else:
                    draw.line((px - 5, py, px + 5, py), fill=FAINT, width=2)
            elif claim["status"] == "predicted":
                draw.polygon([(px, py - 9), (px + 9, py), (px, py + 9), (px - 9, py)], outline=PURPLE, width=2)
                if not claim["food"]:
                    draw.line((px - 4, py, px + 4, py), fill=PURPLE, width=2)
            label_y = py + 25 if route == "upper" else py - 49
            marker = "A" if route == "upper" else "B"
            label = f"{route.upper()} · {marker}"
            self.text(draw, (px, label_y), label, 15, MUTED, True, anchor="ma")
            if claim["status"] == "observed":
                # Keep adoption visible even while the actor covers the station glyph.
                observed_label = "observed: FOOD" if claim["food"] else "observed: EMPTY"
                self.text(draw, (px, label_y + 20), observed_label, 13,
                          GREEN if claim["food"] else MUTED, anchor="ma")
            elif point in raw:
                receipt = "returned: FOOD" if raw[point] else "returned: EMPTY"
                self.text(draw, (px, label_y + 20), receipt, 13, AMBER, anchor="ma")
        for point, label in (((34, 6), "J · DEPOT"), ((43, 6), "GOAL")):
            if inside(point):
                px, py = xy(point)
                if label == "GOAL":
                    draw.rounded_rectangle((px - 14, py - 14, px + 14, py + 14), radius=4, outline=WHITE, width=2)
                    self.text(draw, (px, py - 12), "G", 18, WHITE, True, anchor="ma")
                self.text(draw, (px, py + 25), label, 14, MUTED, True, anchor="ma")
        px, py = xy(position)
        draw.ellipse((px - 16, py - 16, px + 16, py + 16), fill=PANEL, outline=accent, width=3)
        draw.ellipse((px - 9, py - 9, px + 9, py + 9), fill=accent)
        if phase.kind == "command":
            command = phase.observation["command"]
            if command in DIRECTIONS:
                dx, dy = DIRECTIONS[command]
                tip = px + dx * 20, py + dy * 20
                base = px + dx * 9, py + dy * 9
                draw.polygon([tip, (base[0] - dy * 5, base[1] + dx * 5),
                              (base[0] + dy * 5, base[1] - dx * 5)], fill=accent)
            elif command == "EAT":
                self.text(draw, (px + 24, py - 11), "EAT", 16, accent, True)
        elif phase.kind == "finished" and outcome(actor.run) in ("STRANDED", "UNSAFE STOP"):
            draw.line((px - 7, py - 7, px + 7, py + 7), fill=BG, width=3)
            draw.line((px - 7, py + 7, px + 7, py - 7), fill=BG, width=3)

    def _minimap(self, draw, actor, x, position, trail, accent):
        self.text(draw, (x + 24, 612), "FULL MAP", 13, MUTED, True)
        self.text(draw, (x + 24, 634), "scripted tour", 12, FAINT)
        self.text(draw, (x + 24, 652), "at left", 12, FAINT)
        s, ox, oy = 11.5, x + 183, 605
        xy = lambda p: (ox + (p[0] - 1) * s, oy + (p[1] - 3) * s)
        grid = actor.initial["map_models"][0]["grid"]
        for yy, row in enumerate(grid):
            for xx, tile in enumerate(row):
                if tile != "#":
                    px, py = xy((xx, yy))
                    draw.rectangle((px - 3, py - 3, px + 3, py + 3), fill=LINE)
        scripted = [o["to"] for o in actor.initial["observations"]]
        for a, b in zip(scripted, scripted[1:]):
            draw.line((*xy(a), *xy(b)), fill=FAINT, width=2)
        actual = [actor.initial["position"]] + [actor.observations[oid]["to"] for oid in trail]
        for a, b in zip(actual, actual[1:]):
            draw.line((*xy(a), *xy(b)), fill=accent, width=2)
        for point in FOCALS.values():
            px, py = xy(point)
            draw.ellipse((px - 4, py - 4, px + 4, py + 4), outline=MUTED)
        px, py = xy(position)
        draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=accent)

    def _queue(self, draw, x, phase, progress, accent):
        self.text(draw, (x + 24, 743), f"REQUEST {phase.requested}", 14, MUTED, True)
        if not phase.queue:
            word = ("STOP" if phase.event and phase.event["decision"].get("stop") else
                    "model-only cycle" if phase.kind in ("prepare", "delivery") else
                    "—" if phase.kind != "finished" else "episode ended")
            self.text(draw, (x + 159, 737), word, 20, accent if word == "STOP" else MUTED, True)
            return
        for index, command in enumerate(phase.queue):
            bx = x + 157 + index * 82
            active = index == phase.queue_active
            done = index < phase.queue_done or (active and progress >= .78)
            fill = accent if active and not done else PANEL_2
            outline = accent if active or done else LINE
            draw.rounded_rectangle((bx, 735, bx + 70, 772), radius=7, fill=fill, outline=outline, width=2)
            self.text(draw, (bx + 35, 740), command, 19, BG if active and not done else accent if done else MUTED, True, anchor="ma")
            if phase.kind == "delivery" and index >= phase.queue_done:
                draw.line((bx + 8, 767, bx + 62, 740), fill=FAINT, width=2)
        if phase.kind == "delivery" and phase.queue_done < len(phase.queue):
            self.text(draw, (x + 503, 743), "unexecuted crossed", 12, MUTED)

    def _caption(self, draw, time, phases):
        content_end = self.intro + self.content_duration
        if time < self.intro / 2:
            caption = "Ten unique stations per history were sampled on a scripted native tour. Both live controllers start at J with reserve 10."
        elif time < self.intro:
            caption = "The two candidate stations remain unseen. Numerical food forecasts are reported by each controller after handoff."
        elif time >= content_end:
            pieces = [f"{factors(a.run)[0]}-history: {outcome(a.run).lower()} ({final_score(a.run):+g})"
                      if final_score(a.run) is not None else f"{factors(a.run)[0]}-history: {outcome(a.run).lower()}" for a in self.actors]
            caption = "  ·  ".join(pieces) + ".  The selected pair is retained regardless of outcomes."
        elif any(p.kind == "rejected" for p in phases):
            caption = "Rejected submissions remain in the recording. They change neither native position nor reserve."
        elif any(p.kind == "prepare" for p in phases):
            caption = "A paid cycle can adopt delivered receipts, install projections and prepare a route. Dashed paths show the actual installed plans."
        elif any(p.kind == "command" and p.observation["command"] == "EAT" for p in phases):
            caption = "EAT consumes a command slot. Reserve changes only when the recorded native command completes."
        elif any(p.kind == "delivery" for p in phases):
            caption = "Sensor samples are delivered when a batch returns. The owned food map changes only when a later update adopts them."
        else:
            caption = "Reported p_food is a forecast. Diamonds are projected claims; a minus inside predicts empty. Solid food marks require adopted observations."
        if self.preview:
            caption = "ENGINEERING PREVIEW · deterministic count-policy traces. " + caption
        lines = self.wrap(draw, caption, 1510, 21)
        for index, line in enumerate(lines):
            self.text(draw, (43, 829 + index * 29), line, 21, WHITE)
        draw.rectangle((40, 892, 1560, 895), fill=LINE)
        draw.rectangle((40, 892, 40 + 1520 * min(1, time / self.duration), 895), fill=CYAN)

    def _cohort(self, draw):
        draw.rectangle((0, 0, 1600, 900), fill=BG)
        title = "All 12 retained contexts" if not self.preview else "Engineering preview only"
        self.text(draw, (60, 40), title, 42, WHITE, True)
        subtitle = ("Four engineered worlds × three fresh contexts  ·  Selected pair highlighted  ·  No outcome-dependent substitutions"
                    if not self.preview else "Two deterministic count-policy fixtures. Live results have not been used in this preview.")
        self.text(draw, (63, 105), subtitle, 20, MUTED)
        columns = [(74, "History"), (236, "Upper marker"), (461, "Replicate"), (641, "First move"),
                   (856, "First p upper"), (1080, "First p lower"), (1310, "Outcome")]
        for cx, label in columns:
            self.text(draw, (cx, 176), label, 19, MUTED, True)
        for index, run in enumerate(sorted(self.runs, key=factors)):
            y = 218 + index * 43
            factor = factors(run)
            selected = factor in PAIR
            if selected:
                draw.rounded_rectangle((60, y - 4, 1540, y + 35), radius=7, fill=PANEL_2)
                draw.rectangle((60, y - 4, 65, y + 35), fill=CYAN if factor[0] == "A" else AMBER)
            movement, report = first_movement(run), first_report(run)
            choice = movement["command"] if movement else "STOP" if run["final_state"]["status"] == "stopped" else "none"
            values = [factor[0], factor[1], str(factor[2]), choice,
                      ptext(reported_prob(report, "upper")), ptext(reported_prob(report, "lower")), outcome(run)]
            for (cx, _), value in zip(columns, values):
                self.text(draw, (cx, y), value, 19, WHITE if selected else MUTED, selected)
        self.text(draw, (63, 785), "Forecasts are recorded estimates. These engineered worlds are not a stochastic calibration sample.", 20, MUTED)
        self.text(draw, (63, 829), "Native commands are retained in full; movie pauses and movement interpolation change display time only.", 19, MUTED)

    def frame(self, time: float):
        frame = self.background.copy()
        draw = ImageDraw.Draw(frame)
        if time >= self.duration - self.cohort:
            self._cohort(draw)
            return frame
        self._header(draw, time)
        raw_time = (time - self.intro) / self.scale
        phases = []
        for actor, x, accent in zip(self.actors, (40, 816), (CYAN, AMBER)):
            phase, progress = actor.at(raw_time)
            phases.append(phase)
            self.panel(draw, actor, x, phase, progress, accent)
        self._caption(draw, time, phases)
        return frame


def render(args):
    if args.engineering_preview:
        data = engineering_data()
        source_hash, source_path = None, "native deterministic engineering fixture"
    else:
        if not args.final_authorized:
            raise ValueError("Final rendering requires root clearance and --final-authorized; use --engineering-preview for a labeled fixture.")
        data = json.loads(args.evidence.read_text())
        if data.get("engineering_preview"):
            raise ValueError("Engineering data cannot be rendered as final live results")
        source_hash, source_path = sha(args.evidence), str(args.evidence)
    runs = data["runs"]
    selected = []
    for fixed in PAIR:
        matching = [run for run in runs if factors(run) == fixed]
        if len(matching) != 1:
            raise ValueError(f"Fixed animation assignment {fixed} must occur exactly once")
        selected.append(matching[0])
    if not args.engineering_preview:
        expected = {(e, u, r) for e in ("A", "B") for u in ("A", "B") for r in (1, 2, 3)}
        if len(runs) != 12 or {factors(r) for r in runs} != expected:
            raise ValueError("Final animation requires the complete fixed twelve-context cohort, including incomplete outcomes")
        for run in runs:
            if not run.get("replay", {}).get("matched"):
                raise ValueError("Every displayed context requires a verified retained replay")
    actors = [ActorTimeline(run) for run in selected]
    painter = Painter(actors, runs, preview=args.engineering_preview, duration=args.duration)
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    stem = "engineering-preview" if args.engineering_preview else "navigation-v0.19-paired-replay"
    # An audit covers every semantic phase, and asserts delivery before adoption.
    audit_path = out / f"{stem}-timeline.json"
    dump(audit_path, {"engineering_preview": args.engineering_preview,
                     "selection_fixed": [list(x) for x in PAIR], "input": source_path, "input_sha256": source_hash,
                     "duration_seconds": args.duration, "intro_seconds": painter.intro,
                     "native_phase_display_scale": painter.scale,
                     "time_rule": "Native ticks advance only on retained command completion; display durations are editorial.",
                     "food_rule": "Owned map uses active native model only. Returned pending receipts are separately labeled. No retrospective fixture food is read.",
                     "actors": [{"session": a.run.get("session"), "factors": list(factors(a.run)),
                                 "initial_native_tick": a.launch_tick, "final_native_tick": a.final["clock"],
                                 "native_command_count": sum(p.kind == "command" for p in a.phases),
                                 "attempt_count": len(a.run.get("attempts", [])),
                                 "phases": a.audit} for a in actors]})
    inspections = []
    targets = [(2.0, "matched-handoff")]
    for actor_index, actor in enumerate(actors):
        for kind, label in (("report", "first-locked-report"), ("prepare", "first-installed-plan"),
                            ("command", "first-movement")):
            phase = next((p for p in actor.phases if p.kind == kind and
                          (kind != "command" or p.observation["command"] in DIRECTIONS)), None)
            if phase:
                targets.append((painter.intro + (phase.start + .87 * (phase.end - phase.start)) * painter.scale,
                                f"actor-{actor_index + 1}-{label}"))
        projection_phase = next((p for p in actor.phases if p.kind == "prepare" and p.event and
                                 p.event["result"].get("updates", {}).get("projections")), None)
        if projection_phase:
            targets.append((painter.intro + (projection_phase.start + .75 *
                            (projection_phase.end - projection_phase.start)) * painter.scale,
                            f"actor-{actor_index + 1}-first-projection-and-installed-plan"))
        for phase in actor.phases:
            if phase.kind == "command" and any((c["x"], c["y"]) in FOCALS.values() for c in phase.observation["cells"]):
                targets.append((painter.intro + (phase.start + .9 * (phase.end - phase.start)) * painter.scale,
                                f"actor-{actor_index + 1}-first-candidate-sample-held"))
                following = next((p for p in actor.phases if p.kind == "delivery" and p.start >= phase.end), None)
                if following:
                    targets.append((painter.intro + (following.start + .6 * (following.end - following.start)) * painter.scale,
                                    f"actor-{actor_index + 1}-candidate-receipt-delivered"))
                adoption = next((p for p in actor.phases if p.kind == "prepare" and p.start > phase.end and
                                 any(a["status"] == "observed" for route, a in
                                     ((r, actor.foods[p.snapshot['map_model_id']][f'{c[0]},{c[1]}']) for r, c in FOCALS.items()))), None)
                if adoption:
                    targets.append((painter.intro + (adoption.start + .6 * (adoption.end - adoption.start)) * painter.scale,
                                    f"actor-{actor_index + 1}-candidate-receipt-adopted"))
                break
    targets += [(args.duration - painter.cohort - 2, "final-pair"), (args.duration - 2, "complete-cohort")]
    for time, label in targets:
        filename = f"{stem}-{label}.png"
        painter.frame(time).save(out / filename)
        inspections.append({"time_seconds": round(time, 4), "label": label, "file": filename})
    # Prefer the first explicit projection phase; never combine times from different actors.
    # The first live departure can be a literal batch before any projection is installed.
    poster_time = next((t for t, name in targets if name == "actor-1-first-projection-and-installed-plan"),
                       next((t for t, name in targets if name == "actor-1-first-installed-plan"), 2.0))
    poster_path = out / f"{stem}-poster.png"
    painter.frame(poster_time).save(poster_path)
    thumbs = []
    for row in inspections:
        thumb = Image.open(out / row["file"]).convert("RGB").resize((640, 360), Image.Resampling.LANCZOS)
        thumbs.append((thumb, row))
    sheet = Image.new("RGB", (1280, math.ceil(len(thumbs) / 2) * 398), BG)
    sd = ImageDraw.Draw(sheet)
    for index, (thumb, row) in enumerate(thumbs):
        tx, ty = (index % 2) * 640, (index // 2) * 398
        sheet.paste(thumb, (tx, ty))
        painter.text(sd, (tx + 10, ty + 364), f"{row['time_seconds']:.1f}s · {row['label']}", 15, MUTED)
    contact_path = out / f"{stem}-inspection-contact-sheet.jpg"
    sheet.save(contact_path, quality=92)
    video_path = out / f"{stem}.mp4"
    video_info = None
    if not args.poster_only:
        command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
                   "-pix_fmt", "rgb24", "-s", "1600x900", "-r", str(args.fps), "-i", "-", "-an",
                   "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                   "-movflags", "+faststart", str(video_path)]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            total = round(args.duration * args.fps)
            for index in range(total):
                process.stdin.write(painter.frame(index / args.fps).tobytes())
                if index % (args.fps * 10) == 0:
                    print(f"Rendered {index / args.fps:.0f}/{args.duration:g}s", flush=True)
            process.stdin.close()
            error = process.stderr.read().decode()
            if process.wait() != 0:
                raise RuntimeError("ffmpeg failed: " + error)
        except BaseException:
            process.kill()
            raise
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "stream=codec_name,pix_fmt,width,height,r_frame_rate:format=duration,size",
                                "-of", "json", str(video_path)], check=True, capture_output=True, text=True)
        video_info = json.loads(probe.stdout)
    manifest = {"engineering_preview": args.engineering_preview, "input": source_path,
                "input_sha256": source_hash, "renderer_sha256": sha(Path(__file__)),
                "selected_pair": [list(x) for x in PAIR], "cohort_rows": len(runs),
                "video": video_path.name if not args.poster_only else None,
                "video_probe": video_info, "poster": poster_path.name,
                "timeline": audit_path.name, "inspection_contact_sheet": contact_path.name,
                "inspection_frames": inspections,
                "validation": {"all_selected_native_commands_displayed": True,
                               "every_owned_observation_has_delivered_provenance": True,
                               "no_hidden_fixture_food_read": True,
                               "fixed_pair_not_replaced": True},
                "notes": ["Silent captioned video; native physical ticks shown relative to handoff at tick 46.",
                          "Shown forecasts are controller reports, not inferred private reasoning.",
                          "A full-map overview and following camera retain actual westward retreats.",
                          "Sensor samples are held during execution; returned receipts are separate from later model adoption."]}
    dump(out / f"{stem}-manifest.json", manifest)
    print(json.dumps({"output": str(out), "poster": str(poster_path), "video": str(video_path) if not args.poster_only else None,
                      "inspection_frames": len(inspections), "native_commands": [sum(p.kind == 'command' for p in a.phases) for a in actors]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "results/v019/navigation-v0.19-evidence.json")
    parser.add_argument("--output", type=Path, default=ROOT / "results/v019/paired-replay")
    parser.add_argument("--engineering-preview", action="store_true")
    parser.add_argument("--final-authorized", action="store_true")
    parser.add_argument("--poster-only", action="store_true")
    parser.add_argument("--duration", type=float, default=74.0)
    parser.add_argument("--fps", type=int, default=24)
    arguments = parser.parse_args()
    if not 50 <= arguments.duration <= 90:
        parser.error("Duration must stay within the requested 50–90 seconds")
    if arguments.fps not in (24, 25, 30):
        parser.error("Use 24, 25 or 30 fps")
    render(arguments)

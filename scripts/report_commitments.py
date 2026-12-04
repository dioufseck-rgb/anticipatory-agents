#!/usr/bin/env python3
"""Build an evidence-backed, offline report of the V0.12 walkthroughs.

This is a narrow structural audit, not a performance evaluation. Every result
is derived from saved public snapshots and common-bridge transcript artifacts.
Replay uses the existing bridge and does not perform fresh LLM inference.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("normal", "early_inputs", "review_cancelled")
NAMES = {"normal": "Expected sequence", "early_inputs": "Inputs arrive early",
         "review_cancelled": "Reviewer cancels"}
STATUS_NAMES = {"demonstrated": "Demonstrated", "represented": "Represented",
                "not_demonstrated": "Not demonstrated"}
RUBRIC = (
    ("future_present", "Future expectation and present choice"),
    ("world_self", "Environment and future self"),
    ("commitment_separation", "Plans and binding commitments"),
    ("lifecycle_separation", "Observation, adoption, planning, execution"),
    ("conditional_branch", "Conditional alternatives"),
    ("review_scope", "Review scope and artifact versions"),
    ("correction_provenance", "Correction and provenance"),
    ("common_replay", "Common interface and replay"),
)
PUBLIC_STORES = ("world_models", "self_models", "plans", "commitments", "commitment_events",
                 "components", "artifact_registry", "review_packets", "review_receipts", "verification_receipts",
                 "inputs", "observations", "work_log", "expectations", "memory", "events")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def as_list(value):
    return value if isinstance(value, list) else []


def as_dict(value):
    return value if isinstance(value, dict) else {}


def record_id(value):
    return as_dict(value).get("id")


def plan_in(snapshot):
    installed = snapshot.get("installed_plan")
    if isinstance(installed, dict):
        return installed
    return next((p for p in as_list(snapshot.get("plans"))
                 if p.get("id") == snapshot.get("active_plan_id")), {})


def active_models(snapshot):
    return {
        "environment": snapshot.get("active_world_model_id") or record_id(snapshot.get("owned_world_model")),
        "execution": snapshot.get("active_self_model_id") or record_id(snapshot.get("owned_self_model")),
    }


def clock_in(snapshot):
    return snapshot.get("clock")


def evidence_records(snapshot):
    records = []
    for name in ("observations", "work_log", "commitment_events", "review_receipts", "verification_receipts"):
        records.extend(as_list(snapshot.get(name)))
    return {r["id"]: r for r in records if isinstance(r, dict) and isinstance(r.get("id"), str)}


def cited_evidence(value):
    found = set()
    if isinstance(value, dict):
        ids = value.get("evidence_ids")
        if isinstance(ids, list):
            found.update(item for item in ids if isinstance(item, str))
        for item in value.values():
            found.update(cited_evidence(item))
    elif isinstance(value, list):
        for item in value:
            found.update(cited_evidence(item))
    return found


def source_label(path, root):
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


class Reader:
    def __init__(self, root):
        self.root = root
        self.sources = {}
        self.issues = []

    def read(self, path, *, required=True):
        label = source_label(path, self.root)
        try:
            raw = path.read_bytes()
            value = json.loads(raw)
            self.sources[label] = {"path": label, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            return value
        except (OSError, UnicodeError, ValueError) as error:
            if required:
                self.issues.append({"source": label, "error": str(error)})
            return None


def reference(path, root, *, record=None, field=None):
    result = {"source": source_label(path, root)}
    if record is not None:
        result["record_id"] = record
    if field is not None:
        result["field"] = field
    return result


def check(identifier, status, explanation, evidence=(), limits=None):
    result = {"id": identifier, "title": dict(RUBRIC)[identifier], "status": status,
              "explanation": explanation, "evidence": list(evidence)}
    if limits:
        result["limits"] = limits
    return result


def replay_session(session, enabled):
    if not enabled:
        return {"verified": False, "reason": "Replay was skipped by request.", "fresh_llm_inference": False}
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from anticipatory_agents.bridge import replay
        result = replay(session)
        return {"verified": True, **result}
    except Exception as error:
        return {"verified": False, "reason": f"{type(error).__name__}: {error}", "fresh_llm_inference": False}


def load_session(session, scenario, root, *, verify_replay=True):
    reader = Reader(root)
    episode_path = session / "public/episode.json"
    episode = as_dict(reader.read(episode_path))
    final_request = as_dict(reader.read(session / "public/request.json"))
    organization = as_dict(reader.read(session / "public/organization.json"))
    attempts = []
    for number, directory in enumerate(sorted((session / "transcript").glob("attempt-*"))):
        if not directory.is_dir():
            continue
        if directory.name != f"attempt-{number:06d}":
            reader.issues.append({"source": source_label(directory, root), "error": "Noncontiguous attempt sequence."})
        request = as_dict(reader.read(directory / "request.json"))
        result = as_dict(reader.read(directory / "result.json"))
        metadata = as_dict(reader.read(directory / "metadata.json"))
        decision = reader.read(directory / "decision.json", required=False)
        if not isinstance(decision, dict):
            decision = {}
        raw_response = None
        response_path = directory / "response.txt"
        try:
            raw = response_path.read_bytes()
            raw_response = raw.decode("utf-8", errors="replace")
            reader.sources[source_label(response_path, root)] = {
                "path": source_label(response_path, root), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        except OSError as error:
            reader.issues.append({"source": source_label(response_path, root), "error": str(error)})
        accepted = result.get("accepted") is True and metadata.get("accepted") is True
        if result.get("accepted") != metadata.get("accepted"):
            reader.issues.append({"source": source_label(directory, root), "error": "Acceptance metadata disagree."})
        attempts.append({"path": directory, "request": request, "decision": decision,
                         "result": result, "metadata": metadata, "accepted": accepted,
                         "raw_response": raw_response})
    final_snapshot = {**episode, **final_request}
    for index, attempt in enumerate(attempts):
        attempt["after"] = attempts[index + 1]["request"] if index + 1 < len(attempts) else final_snapshot
    replay = replay_session(session, verify_replay) if session.exists() else {
        "verified": False, "reason": "Session folder is missing.", "fresh_llm_inference": False}
    result = audit_session(episode, attempts, final_snapshot, episode_path, root, replay)
    result.update({"scenario": scenario, "title": NAMES.get(scenario, scenario),
                   "session": source_label(session, root), "task": episode.get("task", final_request.get("task")),
                   "clock": episode.get("clock", final_request.get("clock")),
                   "done": final_request.get("done") is True,
                   "summary": episode.get("summary", final_request.get("summary")),
                   "accepted_decisions": sum(a["accepted"] for a in attempts),
                   "rejected_decisions": sum(not a["accepted"] for a in attempts),
                   "replay": replay, "issues": reader.issues, "sources": list(reader.sources.values()),
                   "organization": organization,
                   "records": {key: episode.get(key) for key in PUBLIC_STORES},
                   "timeline": []})
    for a in attempts:
        before, after = a["request"], a["after"]
        result["timeline"].append({
            "attempt": a["path"].name, "source": source_label(a["path"], root),
            "accepted": a["accepted"], "before_clock": clock_in(before), "after_clock": clock_in(after),
            "before_models": active_models(before), "after_models": active_models(after),
            "before_plan_id": record_id(plan_in(before)), "after_plan_id": record_id(plan_in(after)),
            "before_commitment_hash": digest(before.get("commitments")),
            "after_commitment_hash": digest(after.get("commitments")),
            "decision": a["decision"], "result": a["result"],
            "raw_response": a["raw_response"] if not a["accepted"] else None,
        })
    return result


def audit_session(episode, attempts, final_snapshot, episode_path, root, replay):
    plans = [p for p in as_list(episode.get("plans")) if isinstance(p, dict)]
    plan_by_id = {p.get("id"): p for p in plans}
    work = [r for r in as_list(episode.get("work_log")) if isinstance(r, dict)]
    executed = {r.get("plan_id") for r in work if r.get("plan_id")}
    plan_refs = lambda selected: [reference(episode_path, root, record=p.get("id"), field="plans") for p in selected]
    accepted = [a for a in attempts if a["accepted"]]
    check_rows = []

    anticipated = [p for p in plans if all(as_dict(p.get("anticipation")).get(key)
                    for key in ("future_condition", "present_effect", "expected_consequence"))]
    anticipated_executed = [p for p in anticipated if p.get("id") in executed]
    check_rows.append(check("future_present", "demonstrated" if anticipated_executed else "represented" if anticipated else "not_demonstrated",
        f"{len(anticipated)} plan(s) record a future condition, present effect, and expected consequence; "
        f"{len(anticipated_executed)} have an execution receipt.", plan_refs(anticipated_executed or anticipated),
        "This demonstrates an explicit recorded relationship, not the language model's hidden causal reasoning."))

    world_ids = {record_id(m) for m in as_list(episode.get("world_models"))}
    self_ids = {record_id(m) for m in as_list(episode.get("self_models"))}
    coupled = [p for p in plans if as_dict(p.get("dependencies")).get("world_model_id") in world_ids - {None}
               and as_dict(p.get("dependencies")).get("execution_model_id") in self_ids - {None}
               and p.get("projection")]
    coupled_executed = [p for p in coupled if p.get("id") in executed]
    check_rows.append(check("world_self", "demonstrated" if coupled_executed else "represented" if world_ids - {None} and self_ids - {None} else "not_demonstrated",
        f"{len(coupled)} plan(s) reference owned environment and self-model versions and include a projection; "
        f"{len(coupled_executed)} have an execution receipt.", plan_refs(coupled_executed or coupled),
        "A projection is displayed for inspection; this check does not certify its feasibility or estimate accuracy."))

    preservation, preservation_failures, revisions, revision_failures = [], [], [], []
    for a in accepted:
        action = a["decision"].get("action")
        before, after = a["request"], a["after"]
        if action in ("replan", "revise_models") and before.get("commitments"):
            stable = (before.get("commitments") == after.get("commitments")
                      and before.get("commitment_events") == after.get("commitment_events"))
            (preservation if stable else preservation_failures).append(a)
        if action == "revise_models":
            stable = plan_in(before) == plan_in(after)
            (revisions if stable else revision_failures).append(a)
    attempt_refs = lambda selected: [reference(a["path"] / "decision.json", root) for a in selected]
    check_rows.append(check("commitment_separation",
        "not_demonstrated" if preservation_failures else "demonstrated" if preservation else "represented" if episode.get("commitments") else "not_demonstrated",
        f"{len(preservation)} model/plan transition(s) preserve the existing commitment ledger; "
        f"{len(preservation_failures)} observed transition(s) change it unexpectedly.",
        attempt_refs(preservation_failures or preservation)))

    revision_then_execution = []
    for a in revisions:
        later = [p for p in plans if p.get("id") in executed and p.get("id") != record_id(plan_in(a["after"]))
                 and any(b["accepted"] and b["decision"].get("action") == "replan"
                         and b["path"].name > a["path"].name
                         and record_id(plan_in(b["after"])) == p.get("id") for b in attempts)]
        if later:
            revision_then_execution.append(a)
    lifecycle_status = "not_demonstrated" if revision_failures else "demonstrated" if revision_then_execution else "represented" if plans and (world_ids - {None}) else "not_demonstrated"
    check_rows.append(check("lifecycle_separation", lifecycle_status,
        f"{len(revisions)} accepted model revision(s) preserve the installed plan; "
        f"{len(revision_then_execution)} are followed by a separately installed, executed plan. "
        f"{len(revision_failures)} revision(s) unexpectedly change the installed plan.",
        attempt_refs(revision_failures or revision_then_execution or revisions)))

    conditional = [p for p in plans if as_list(p.get("contingencies"))]
    followed, invalid_links = [], []
    for p in plans:
        link = as_dict(p.get("follows_contingency"))
        if not link:
            continue
        origin = plan_by_id.get(link.get("plan_id"), {})
        created = next((a for a in accepted if a["decision"].get("action") == "replan"
                        and record_id(plan_in(a["after"])) == p.get("id")), None)
        earlier = bool(origin) and plans.index(origin) < plans.index(p)
        exists = any(c.get("id") == link.get("contingency_id") for c in as_list(origin.get("contingencies")) if isinstance(c, dict))
        known = bool(created) and link.get("evidence_id") in evidence_records(created["request"])
        (followed if earlier and exists and known else invalid_links).append(p)
    check_rows.append(check("conditional_branch", "not_demonstrated" if invalid_links else "demonstrated" if followed else "represented" if conditional else "not_demonstrated",
        f"{len(conditional)} plan(s) record contingencies; {len(followed)} later plan(s) cite an earlier contingency "
        f"and already observed evidence. {len(invalid_links)} continuation link(s) lack that provenance.",
        plan_refs(invalid_links or followed or conditional),
        "The report checks the recorded link and temporal availability of evidence, not whether that evidence semantically proves the trigger."))

    reviews = [r for r in as_list(episode.get("review_receipts")) if isinstance(r, dict)]
    scope_status, scope_text, scope_refs = review_scope(episode, reviews, episode_path, root)
    check_rows.append(check("review_scope", scope_status, scope_text, scope_refs))

    initial_evidence = set(evidence_records(attempts[0]["request"])) if attempts else set()
    corrected = []
    seen_revision_evidence = set(initial_evidence)
    for a in accepted:
        if a["decision"].get("action") != "revise_models":
            continue
        before_models, after_models = active_models(a["request"]), active_models(a["after"])
        changed = {role: identifier for role, identifier in after_models.items() if identifier and identifier != before_models.get(role)}
        model_records = [m for m in as_list(episode.get("world_models")) + as_list(episode.get("self_models"))
                         if record_id(m) in changed.values()]
        cited = cited_evidence(a["decision"]) | cited_evidence(model_records)
        new_cited = cited & (set(evidence_records(a["request"])) - seen_revision_evidence)
        used = [p for p in plans if p.get("id") in executed
                and any(as_dict(p.get("dependencies")).get("world_model_id" if role == "environment" else "execution_model_id") == identifier
                        for role, identifier in changed.items())]
        if new_cited and used:
            corrected.append({"attempt": a, "evidence_ids": sorted(new_cited), "plans": [p["id"] for p in used]})
        seen_revision_evidence.update(evidence_records(a["request"]))
    check_rows.append(check("correction_provenance", "demonstrated" if corrected else "represented" if len(world_ids - {None}) > 1 or len(self_ids - {None}) > 1 else "not_demonstrated",
        f"{len(corrected)} model revision(s) cite newly available post-setup evidence and are used by an executed plan.",
        [{**reference(c["attempt"]["path"] / "decision.json", root), "evidence_ids": c["evidence_ids"], "executed_plan_ids": c["plans"]} for c in corrected],
        "Evidence linkage does not certify that the new model is true or that the chosen action is good."))

    complete = final_snapshot.get("done") is True
    replay_status = "demonstrated" if complete and replay.get("verified") and replay.get("matched") else "represented" if attempts and not (replay.get("verified") and replay.get("matched") is False) else "not_demonstrated"
    replay_text = ("The completed common-bridge recording replays with matching checkpoints." if replay_status == "demonstrated"
                   else "The recording is present but completion or replay verification is missing." if replay_status == "represented"
                   else "A complete, matching common-bridge replay was not demonstrated.")
    check_rows.append(check("common_replay", replay_status, replay_text,
        [reference(episode_path, root, field="summary")], "Replay verifies recorded execution and performs no fresh language-model inference."))
    return {"checks": check_rows}


def current_component_versions(episode):
    versions = {}
    for name, value in as_dict(episode.get("components")).items():
        if isinstance(value, dict):
            versions[name] = value.get("version", value.get("id"))
        else:
            versions[name] = value
    return versions


def review_scope(episode, reviews, episode_path, root):
    versions = current_component_versions(episode)
    scoped, partial = [], []
    for review in reviews:
        coverage = as_dict(review.get("component_versions")) or as_dict(review.get("coverage"))
        if not coverage:
            continue
        scoped.append(review)
        unchanged = [name for name, version in coverage.items() if versions.get(name) == version]
        uncovered = [name for name, version in versions.items() if version is not None and coverage.get(name) != version]
        if unchanged and uncovered:
            partial.append({"receipt": review, "still_covered": unchanged, "not_covered": uncovered})
    evidence = [{**reference(episode_path, root, record=x["receipt"].get("id"), field="review_receipts"),
                 "still_covered": x["still_covered"], "not_covered": x["not_covered"]} for x in partial]
    if partial:
        return "demonstrated", f"{len(partial)} review receipt(s) retain coverage for unchanged component versions while other current components are absent from that coverage or have changed.", evidence
    if scoped:
        return "represented", f"{len(scoped)} review receipt(s) explicitly identify component versions; this trace does not show mixed remaining and missing/stale coverage.", [reference(episode_path, root, record=r.get("id"), field="review_receipts") for r in scoped]
    if versions or as_list(episode.get("review_packets")):
        return "represented", "Artifacts or review packets are recorded, but no component-scoped review receipt was found.", [reference(episode_path, root, field="components")]
    return "not_demonstrated", "No explicit component versions or scoped review receipts were found.", []


def esc(value):
    return html.escape(str(value), quote=True)


def pretty(value):
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)


def details(title, value, *, opened=False):
    return f'<details{" open" if opened else ""}><summary>{esc(title)}</summary><pre>{esc(pretty(value))}</pre></details>'


def pill(status):
    return f'<span class="pill {esc(status)}">{esc(STATUS_NAMES.get(status, status))}</span>'


def render_substitution(data):
    if not isinstance(data, dict):
        return ""
    rows = []
    for variant in as_list(data.get("variants")):
        if not isinstance(variant, dict):
            continue
        projection = as_dict(variant.get("projection"))
        changed = variant.get("changed_estimate")
        changed_text = pretty(changed) if isinstance(changed, (dict, list)) else str(changed)
        rows.append('<tr><th>' + esc(variant.get("label", "Unnamed variant")) + '</th><td>' + esc(changed_text)
                    + '</td><td>' + esc(projection.get("estimated_finish", "Unrecorded"))
                    + '</td><td>' + esc(projection.get("estimated_deadline_slack", "Unrecorded"))
                    + '</td><td>' + esc(pretty(projection.get("warnings", []))) + '</td></tr>')
    return ('<section class="scenario"><div class="eyebrow">Separate structural demonstration</div>'
            + '<h2>Changing a model changes a projection</h2>'
            + '<p>' + esc(data.get("scope", "Scripted model substitutions; no live controller decisions are implied.")) + '</p>'
            + '<p>The supplied candidate sequence is held fixed while declared estimates change. '
            + 'These projections describe the model representation and are separate from the recorded decisions above.</p>'
            + '<div class="tablewrap"><table><thead><tr><th>Variant</th><th>Changed estimate</th>'
            + '<th>Estimated finish</th><th>Estimated deadline slack</th><th>Projection warnings</th></tr></thead><tbody>'
            + ''.join(rows) + '</tbody></table></div>' + details('Exact substitution record', data) + '</section>')


def render_html(report):
    sections = []
    sessions = report["sessions"]
    header = '<tr><th>Observable distinction</th>' + ''.join(f'<th>{esc(s["title"])}</th>' for s in sessions) + '</tr>'
    matrix = []
    for identifier, title in RUBRIC:
        cells = []
        for index, session in enumerate(sessions):
            row = next(c for c in session["checks"] if c["id"] == identifier)
            cells.append(f'<td><a href="#s{index}-{identifier}">{pill(row["status"])}</a></td>')
        matrix.append('<tr><th>' + esc(title) + '</th>' + ''.join(cells) + '</tr>')
    for index, session in enumerate(sessions):
        checks = []
        for row in session["checks"]:
            checks.append(f'<article class="check" id="s{index}-{row["id"]}"><h3>{esc(row["title"])} {pill(row["status"])}</h3><p>{esc(row["explanation"])}</p>'
                          + (f'<p class="muted">{esc(row["limits"])}</p>' if row.get("limits") else '')
                          + details('Evidence references', row["evidence"]) + '</article>')
        timeline = []
        for item in session["timeline"]:
            decision = item["decision"]
            operation = as_dict(decision.get("operation")).get("kind")
            action = decision.get("action", "unparsed response") + (f' · {operation}' if operation else '')
            transition = f'{item["before_clock"]} → {item["after_clock"]}'
            trace_label = 'Accepted' if item["accepted"] else 'Rejected'
            timeline.append(f'<article class="step"><div class="stephead"><strong>{esc(action)}</strong><span>Clock {esc(transition)} · {trace_label}</span></div>'
                            + f'<p>{esc(decision.get("rationale", "No parsed rationale recorded."))}</p>'
                            + f'<p class="source">{esc(item["source"])}</p>'
                            + details('Exact decision and result', {"decision": decision, "result": item["result"],
                                **({"raw_response": item["raw_response"]} if item["raw_response"] is not None else {})})
                            + details('Recorded transition', {k: v for k, v in item.items() if k not in ("decision", "result", "raw_response")})
                            + '</article>')
        records = session["records"]
        plan_sections = ''.join(details(f'Plan {p.get("id", "without id")} · {as_dict(p.get("operation")).get("kind", "bootstrap")}', p)
                                for p in as_list(records.get("plans")) if isinstance(p, dict))
        issues = ''.join(f'<li>{esc(i["source"])}: {esc(i["error"])}</li>' for i in session["issues"])
        sections.append(f'<section class="scenario" id="s{index}"><div class="eyebrow">Walkthrough {index + 1}</div><h2>{esc(session["title"])}</h2>'
                        + f'<p class="muted">Session {esc(session["session"])} · {"Completed" if session["done"] else "Unfinished or missing"} · '
                        + f'{session["accepted_decisions"]} accepted decisions · {session["rejected_decisions"]} rejected responses</p>'
                        + (f'<div class="issue"><h3>Recording issues</h3><ul>{issues}</ul></div>' if issues else '')
                        + '<div class="twocol"><div><h3>Supplied task</h3>' + details('Task record', session["task"], opened=True)
                        + '</div><div><h3>Recorded outcome</h3>' + details('Domain summary', session["summary"], opened=True) + '</div></div>'
                        + '<h3>Expressiveness checks</h3>' + ''.join(checks)
                        + '<h3>Decisions and transitions</h3><p>Clock values are simulator slots. Each decision below is copied from the recording.</p>'
                        + (''.join(timeline) or '<p>No transcript attempts were found.</p>')
                        + '<h3>Prospective plans</h3><p>Plans retain their original models, future expectations, contingencies, and work projections.</p>' + (plan_sections or '<p>No plans were found.</p>')
                        + '<h3>Observed events and work</h3>' + details('Observed events', records.get("observations"))
                        + details('Execution receipts', records.get("work_log")) + details('Expectation records', records.get("expectations"))
                        + '<div class="twocol"><div><h3>Binding commitments</h3>' + details('Current ledger', records.get("commitments"), opened=True)
                        + details('Commitment events', records.get("commitment_events")) + '</div><div><h3>Artifacts and review validity</h3>'
                        + details('Current components', records.get("components"), opened=True) + details('Artifact version history', records.get("artifact_registry")) + details('Review packets', records.get("review_packets"))
                        + details('Review receipts', records.get("review_receipts")) + details('Agent verification receipts', records.get("verification_receipts")) + '</div></div>'
                        + '<h3>Owned models</h3>' + details('World model versions', records.get("world_models")) + details('Self-model versions', records.get("self_models"))
                        + details('Common organization view', session["organization"]) + details('Deterministic replay verification', session["replay"])
                        + details('Source files and hashes', session["sources"]) + '</section>')
    nav = ''.join(f'<a href="#s{i}">{esc(s["title"])}</a>' for i, s in enumerate(sessions))
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>V0.12 · Commitments and anticipation</title><style>
:root{--ink:#1d2a36;--muted:#566777;--line:#d5dfe6;--paper:#fff;--wash:#edf2f6;--accent:#15596e}
*{box-sizing:border-box}body{margin:0;background:var(--wash);color:var(--ink);font:16px/1.58 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}main{max-width:1220px;margin:auto;padding:48px 32px 100px}h1{font-size:clamp(32px,4vw,54px);line-height:1.1;max-width:900px;letter-spacing:-.035em}h2{font-size:32px;line-height:1.2}h3{line-height:1.3}a{color:var(--accent)}.eyebrow{text-transform:uppercase;letter-spacing:.13em;font-size:12px;font-weight:750;color:var(--accent)}.lead{font-size:20px;max-width:900px}.muted,.source{color:var(--muted)}.source{font-size:12px;overflow-wrap:anywhere}nav{display:flex;flex-wrap:wrap;gap:12px 22px;margin:30px 0}.scenario{background:var(--paper);border:1px solid var(--line);border-radius:16px;padding:32px;margin-top:36px;scroll-margin-top:20px}.tablewrap{overflow:auto;border:1px solid var(--line);border-radius:12px;background:var(--paper)}table{border-collapse:collapse;min-width:760px;width:100%;font-size:14px}th,td{text-align:left;padding:15px;border-bottom:1px solid var(--line);vertical-align:top}thead{background:#e4edf3}tbody tr:last-child th,tbody tr:last-child td{border-bottom:0}td a{text-decoration:none}.pill{display:inline-block;font-size:11px;font-weight:750;letter-spacing:.02em;padding:3px 8px;border-radius:5px;white-space:nowrap}.demonstrated{background:#d9ece4;color:#1b5944}.represented{background:#e1e9f6;color:#345279}.not_demonstrated{background:#f6e5d7;color:#7e4821}.check{border-left:3px solid var(--line);padding:3px 0 8px 18px;margin:22px 0;scroll-margin-top:20px}.check h3{font-size:17px}.check p{margin:8px 0}.check .pill{margin-left:8px}.twocol{display:grid;grid-template-columns:1fr 1fr;gap:24px}.twocol>div{min-width:0}.step{border:1px solid var(--line);border-radius:9px;padding:16px;margin:15px 0}.stephead{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}.stephead span{font-size:13px;color:var(--muted)}details{border:1px solid var(--line);border-radius:6px;margin:10px 0;overflow:hidden}summary{cursor:pointer;padding:10px 12px;background:#f6f8fa;font-size:13px;font-weight:650}pre{font:12px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;padding:14px;margin:0;max-height:600px;overflow:auto}.note{border-left:4px solid var(--accent);padding:8px 18px;margin:24px 0;background:#e3edf1}.issue{background:#fff0df;border:1px solid #e7c49c;border-radius:8px;padding:12px 20px}.legend{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0}.footer{font-size:13px;color:var(--muted);margin-top:36px}@media(max-width:760px){main{padding:28px 14px 60px}.scenario{padding:20px 16px}.twocol{grid-template-columns:1fr}h2{font-size:27px}.check .pill{margin:5px 0}.lead{font-size:18px}}@media print{body{background:white}main{max-width:none;padding:0}.scenario{border:0;break-before:page;padding:0}pre{max-height:none}nav{display:none}.check,.step{break-inside:avoid}}
</style></head><body><main><div class="eyebrow">Anticipatory agents · V0.12</div><h1>Commitments, future work, and changing plans</h1>
<p class="lead">Three recorded walkthroughs examine whether one framework can express how expected events, the agent's own future work, and accepted obligations affect a present choice.</p>
<div class="note"><p>These are narrow structural checks of actual records. They do not measure task quality, forecast accuracy, or superiority. Every classification has trace references; raw decisions and artifacts remain available below.</p></div>
''' + '<nav>' + nav + '</nav><h2>What each trace demonstrates</h2><div class="legend">' + ''.join(pill(s) for s in STATUS_NAMES) + '</div>' \
        + '<p>Represented means an explicit record exists. Demonstrated means the specified observable use or transition occurs. Not demonstrated means sufficient evidence is absent or contradictory. An unmet condition or unfinished session remains visible.</p>' \
        + '<div class="tablewrap"><table><thead>' + header + '</thead><tbody>' + ''.join(matrix) + '</tbody></table></div>' \
        + ''.join(sections) + render_substitution(report.get("model_substitution")) + '<section class="scenario"><h2>Scope and provenance</h2><p>The scenarios primarily change the environment. They can expose a model of future self-capacity without demonstrating successful learning of that capacity. Explicit self-representation does not establish consciousness or reveal internal language-model reasoning.</p>' \
        + details('Study metadata', report["study_metadata"]) + details('Report method', report["method"]) \
        + '</section><p class="footer">Self-contained report. No external fonts, scripts, or network requests. Source records are copied or referenced exactly; report classifications are recomputed from each recording.</p></main></body></html>'


def build_report(runs, output, *, mapping=None, verify_replay=True):
    mapping = mapping or runs / "study.json"
    reader = Reader(ROOT)
    study = as_dict(reader.read(mapping))
    entries = as_list(study.get("sessions"))
    if not entries:
        raise ValueError(f"Study mapping has no sessions: {mapping}")
    by_scenario = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("scenario"), str) or not isinstance(entry.get("path"), str):
            raise ValueError("Each study session needs string scenario and path fields")
        if entry["scenario"] in by_scenario:
            raise ValueError("Duplicate scenario in study mapping: " + entry["scenario"])
        by_scenario[entry["scenario"]] = entry
    unknown = set(by_scenario) - set(SCENARIOS)
    if unknown:
        raise ValueError("Unexpected walkthrough scenario: " + ", ".join(sorted(unknown)))
    sessions = []
    for scenario in SCENARIOS:
        entry = by_scenario.get(scenario)
        if entry is None:
            raise ValueError("Study mapping is missing scenario: " + scenario)
        session = Path(entry["path"])
        if not session.is_absolute():
            session = mapping.parent / session
        sessions.append(load_session(session.resolve(), scenario, ROOT, verify_replay=verify_replay))
    metadata_keys = ("schema", "initial_public_packets_equal", "source_freeze", "source_hashes", "source_manifest", "frozen_at", "protocol_sha256", "controller_protocol_sha256")
    report = {
        "schema": "commitments-expressiveness-report-v0.12",
        "method": {"purpose": "Expressiveness and trace inspection", "performance_comparison": False,
                   "automated_checks": "Narrow structural checks; inspect cited records for semantic interpretation.",
                   "statuses": STATUS_NAMES, "fresh_llm_inference_in_report": False,
                   "private_simulator_state_embedded": False, "rubric": "docs/V012_EXPRESSIVENESS_PROTOCOL.md"},
        "study_metadata": {key: study[key] for key in metadata_keys if key in study},
        "mapping_source": list(reader.sources.values()), "sessions": sessions,
    }
    substitution_path = output / "model-substitution.json"
    if substitution_path.is_file():
        substitution = reader.read(substitution_path)
        if not isinstance(substitution, dict):
            raise ValueError("Model substitution record must be a JSON object")
        report["model_substitution"] = substitution
        report["model_substitution_source"] = reader.sources[source_label(substitution_path, ROOT)]
    output.mkdir(parents=True, exist_ok=True)
    (output / "expressiveness.json").write_text(pretty(report) + "\n", encoding="utf-8")
    (output / "index.html").write_text(render_html(report), encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs/v012")
    parser.add_argument("--mapping", type=Path, help="Study JSON; session paths are relative to this file")
    parser.add_argument("--output", type=Path, default=ROOT / "results/commitments")
    parser.add_argument("--skip-replay", action="store_true", help="Read public artifacts only; mark replay unverified")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.runs, args.output, mapping=args.mapping, verify_replay=not args.skip_replay)
    except (OSError, ValueError, TypeError) as error:
        parser.exit(2, f"error: {error}\n")
    print(pretty({"json": str(args.output / "expressiveness.json"), "html": str(args.output / "index.html"),
                  "sessions": [{"scenario": s["scenario"], "done": s["done"], "issues": len(s["issues"]),
                                "replay_matched": s["replay"].get("matched")} for s in report["sessions"]]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

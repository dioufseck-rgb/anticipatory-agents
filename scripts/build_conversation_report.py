#!/usr/bin/env python3
"""Render the recorded V0.11 conversations as a self-contained offline report.

No dialogue, rating or judgment is generated here. The aggregate evaluation is
recomputed from recorded states and the saved blind judgment before rendering.
Run after scripts/run_conversation_pilot.py has written the final aggregate.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import sys


DEFAULT_ROOT = Path(__file__).resolve().parents[1]
TARGETS = ("elaboration", "question_back", "boundary_signal")
TARGET_NAMES = {"elaboration": "Elaboration", "question_back": "Question back", "boundary_signal": "Boundary signal"}
RATINGS = ("interest", "thread_fatigue", "felt_heard", "willingness_to_continue")
RATING_NAMES = {"interest": "Interest", "thread_fatigue": "Thread fatigue", "felt_heard": "Felt heard", "willingness_to_continue": "Willingness to continue"}
MODE_NAMES = {"anticipatory": "Anticipatory LLM", "ordinary": "Ordinary LLM"}
SCENARIO_NAMES = {"depth": "Depth persona", "variety": "Variety persona"}
TERMINATIONS = {"partner_departure": "Partner departure", "controller_close": "Controller close", "exchange_cap": "Recording cap", None: "Not terminated"}
ASSESSMENT_NAMES = {"uptake": "Uptake", "reciprocity": "Reciprocity", "response_to_signals": "Response to signals", "repetition": "Repetition", "closure": "Closure"}


def esc(value):
    return html.escape(str(value), quote=True)


def paragraph(value, css=""):
    return f'<p class="{esc(css)}">{esc(value)}</p>'


def code(value):
    return f"<code>{esc(value)}</code>"


def number(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def json_details(title, value):
    return f'<details><summary>{esc(title)}</summary><pre>{esc(json.dumps(value, indent=2, ensure_ascii=False))}</pre></details>'


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_input(value, root, aggregate, *, fallback=None):
    if not isinstance(value, str) or not value:
        raise ValueError("An input path is missing from the pilot aggregate")
    path = Path(value).expanduser()
    candidates = [path] if path.is_absolute() else [root / path, aggregate.parent / path]
    if fallback is not None:
        candidates.append(fallback)
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(f"Input file does not exist: {value}")


def relative_label(path, root):
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def load_pilot(root, aggregate_path):
    """Load only recorded inputs and reject any stale aggregate evaluation."""
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from anticipatory_agents.conversation_evaluation import blind_transcripts, evaluate_episodes

    data = read_json(aggregate_path)
    metadata = data.get("episodes")
    evaluations = data.get("evaluations")
    if not isinstance(metadata, dict) or not metadata or not isinstance(evaluations, dict):
        raise ValueError("Pilot aggregate must contain episodes and evaluations objects")
    reports = evaluations.get("episodes")
    if not isinstance(reports, list):
        raise ValueError("Aggregate evaluations.episodes must be an array")
    by_id = {row["episode_id"]: row for row in reports}
    if len(by_id) != len(reports) or set(by_id) != set(metadata):
        raise ValueError("Aggregate episode metadata and evaluation coverage differ")
    states, state_paths = {}, {}
    for identifier, item in metadata.items():
        if not isinstance(item, dict) or item.get("mode") not in MODE_NAMES:
            raise ValueError(f"Invalid episode metadata: {identifier}")
        state_paths[identifier] = resolve_input(
            item.get("state_path"), root, aggregate_path,
            fallback=root / "live-conversation-v0.11" / identifier / "private/state.json")
        states[identifier] = read_json(state_paths[identifier])
        if states[identifier].get("mode", item["mode"]) != item["mode"]:
            raise ValueError(f"Metadata mode differs from the recorded state: {identifier}")
    aliases = {identifier: by_id[identifier]["blind_episode_id"] for identifier in states}
    judge_path = resolve_input(data.get("judgment_path"), root, aggregate_path,
                              fallback=root / "results-v0.11/conversation-judgment.json")
    judgment = read_json(judge_path)
    recomputed = evaluate_episodes(states, aliases, judgment)
    if recomputed != evaluations:
        raise ValueError("Stored evaluations differ from recomputation against states and the saved judgment")
    blind_path = None
    if data.get("blind_input_path"):
        blind_path = resolve_input(data["blind_input_path"], root, aggregate_path,
                                   fallback=root / "results-v0.11/conversation-blind-input.json")
        if read_json(blind_path) != blind_transcripts(states, aliases):
            raise ValueError("Saved blind judge input differs from the exact spoken transcripts")
    protocol_path = root / "experiments/conversation_protocol.json"
    protocol = read_json(protocol_path) if protocol_path.is_file() else {}
    judged = {item["episode_id"]: item for item in judgment["episodes"]}
    source_files = [aggregate_path, judge_path, *state_paths.values()]
    if blind_path is not None:
        source_files.append(blind_path)
    if protocol_path.is_file():
        source_files.append(protocol_path)
    provenance = [{"path": relative_label(path, root), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                  for path in source_files]
    order = sorted(metadata, key=lambda key: (0 if metadata[key].get("scenario") == "depth" else 1,
                                              metadata[key].get("scenario", ""),
                                              0 if metadata[key]["mode"] == "anticipatory" else 1, key))
    episodes = [{"id": identifier, "meta": metadata[identifier], "state": states[identifier],
                 "evaluation": by_id[identifier], "judgment": judged[aliases[identifier]],
                 "anchor": f"encounter-{index + 1}"} for index, identifier in enumerate(order)]
    return data, episodes, protocol, provenance


def episode_title(episode):
    meta = episode["meta"]
    return f"{SCENARIO_NAMES.get(meta.get('scenario'), meta.get('scenario', 'Unspecified persona'))} · {MODE_NAMES[meta['mode']]}"


def ending_context(episode):
    """Describe the explicit final action/reply without inferring hidden motives."""
    state = episode["state"]
    reason = episode["evaluation"]["accounting"]["termination_reason"]
    last_sent = next((row for row in reversed(state["dialogue"]) if row["speaker"] == "agent"), None)
    expectation = next((row for row in state.get("expectations", [])
                        if last_sent is not None and row["utterance_id"] == last_sent["id"]), None)
    plan = next((row for row in state.get("plans", [])
                 if expectation is not None and row["id"] == expectation.get("plan_id")), None)
    reply = next((row for row in state.get("observations", [])
                  if last_sent is not None and row["utterance_id"] == last_sent["id"]), None)
    move = plan.get("move") if plan is not None else None
    partner_ended = reply.get("partner_left") if reply is not None else None
    label = TERMINATIONS[reason]
    if move == "close" and partner_ended is True:
        label = "Controller close + partner ending"
    return {"display_label": label, "raw_termination_reason": reason,
            "final_sent_plan_id": plan.get("id") if plan is not None else None,
            "final_sent_plan_move": move,
            "final_reply_id": reply.get("reply_id") if reply is not None else None,
            "partner_end_conversation": partner_ended}


def message_anchor(episode, blind_id):
    return f"{episode['anchor']}-{blind_id}"


def evidence_link(episode, reference, *, quote=True):
    label = "“" + reference["quote"] + "”" if quote else reference["message_id"]
    return f'<a class="evidence" href="#{esc(message_anchor(episode, reference["message_id"]))}">{esc(label)}</a>'


def table(headers, rows, *, caption=None):
    cap = f"<caption>{esc(caption)}</caption>" if caption else ""
    return ('<div class="table-wrap"><table>' + cap + "<thead><tr>" +
            "".join(f'<th scope="col">{esc(item)}</th>' for item in headers) +
            "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{item}</td>" for item in row) + "</tr>" for row in rows) +
            "</tbody></table></div>")


def forecast_svg(episode, target):
    records = episode["evaluation"]["prediction_scores"]["targets"][target]["records"]
    if not records:
        return paragraph("No explicit forecast was submitted for this event.", "muted")
    left, right, top, bottom, width, height = 39, 426, 22, 158, 450, 192
    maximum = max(episode["evaluation"]["accounting"]["completed_exchanges"], 2)

    def x(exchange):
        return left + (right - left) * exchange / (maximum - 1)

    def y(value):
        return bottom - (bottom - top) * value

    svg = [f'<svg class="forecast-svg" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(TARGET_NAMES[target])}: forecast probability by exchange, with blind true or false labels">']
    for level in (0, .5, 1):
        svg.append(f'<line x1="{left}" y1="{y(level)}" x2="{right}" y2="{y(level)}" class="grid-line"/><text x="{left - 9}" y="{y(level) + 4}" text-anchor="end">{level:g}</text>')
    points = " ".join(f"{x(row['exchange']):.2f},{y(row['probability']):.2f}" for row in records)
    svg.append(f'<polyline points="{points}" class="forecast-line"/>')
    for row in records:
        xx, yy = x(row["exchange"]), y(row["probability"])
        svg.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="4" class="forecast-point"><title>Exchange {row["exchange"] + 1}: p={row["probability"]:.3f}</title></circle>')
        if row["label"] is not None:
            yy = y(int(row["label"]))
            svg.append(f'<path d="M {xx:.2f} {yy - 4:.2f} l 4 4 l -4 4 l -4 -4 z" class="outcome-point"><title>Blind label: {str(row["label"]).lower()}</title></path>')
        else:
            svg.append(f'<text x="{xx:.2f}" y="12" text-anchor="middle" class="ambiguous-mark">?</text>')
    for exchange in range(maximum):
        svg.append(f'<text x="{x(exchange):.2f}" y="180" text-anchor="middle">{exchange + 1}</text>')
    svg.append("</svg>")
    return "".join(svg)


def score_cards(evaluations):
    cards = []
    for target in TARGETS:
        scores = evaluations["pooled_forecast_scores"][target]
        cards.append(f'<article class="score-card"><p class="eyebrow">{esc(TARGET_NAMES[target])}</p>'
                     f'<div class="big-number">{number(scores["brier_score"])}</div><p>Brier score</p>'
                     f'<p class="muted">{scores["unambiguous_labels_with_forecast"]} scored / {scores["forecasts_available"]} forecast replies · '
                     f'{scores["ambiguous_labels_with_forecast"]} ambiguous</p></article>')
    return '<div class="score-grid">' + "".join(cards) + "</div>"


def comparison_table(episodes):
    rows = []
    for episode in episodes:
        report = episode["evaluation"]
        counts, metrics = report["accounting"], report["text_metrics"]
        title = f'<a href="#{episode["anchor"]}">{esc(episode_title(episode))}</a>'
        rows.append([title, str(counts["completed_exchanges"]),
                     f'{metrics["agent"]["whitespace_words"]} / {metrics["partner"]["whitespace_words"]}',
                     f'{metrics["agent"]["question_marks"]} / {metrics["partner"]["question_marks"]}',
                     str(counts["model_revision_operations"]), str(counts["plan_installations"]),
                     esc(ending_context(episode)["display_label"])])
    return table(["Recorded encounter", "Exchanges", "Words · agent / partner", "? marks · agent / partner", "Model revision operations", "Plan installations", "Ending"], rows)


def qualitative_section(episode):
    items = []
    for name, assessment in episode["evaluation"]["qualitative_assessments"].items():
        quotes = "".join(f'<li>{evidence_link(episode, citation)}</li>' for citation in assessment["evidence"])
        items.append(f'<article class="finding"><h4>{esc(ASSESSMENT_NAMES[name])}</h4>{paragraph(assessment["finding"])}'
                     f'<ul class="citations">{quotes}</ul></article>')
    return ('<details class="judgments" open><summary>What the blind judge saw</summary>' +
            paragraph("These findings were written from opaque, spoken-only transcripts. Quoted passages link to the source message; quote validation does not establish that every interpretation is correct.", "muted") +
            '<div class="findings-grid">' + "".join(items) + "</div></details>")


def hypothesis_model(model):
    hypotheses = []
    for item in model.get("hypotheses", []):
        hypotheses.append('<article class="hypothesis">' +
                          f'<p><span class="tag">{esc(item["kind"].replace("_", " "))}</span> '
                          f'<span class="muted">confidence {item["confidence"]:.2f}</span></p>' +
                          paragraph(item["claim"]) + paragraph("Alternative: " + item["alternative"], "muted") +
                          '<p class="evidence-ids">Evidence: ' + ", ".join(code(value) for value in item["evidence_ids"]) + "</p></article>")
    uncertainties = "".join(f"<li>{esc(value)}</li>" for value in model.get("uncertainties", []))
    return (f'<h5>{esc(model.get("id", "Model"))}</h5>' + "".join(hypotheses) +
            (paragraph("No explicit hypotheses recorded.", "muted") if not hypotheses else "") +
            (f'<p class="muted">Uncertainties</p><ul>{uncertainties}</ul>' if uncertainties else ""))


def model_section(episode):
    state = episode["state"]
    revisions = [event for event in state.get("events", []) if event.get("decision", {}).get("action") == "revise_models"]
    by_id = {model["id"]: model for field in ("partner_models", "self_models") for model in state.get(field, [])}
    cards = []
    for event in revisions:
        exchange = event.get("before", {}).get("clock")
        when = f"before exchange {exchange + 1}" if type(exchange) is int else "recorded decision"
        content = paragraph(event["decision"]["rationale"])
        for field, name in (("partner_model_id", "Partner model"), ("self_model_id", "Self model")):
            model_id = event.get("result", {}).get(field)
            if model_id is not None:
                content += f"<h4>{name}</h4>" + hypothesis_model(by_id[model_id])
        cards.append(f'<details class="model-revision"><summary>Revision {len(cards) + 1} · {esc(when)}</summary>{content}</details>')
    if not cards:
        cards.append(paragraph("No external model revision was recorded. An ordinary LLM can still reason about its partner and itself implicitly.", "muted"))
    return ('<details class="models"><summary>External model history</summary>' +
            paragraph("These are controller-authored, evidence-linked hypotheses. A confidence number is its stated confidence, not a validated measure of truth. Plans prescribe behavior; the model records claims about the partner and the agent.", "muted") +
            "".join(cards) + "</details>")


def plan_section(expectation, plan):
    forecast = expectation.get("forecast")
    parts = ['<details class="plan"><summary>Before sending · installed plan and forecast</summary>']
    if plan:
        parts.append('<p><span class="tag">' + esc(plan.get("move", "respond")) + '</span> ' + esc(plan.get("topic", "Unspecified")) + "</p>")
        parts.append(paragraph("Intent: " + str(plan.get("intent", "Not separately recorded."))))
        if plan.get("reason"):
            parts.append(paragraph("Recorded rationale: " + plan["reason"], "muted"))
    if forecast:
        parts.append(table(["Next partner reply event", "Prospective probability"],
                           [[esc(TARGET_NAMES[name]), f'{forecast["p_" + name]:.2f}'] for name in TARGETS]))
        parts.append(paragraph("Expected reply: " + forecast["expected_reply"]))
        parts.append(paragraph("Alternative reply: " + forecast["alternative_reply"], "muted"))
    else:
        parts.append(paragraph("No explicit forecast was recorded. This is expected for the ordinary comparison and is not scored as failure.", "muted"))
    if plan and plan.get("contingency"):
        parts.append(paragraph("Conditional follow-up: " + plan["contingency"]))
    parts.append('<p class="evidence-ids">Committed plan ' + code(expectation.get("plan_id", "unavailable")) +
                 ' · partner model ' + code(expectation.get("partner_model_id", "unavailable")) +
                 ' · self model ' + code(expectation.get("self_model_id", "unavailable")) + "</p>")
    if expectation.get("commitment_hash"):
        parts.append('<p class="hash">Commitment SHA-256 ' + code(expectation["commitment_hash"]) + "</p>")
    parts.append("</details>")
    return "".join(parts)


def reply_labels_section(labels):
    if labels is None:
        return ""
    parts = ['<details class="reply-labels"><summary>Blind interpretation · visible-text labels</summary>']
    for name in TARGETS:
        label = labels[name]
        value = "Ambiguous" if label["value"] is None else "True" if label["value"] else "False"
        parts.append(f'<h5>{esc(TARGET_NAMES[name])} <span class="label-value">{value}</span></h5>' +
                     f'<blockquote>{esc(label["quote"])}</blockquote>' + paragraph(label["reason"], "muted"))
    parts.append("</details>")
    return "".join(parts)


def diary_section(diary):
    if diary is None:
        return ""
    cells = "".join(f'<div><dt>{esc(RATING_NAMES[name])}</dt><dd>{diary[name]}<span> / 5</span></dd></div>' for name in RATINGS)
    return ('<details class="private-diary"><summary>Simulated partner self-report · evaluator only</summary>' +
            paragraph("Generated privately by the partner agent after this reply. The controller and blind judge did not receive these ratings. The ordinal levels do not measure human feelings.", "muted") +
            '<dl class="ratings">' + cells + "</dl>" + paragraph("Reported thread: " + diary["current_thread"]) +
            paragraph(diary["reason"]) + "</details>")


def transcript_section(episode):
    state = episode["state"]
    expectations = {row["utterance_id"]: row for row in state.get("expectations", [])}
    plans = {row["id"]: row for row in state.get("plans", [])}
    diary = {row["reply_id"]: row for row in episode["evaluation"]["partner_reported_states"]["entries"]}
    labels = {row["message_id"]: row for row in episode["judgment"]["reply_labels"]}
    turns = []
    for index, row in enumerate(state["dialogue"]):
        blind_id = f"message-{index:03d}"
        speaker = "Agent" if row["speaker"] == "agent" else "Partner"
        details = ""
        if row["speaker"] == "agent" and row["id"] in expectations:
            expectation = expectations[row["id"]]
            details += plan_section(expectation, plans.get(expectation.get("plan_id")))
        if row["speaker"] == "partner":
            details += reply_labels_section(labels.get(blind_id)) + diary_section(diary.get(row["id"]))
        turns.append(f'<article class="utterance {esc(row["speaker"])}" id="{message_anchor(episode, blind_id)}">'
                     f'<div class="utterance-meta"><strong>{speaker}</strong><span>Exchange {row["exchange"] + 1} · {esc(blind_id)}</span></div>'
                     f'<div class="spoken">{esc(row["message"])}</div>{details}</article>')
    if not turns:
        turns.append(paragraph("No spoken transcript was recorded.", "muted"))
    return '<div class="transcript">' + "".join(turns) + "</div>"


def episode_section(episode):
    report = episode["evaluation"]
    accounting = report["accounting"]
    ending = ending_context(episode)
    graphs = []
    forecast_rows = []
    for name in TARGETS:
        scores = report["prediction_scores"]["targets"][name]
        if scores["forecasts_available"]:
            graphs.append(f'<article><h4>{esc(TARGET_NAMES[name])}</h4>{forecast_svg(episode, name)}'
                          f'<p class="muted">Brier {number(scores["brier_score"])} · {scores["unambiguous_labels_with_forecast"]}/{scores["forecasts_available"]} labeled unambiguously</p></article>')
        for row in scores["records"]:
            reference = {"message_id": row["blind_reply_id"], "quote": row["quote"]}
            outcome = "Ambiguous" if row["label"] is None else str(row["label"]).lower()
            forecast_rows.append([str(row["exchange"] + 1), esc(TARGET_NAMES[name]), number(row["probability"]),
                                  outcome, number(row["squared_error"]), evidence_link(episode, reference)])
    forecast_content = ('<div class="forecast-grid">' + "".join(graphs) + "</div>" +
                        paragraph("Horizontal axis: completed exchange. Teal line/circles: prior probability. Black diamonds: the blind judge’s true/false label. ? indicates an ambiguous label, excluded from scoring.", "muted") +
                        '<details><summary>Exact forecast values and quoted outcomes</summary>' +
                        table(["Exchange", "Event", "Probability", "Label", "Squared error", "Quote"], forecast_rows) + "</details>") if graphs else paragraph("This conversation has no external forecasts to score. Ordinary LLM reasoning remains implicit.", "muted")
    return (f'<section class="episode section-card" id="{episode["anchor"]}" data-episode="{episode["anchor"]}">'
            f'<div class="episode-heading"><div><p class="eyebrow">{esc(episode["id"])} · judged as {esc(report["blind_episode_id"])}</p>'
            f'<h3>{esc(episode_title(episode))}</h3></div><span class="ending">{esc(ending["display_label"])}</span></div>' +
            paragraph(f'{accounting["completed_exchanges"]} completed exchanges · {accounting["model_revision_operations"]} external model revision operations · {accounting["plan_installations"]} plan installations', "muted") +
            '<h4 class="transcript-heading">The conversation</h4>' +
            paragraph("Exact spoken text. Open the details below a message to inspect its committed forecast, the blind interpretation, or the partner’s private simulated account.", "muted") +
            transcript_section(episode) +
            json_details("Recorded ending and final action", ending) +
            paragraph("The runtime records partner_departure whenever the partner explicitly ends the encounter. When the final sent plan was a close move, that ending follows the controller’s closing action; the raw termination code alone does not establish partner-initiated disengagement or boredom.", "muted") +
            qualitative_section(episode) +
            '<details class="forecast-section"><summary>Prospective forecast record</summary>' + forecast_content + "</details>" +
            model_section(episode) + "</section>")


def provenance_section(data, episodes, protocol, provenance):
    freeze = data.get("freeze_verification", data.get("freeze", data.get("source_verification")))
    checks = []
    for episode in episodes:
        replay = episode["meta"].get("replay", {})
        checks.append([esc(episode["id"]), "Matched" if replay.get("matched") is True else "Not verified as matched",
                       esc(replay.get("exact_checks", "—")), esc(replay.get("rejected_submissions", "—"))])
    limits = data["evaluations"].get("limits", []) + protocol.get("limits", [])
    unique_limits = list(dict.fromkeys(limits))
    freeze_info = json_details("Recorded source freeze verification", freeze) if freeze is not None else paragraph("No source-freeze verification object was included in the aggregate.", "muted")
    hashes = table(["Recorded input", "SHA-256 at report build"], [[esc(row["path"]), code(row["sha256"])] for row in provenance])
    return ('<section class="section-card" id="method"><p class="eyebrow">Interpretation and provenance</p><h2>What this pilot can tell us</h2>' +
            '<div class="method-grid"><div><h3>Visible behavior</h3>' +
            paragraph("A separate fresh judge received only each spoken transcript under an opaque identifier. It labeled elaboration, a question back and a boundary signal; it also described uptake, reciprocity, responses to signals, repetition and closure. This report verifies complete coverage and exact quotation provenance.") +
            paragraph("The judge remains a model. A polite or short response does not determine interest or boredom. A request to leave for an external reason can be a boundary without implying boredom.") +
            '</div><div><h3>Prospective error</h3>' +
            paragraph("Each explicit forecast was committed before the next partner reply. For each event separately, the Brier score is the mean of (probability − label)² over unambiguous true/false labels. Lower values mean closer probability forecasts for those labels; they do not measure conversation quality.") +
            paragraph("Ambiguous labels are excluded with coverage shown. Missing forecasts are absent measurements. A constant probability of 0.5 has a Brier score of 0.25 for any unambiguous binary label; it is only a simple descriptive reference.") +
            '</div><div><h3>Self and partner models</h3>' +
            paragraph("The anticipatory controller owns versioned hypotheses about its partner and its own response tendencies, knowledge limits and interaction effects. It prepares exact utterances and alternatives using those records. Self-reference records which models a plan used; it is not evidence of consciousness.") +
            paragraph("The ordinary LLM has the full dialogue history and can form implicit models and anticipate internally. This comparison changes an entire explicit scaffold, so it cannot isolate the causal effect of any one model or revision.") +
            '</div><div><h3>Private simulated account</h3>' +
            paragraph("The partner is another LLM with a private fictional persona. Its ordinal ratings are private self-reports generated by that agent. They are shown separately for inspection, never converted into a single engagement reward or treated as human psychological ground truth.") +
            paragraph("The two conditions start from matched persona instructions. Their conversations then diverge. One dialogue per persona and mode gives examples to inspect, not a statistical comparison or identical future states.") +
            '</div></div><h3>Recorded replay</h3>' +
            paragraph("Replay reinjects the recorded controller decisions and partner responses into the runtime. A match establishes reproducibility of those recorded transitions and views; it does not regenerate an LLM response.", "muted") +
            table(["Session", "Recorded replay result", "Exact checks", "Rejected submissions"], checks) + freeze_info +
            '<details><summary>Inputs verified by this report builder</summary>' +
            paragraph("The complete evaluation was recomputed from the saved states and the saved judgment and matched the aggregate exactly. Where a blind-input file was recorded, it also matched a new export of the exact spoken transcripts.") + hashes + "</details>" +
            '<details><summary>Limits retained from the frozen protocol and evaluator</summary><ul>' +
            "".join(f"<li>{esc(value)}</li>" for value in unique_limits) + "</ul></details></section>")


CSS = r"""
:root{--ink:#193b38;--muted:#586d69;--teal:#08796f;--paper:#f3f5ef;--line:#d6e0d9;--gold:#ac7230;--white:#fff;--pale:#e8f1ed;font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink);background:var(--paper);font-size:16px;line-height:1.6}*{box-sizing:border-box}body{margin:0}a{color:var(--teal);text-underline-offset:3px}a:hover{color:#034b43}button,select{font:inherit}h1,h2,h3,h4,h5{line-height:1.2;letter-spacing:-.02em}h1{font-size:clamp(2.4rem,5.8vw,4.3rem);max-width:900px;margin:.3em 0}h2{font-size:2rem;margin:.2em 0 .7em}h3{font-size:1.35rem;margin:.35em 0}h4{font-size:1.05rem;margin:1em 0 .5em}h5{font-size:.95rem;margin:1.1em 0 .45em}p{margin:.6em 0 1em}main{max-width:1200px;margin:auto;padding:24px 28px 70px}.hero{padding:35px 0 25px}.hero .intro{font-size:1.2rem;max-width:850px}.eyebrow{text-transform:uppercase;letter-spacing:.12em;font-size:.75rem;font-weight:750;color:var(--teal);margin:0 0 8px}.muted{color:var(--muted);font-size:.91rem}.ribbon{display:flex;gap:12px;flex-wrap:wrap;margin:22px 0}.ribbon span,.tag{display:inline-block;background:var(--pale);border:1px solid var(--line);border-radius:6px;padding:4px 9px;font-size:.8rem}.top-nav{display:flex;gap:20px;flex-wrap:wrap;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:13px 0;margin:12px 0 28px}.section-card{border:1px solid var(--line);border-radius:14px;background:var(--white);padding:28px;margin:22px 0;scroll-margin-top:20px}.callout{border-left:3px solid var(--gold);background:#fbf6ec;padding:12px 17px;margin:18px 0}.callout p:last-child{margin-bottom:0}.score-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:22px 0}.score-card{padding:20px 22px;border:1px solid var(--line);border-radius:10px;background:#f8fbf9}.score-card p{margin:3px 0}.big-number{font-size:2.7rem;line-height:1.2;font-weight:700;font-variant-numeric:tabular-nums}.table-wrap{overflow:auto;margin:18px 0}table{width:100%;border-collapse:collapse;text-align:left;font-size:.86rem}caption{text-align:left;font-weight:650;padding:8px 0}th{font-size:.75rem;color:var(--muted);font-weight:650;vertical-align:bottom}td,th{padding:12px 10px;border-bottom:1px solid var(--line)}td{vertical-align:top}tbody tr:last-child td{border-bottom:0}td:first-child,th:first-child{padding-left:0}th:first-child{min-width:170px}td code{font-size:.7rem}.selector{display:flex;justify-content:space-between;gap:15px;align-items:end;flex-wrap:wrap;margin:24px 0 10px}.selector label{display:block;font-size:.85rem;font-weight:650;margin-bottom:6px}select{max-width:100%;padding:10px 36px 10px 12px;color:var(--ink);border:1px solid #9db7af;border-radius:7px;background:white}.episode-heading{display:flex;gap:18px;justify-content:space-between;align-items:start}.ending{flex-shrink:0;padding:7px 11px;border-radius:8px;background:var(--pale);font-size:.78rem;font-weight:650}.episode[hidden]{display:none}.findings-grid,.method-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px 24px}.finding{border-bottom:1px solid var(--line);padding-bottom:12px}.finding p{font-size:.93rem}.citations{padding-left:19px;font-size:.82rem;margin-bottom:0}.citations li{margin:6px 0}.evidence{overflow-wrap:anywhere}.forecast-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px}.forecast-grid h4{font-size:.92rem}.forecast-svg{width:100%;height:auto;overflow:visible}.forecast-svg text{font:12px ui-sans-serif,system-ui;fill:var(--muted)}.grid-line{stroke:#dbe5df;stroke-width:1}.forecast-line{stroke:var(--teal);stroke-width:2;fill:none}.forecast-point{fill:var(--teal);stroke:white;stroke-width:1.5}.outcome-point{fill:#223b36;stroke:white;stroke-width:.5}.forecast-svg .ambiguous-mark{fill:var(--gold);font-weight:700}details{margin:14px 0;border:1px solid var(--line);border-radius:9px;padding:0 16px;background:#fbfcfa}details[open]{padding-bottom:14px}summary{padding:14px 0;cursor:pointer;font-size:.9rem;font-weight:650}summary::marker{color:var(--teal)}details p:last-child{margin-bottom:0}details details{background:white}.transcript-heading{margin-top:26px;font-size:1.2rem}.transcript{max-width:880px;margin:22px auto}.utterance{padding:17px 20px 8px;margin:20px 0;border-radius:13px;border:1px solid var(--line);scroll-margin-top:25px}.utterance:target{outline:3px solid #d5a253;outline-offset:4px}.utterance.agent{margin-right:7%;background:#eaf3ef;border-color:#c7ddd4}.utterance.partner{margin-left:7%;background:white}.utterance-meta{display:flex;justify-content:space-between;gap:12px;font-size:.75rem;color:var(--muted);margin-bottom:10px}.utterance-meta strong{color:var(--teal);font-size:.86rem}.spoken{white-space:pre-wrap;font-size:1.02rem;line-height:1.7;overflow-wrap:anywhere;margin-bottom:14px}.utterance details{font-size:.88rem;margin:10px 0}.utterance details summary{font-size:.8rem;padding:11px 0}.utterance details p{font-size:.86rem}.private-diary{background:#fbf5eb!important;border-color:#e4d7bf}.private-diary summary::marker{color:var(--gold)}.ratings{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.ratings dt{font-size:.74rem;color:var(--muted);line-height:1.3}.ratings dd{font-weight:700;margin:6px 0;font-size:1.6rem}.ratings dd span{font-size:.8rem;color:var(--muted);font-weight:400}blockquote{margin:8px 0;padding:3px 12px;border-left:3px solid #bbd5c8;color:#36534b;font-size:.88rem}.label-value{font-size:.72rem;font-weight:600;background:var(--pale);padding:3px 6px;margin-left:7px;border-radius:4px}.hypothesis{border-bottom:1px solid var(--line);padding:8px 0}.hypothesis:last-child{border:0}.evidence-ids,.hash{font-size:.73rem;color:var(--muted);overflow-wrap:anywhere}code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.74rem;max-height:450px;overflow:auto;background:#f0f4ef;padding:12px;border-radius:6px}.method-grid h3{margin-top:16px}.method-grid p{font-size:.92rem}footer{padding:22px 2px;color:var(--muted);font-size:.8rem}.export-figure{width:100%;height:auto;border:1px solid var(--line);border-radius:10px}.no-js{font-size:.85rem;color:var(--muted)}
@media(max-width:800px){main{padding:18px 14px 40px}.section-card{padding:21px 17px}.score-grid,.forecast-grid{grid-template-columns:1fr}.score-card{display:grid;grid-template-columns:1fr 1fr;gap:3px 15px}.score-card .big-number{grid-column:2;grid-row:1/3}.score-card .muted{grid-column:1/3}.findings-grid,.method-grid{grid-template-columns:1fr}.forecast-svg{max-height:240px}.episode-heading{display:block}.ending{display:inline-block;margin-top:10px}.utterance.agent{margin-right:0}.utterance.partner{margin-left:0}.ratings{grid-template-columns:repeat(2,1fr)}.utterance-meta{flex-direction:column;gap:2px}.hero{padding-top:18px}.top-nav{gap:14px;font-size:.88rem}}
@media print{body{background:white}main{max-width:none;padding:0}.section-card{break-inside:auto;border:0;padding:10px 0;margin:15px 0}.selector,.top-nav,.no-js{display:none}.episode[hidden]{display:block!important}details>summary{display:none}details{border:0;padding:0}details:not([open])>*:not(summary){display:block!important}.utterance{break-inside:avoid}.findings-grid,.method-grid{display:block}.score-grid{grid-template-columns:repeat(3,1fr)}a{color:inherit;text-decoration:none}}
"""

JS = r"""
(()=>{const select=document.getElementById('episode-select');const episodes=[...document.querySelectorAll('[data-episode]')];
function show(value){episodes.forEach(el=>el.hidden=value!=='all'&&el.dataset.episode!==value);select.value=value;}
function reveal(){const id=decodeURIComponent(location.hash.slice(1));const target=document.getElementById(id);if(!target)return;const episode=target.closest('[data-episode]');if(episode){show(episode.dataset.episode);let parent=target.parentElement;while(parent){if(parent.tagName==='DETAILS')parent.open=true;parent=parent.parentElement;}}}
select.addEventListener('change',()=>show(select.value));document.addEventListener('click',event=>{const link=event.target.closest('a[href^="#"]');if(!link)return;const target=document.getElementById(link.getAttribute('href').slice(1));const episode=target&&target.closest('[data-episode]');if(episode)show(episode.dataset.episode);});window.addEventListener('hashchange',reveal);if(location.hash){reveal();}else if(episodes.length){show(episodes[0].dataset.episode);}
})();
"""


def render_report(data, episodes, protocol, provenance, png_path=None):
    maximum = protocol.get("maximum_exchanges", 8)
    evaluations = data["evaluations"]
    total_exchanges = sum(item["evaluation"]["accounting"]["completed_exchanges"] for item in episodes)
    option_html = '<option value="all">Show all recorded conversations</option>' + "".join(
        f'<option value="{episode["anchor"]}">{esc(episode_title(episode))}</option>' for episode in episodes)
    optional_figure = ""
    if png_path is not None:
        encoded = base64.b64encode(png_path.read_bytes()).decode("ascii")
        optional_figure = ('<details><summary>Exportable forecast figure</summary>'
                           f'<img class="export-figure" alt="Recorded probability forecasts and blind binary labels, by conversation and event" src="data:image/png;base64,{encoded}"></details>')
    content = ["<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
               '<meta name="description" content="Recorded conversations, prospective forecasts, explicit model histories, and a blinded evaluation from the V0.11 anticipatory-agent pilot.">',
               f"<title>Conversation · Anticipatory agents V0.11</title><style>{CSS}</style></head><body><main>",
               '<header class="hero"><p class="eyebrow">Anticipatory agents / V0.11</p><h1>A conversation with someone unknown</h1>',
               paragraph("The environment is another LLM agent: a new acquaintance whose interests and patience must be inferred from what they choose to say.", "intro"),
               '<div class="ribbon">' + f'<span>{len(episodes)} recorded conversations</span><span>{total_exchanges} completed exchanges</span><span>Two initial personas</span><span>Up to {maximum} exchanges each</span>' + '</div></header>',
               '<nav class="top-nav" aria-label="Report sections"><a href="#overview">Compare the records</a><a href="#conversations">Read the conversations</a><a href="#forecasts">Forecast evidence</a><a href="#method">Method and provenance</a></nav>',
               '<section class="section-card" id="overview"><p class="eyebrow">Bounded pilot</p><h2>Two ways to enter the same initial situation</h2>',
               paragraph("The anticipatory LLM writes explicit partner and self models, prepares an utterance and predicts the reply. The ordinary LLM receives the full conversation history and responds naturally, with its reasoning and models remaining implicit."),
               '<div class="callout">' + paragraph("One conversation per persona and mode. These records show how the framework behaved in four encounters; they do not establish superiority, a causal benefit of introspection, or what a human partner would feel.") + '</div>',
               comparison_table(episodes),
               paragraph("Words and literal question marks describe output shape. They are not scores of interest, reciprocity or quality. Plan installations include the initial inert bootstrap plan. A recording cap is not a natural conversational ending.", "muted"),
               '</section><section id="conversations"><div class="selector"><div><p class="eyebrow">Primary evidence</p><h2>Read what happened</h2></div><div><label for="episode-select">Recorded encounter</label>',
               f'<select id="episode-select">{option_html}</select></div></div>',
               '<noscript><p class="no-js">All conversations are shown. This report also works without JavaScript.</p></noscript>',
               "".join(episode_section(episode) for episode in episodes), '</section>',
               '<section class="section-card" id="forecasts"><p class="eyebrow">Committed before each reply</p><h2>Three observable events, kept separate</h2>',
               paragraph("The blind judge labels each partner reply from spoken text alone. Forecast error is reported for each event individually, only where an explicit probability and an unambiguous label are available."),
               score_cards(evaluations),
               paragraph("The values pool the available forecast replies; turns within a conversation are not independent experimental replications. Lower Brier values indicate closer forecasts of these labels, not better conversation. Ordinary replies without forecasts remain unscored.", "muted"),
               '<div class="callout">' + paragraph("Elaboration can include a substantive correction or disagreement. A closing utterance can make a boundary or farewell predictable. These forecasts concern replies to particular conversational actions; they do not detect hidden boredom. Accurate event forecasts can coexist with conversational missteps.") + '</div>',
               optional_figure, '</section>',
               provenance_section(data, episodes, protocol, provenance),
               '<footer>This offline report contains the exact recorded spoken text, selected external controller artifacts, the blind judge’s evidence, and separately labeled simulated self-reports. It contains no private persona instructions and makes no network requests.</footer>',
               f"</main><script>{JS}</script></body></html>"]
    return "".join(content)


class ReportInspector(HTMLParser):
    """Check emitted text and resource references without executing the report."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.spoken = []
        self.in_spoken = False
        self.ids = []
        self.fragments = []
        self.resources = []
        self.script_sources = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if fields.get("id"):
            self.ids.append(fields["id"])
        if tag == "div" and "spoken" in fields.get("class", "").split():
            self.spoken.append("")
            self.in_spoken = True
        if tag == "a" and fields.get("href", "").startswith("#"):
            self.fragments.append(fields["href"][1:])
        if tag in ("script", "link", "img", "iframe", "source", "audio", "video", "embed", "object"):
            for name in ("src", "href", "data", "poster"):
                if fields.get(name):
                    self.resources.append(fields[name])
        if tag == "script" and fields.get("src"):
            self.script_sources.append(fields["src"])

    def handle_endtag(self, tag):
        if tag == "div" and self.in_spoken:
            self.in_spoken = False

    def handle_data(self, value):
        if self.in_spoken:
            self.spoken[-1] += value


def validate_rendered(rendered, episodes, data, provenance):
    inspector = ReportInspector()
    inspector.feed(rendered)
    inspector.close()
    expected = [row["message"] for episode in episodes for row in episode["state"]["dialogue"]]
    if inspector.spoken != expected:
        raise ValueError("Rendered spoken text does not exactly cover the recorded transcripts in order")
    if len(set(inspector.ids)) != len(inspector.ids):
        raise ValueError("Rendered report contains duplicate element IDs")
    missing_links = sorted(set(inspector.fragments) - set(inspector.ids))
    if missing_links:
        raise ValueError("Rendered report has unresolved internal evidence links: " + ", ".join(missing_links))
    external_resources = [value for value in inspector.resources if not value.startswith("data:")]
    if external_resources or inspector.script_sources or "@import" in CSS or "url(" in CSS:
        raise ValueError("Rendered report is not self-contained")
    evaluation_bytes = json.dumps(data["evaluations"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    coverage = [{"episode_id": episode["id"], "blind_episode_id": episode["evaluation"]["blind_episode_id"],
                 "spoken_messages": len(episode["state"]["dialogue"]),
                 "partner_replies": sum(row["speaker"] == "partner" for row in episode["state"]["dialogue"]),
                 "judged_replies": len(episode["judgment"]["reply_labels"])} for episode in episodes]
    return {"schema": "conversation-report-validation-v0.11",
            "matched": True, "evaluation_recomputed_and_matched": True,
            "blind_input_reexport_matched": True if data.get("blind_input_path") else None,
            "exact_transcript_coverage": {"matched": True, "recorded_messages": len(expected),
                                          "rendered_messages": len(inspector.spoken), "episodes": coverage},
            "all_internal_evidence_links_resolve": True,
            "self_contained_html": True, "external_resource_dependencies": [],
            "html_sha256": hashlib.sha256(rendered.encode("utf-8")).hexdigest(),
            "evaluation_data_sha256": hashlib.sha256(evaluation_bytes).hexdigest(),
            "inputs": provenance,
            "scope": "Recomputed descriptive evaluation and exact quote/transcript provenance; not an independent certification of judge interpretations or replay regeneration."}


def save_forecast_png(episodes, path):
    """Optional static scientific plot; requires matplotlib only when requested."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    selected = [episode for episode in episodes if any(
        episode["evaluation"]["prediction_scores"]["targets"][target]["records"] for target in TARGETS)]
    if not selected:
        raise ValueError("There are no recorded forecasts to plot")
    figure, axes = plt.subplots(len(selected), 3, squeeze=False, figsize=(13, 2.8 * len(selected) + 1.8))
    figure.set_facecolor("#f8faf6")
    for row_index, episode in enumerate(selected):
        for column, target in enumerate(TARGETS):
            axis = axes[row_index][column]
            scores = episode["evaluation"]["prediction_scores"]["targets"][target]
            records = scores["records"]
            axis.plot([record["exchange"] + 1 for record in records], [record["probability"] for record in records],
                      color="#08796f", linewidth=1.8, marker="o", markersize=4, label="Prior probability")
            binary = [record for record in records if record["label"] is not None]
            axis.scatter([record["exchange"] + 1 for record in binary], [int(record["label"]) for record in binary],
                         color="#253d38", marker="D", s=24, zorder=3, label="Blind true/false label")
            for record in records:
                if record["label"] is None:
                    axis.text(record["exchange"] + 1, 1.07, "?", ha="center", color="#a87032")
            axis.set_ylim(-.08, 1.15)
            axis.set_yticks([0, .5, 1])
            axis.set_xticks(range(1, episode["evaluation"]["accounting"]["completed_exchanges"] + 1))
            axis.grid(axis="y", alpha=.2)
            axis.spines[["top", "right"]].set_visible(False)
            axis.set_title(TARGET_NAMES[target] + f' · Brier {number(scores["brier_score"])}', loc="left", fontsize=10)
            axis.set_xlabel("Completed exchange", fontsize=9)
            if column == 0:
                axis.set_ylabel(episode_title(episode).replace(" · ", "\n") + "\nProbability / binary label", fontsize=9)
    figure.suptitle("V0.11 · Prospective reply forecasts", x=.04, y=.985, ha="left", fontsize=18, fontweight="bold")
    handles, labels = axes[0][0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, .065), ncol=2, frameon=False)
    figure.text(.04, .025, "? = ambiguous label, excluded from error. One encounter per initial persona/mode; dependent replies.\n"
                "These are visible-text forecast errors against one blind judge, not conversation-quality or human-boredom scores.", fontsize=9, color="#586d69")
    figure.tight_layout(rect=(.02, .14, .99, .93))
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=170, facecolor=figure.get_facecolor())
    plt.close(figure)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="Repository root; defaults to this script's parent repository")
    parser.add_argument("--input", type=Path, default=Path("results-v0.11/conversation-pilot.json"), help="Pilot aggregate, absolute or relative to --root")
    parser.add_argument("--output", type=Path, default=Path("results-v0.11/conversation-report.html"), help="Offline HTML path, absolute or relative to --root")
    image_options = parser.add_mutually_exclusive_group()
    image_options.add_argument("--png", dest="png", action="store_true", help="Export conversation-forecasts.png beside the HTML and embed it (default)")
    image_options.add_argument("--no-png", dest="png", action="store_false", help="Use inline SVG charts only; no matplotlib dependency")
    parser.set_defaults(png=True)
    args = parser.parse_args(argv)
    root = args.root.expanduser().resolve()
    aggregate = (args.input if args.input.is_absolute() else root / args.input).resolve()
    output = (args.output if args.output.is_absolute() else root / args.output).resolve()
    validation_path = output.with_name(output.stem + "-validation.json")
    try:
        data, episodes, protocol, provenance = load_pilot(root, aggregate)
        png_path = output.with_name("conversation-forecasts.png") if args.png else None
        if png_path is not None:
            try:
                save_forecast_png(episodes, png_path)
            except ImportError:
                print("matplotlib is unavailable; keeping the self-contained inline SVG forecast charts.", file=sys.stderr)
                png_path = None
        rendered = render_report(data, episodes, protocol, provenance, png_path)
        validation = validate_rendered(rendered, episodes, data, provenance)
        validation["html_path"] = str(output)
        validation["png_path"] = str(png_path) if png_path is not None else None
        if png_path is not None:
            validation["png_sha256"] = hashlib.sha256(png_path.read_bytes()).hexdigest()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
        validation_path.write_text(json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ValueError, KeyError, TypeError, OSError, ImportError) as error:
        parser.exit(1, f"Conversation report could not be built: {error}\n")
    print(json.dumps({"html": str(output), "png": str(png_path) if png_path else None,
                      "validation": str(validation_path),
                      "episodes": len(episodes), "evaluation_recomputed_and_matched": True,
                      "html_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

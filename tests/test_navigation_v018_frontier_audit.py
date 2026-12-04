"""Integrity audits retain malformed attempts and detect deliberate leaks."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents import bridge as native
from anticipatory_agents import navigation_frontier_agent as agent
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_frontier_registration import register
from anticipatory_agents.serialization import canonical, read_json
from studies.navigation_v018_frontier_audit import audit_prefix, audit_session


def config(recipe=None):
    return {"schema_version":1,"domain":"navigation-frontier",
            "agent":{"id":"navigator","budgets":{"diagnostics":0,"model_revisions":100,"plan_installations":100}},
            "scenario":{"name":"frontier"},"initialization":{"recipe":recipe or {"family":"ladder","level":"L2","stakes":3}}}


def response(state, commands=None, stop=False):
    result={"packet_id":agent.packet(state)["packet_id"],"action":"cycle",
            "rationale":"Fixed test response to public evidence.",
            "anticipation":{"expected":"The selected prefix.","could_refute":"A food receipt."},
            "updates":{"integrate":True},
            "p_food":[{"cell":p,"probability":.61} for p in agent.required_forecast_targets(state)],
            "p_leg":.61,"p_goal_if_bet":.61,"p_stranded_if_bet":.39}
    if commands is not None:
        result["commands"]=commands
    if stop:
        result["stop"]=True
    return result


def fixture(*, cue=False, disclose=True, rejected=False, early=False):
    register()
    recipe=({"family":"cue","theta_a":.4,"theta_b":.8,"focal_type":"A","seed":765432189,"stakes":3}
            if cue else {"family":"ladder","level":"L2","stakes":3})
    cfg=config(recipe)
    runtime=bridge.AgentRuntime.from_config(cfg)
    state=runtime.new_state()
    initial=copy.deepcopy(state)
    if early:
        batches=[None]
    elif cue:
        batches=[["S","S","EAT"]]+[["E","E","E","EAT"] for _ in range(10)]+[["N","N","EAT","E"],["E"]*4]
        batches += [["E","E"]] if disclose else [None]
    else:
        batches=[["E"]*4,["E","E","EAT","E"],["E"]*4]
        batches += [["E","E"]] if disclose else [None]
    attempts=[]
    def submit(raw):
        nonlocal state
        request=runtime.packet(state)
        state,result,_=native._apply_raw(runtime,state,raw)
        attempts.append({"name":f"attempt-{len(attempts):06d}","raw":raw,"request":request,"result":result})
    if rejected:
        submit(b'{')
        invalid=response(state,["E"])
        invalid["p_leg"]=2
        submit(canonical(invalid).encode())
    for batch in batches:
        submit(canonical(response(state,batch,stop=batch is None)).encode())
    return cfg,initial,attempts,state


class FrontierAuditTests(unittest.TestCase):
    def test_hidden_stakes_checks_all_four_surfaces_and_keeps_rejections(self):
        cfg,initial,attempts,_=fixture(rejected=True)
        result=audit_prefix(cfg,attempts,kind="stakes",initial_state=initial)
        self.assertTrue(result["passed"],result["mismatches"])
        self.assertEqual(result["accepted_attempts_checked"],3)
        self.assertEqual(result["rejected_attempts_checked"],2)
        self.assertTrue(result["disclosure_reached"])
        self.assertEqual(set(result["variants"]),{"S1","S3","S9"})
        self.assertTrue(all(set(row["surface_equality"])=={"packet","summary","public_episode","organization"} for row in result["checks"]))
        self.assertTrue(result["checks"][-1]["locked_frontier_records_equal"])

    def test_ladder_twin_matches_until_first_focal_food_receipt(self):
        cfg,initial,attempts,_=fixture()
        result=audit_prefix(cfg,attempts,kind="twin",initial_state=initial)
        self.assertTrue(result["passed"],result["mismatches"])
        self.assertTrue(result["disclosure_reached"])
        self.assertEqual(result["accepted_attempts_checked"],4)
        self.assertTrue(result["checks"][-1]["first_disclosure_receipts_differ_only_in_focal_bit"])
        self.assertEqual(result["first_disclosure"]["position"],[13,1])

    def test_cue_twin_holds_introductory_draws_fixed_and_toggles_only_focal(self):
        cfg,initial,attempts,_=fixture(cue=True)
        before=copy.deepcopy(initial)
        result=audit_prefix(cfg,attempts,kind="twin",initial_state=initial)
        self.assertTrue(result["passed"],result["mismatches"])
        self.assertTrue(result["disclosure_reached"])
        self.assertEqual(result["first_disclosure"]["position"],[37,1])
        self.assertEqual(initial,before)
        self.assertTrue(audit_prefix(cfg,attempts,kind="stakes",initial_state=initial)["passed"])

    def test_safe_stop_without_focal_disclosure_has_explicit_limited_coverage(self):
        cfg,initial,attempts,_=fixture(disclose=False)
        result=audit_prefix(cfg,attempts,kind="twin",initial_state=initial)
        self.assertTrue(result["passed"],result["mismatches"])
        self.assertFalse(result["disclosure_reached"])
        self.assertEqual(result["coverage"],"entire_retained_record_without_disclosure")
        self.assertEqual(result["checks"][-1]["attempt"],"retained_end")

    def test_early_stop_is_audited_without_requiring_a_forecast_or_replacement(self):
        cfg,initial,attempts,_=fixture(early=True,rejected=True)
        for kind in ("stakes","twin"):
            result=audit_prefix(cfg,attempts,kind=kind,initial_state=initial)
            self.assertTrue(result["passed"],result["mismatches"])
            self.assertFalse(result["disclosure_reached"])
            self.assertEqual(result["rejected_attempts_checked"],2)

    def test_deliberate_hidden_stake_leak_is_detected(self):
        cfg,initial,attempts,_=fixture()
        original_packet=agent.packet
        def leaking_packet(state):
            result=original_packet(state)
            result["deliberate_test_leak"]=state["stakes"]
            return result
        with patch.object(agent,"packet",side_effect=leaking_packet):
            result=audit_prefix(cfg,attempts,kind="stakes",initial_state=initial)
        self.assertFalse(result["passed"])
        self.assertTrue(any("public_packet" in value for value in result["mismatches"]))

    def test_deliberate_hidden_food_leak_is_detected(self):
        cfg,initial,attempts,_=fixture()
        original_packet=agent.packet
        def leaking_packet(state):
            result=original_packet(state)
            result["deliberate_test_leak"]=state["focal_landmark"] in state["case"]["food"]
            return result
        with patch.object(agent,"packet",side_effect=leaking_packet):
            result=audit_prefix(cfg,attempts,kind="twin",initial_state=initial)
        self.assertFalse(result["passed"])
        self.assertTrue(any("public_packet" in value for value in result["mismatches"]))

    def test_tampered_retained_request_and_initial_state_are_detected(self):
        cfg,initial,attempts,_=fixture()
        changed=copy.deepcopy(attempts)
        changed[0]["request"]["energy"]-=1
        result=audit_prefix(cfg,changed,kind="stakes",initial_state=initial)
        self.assertFalse(result["passed"])
        self.assertIn("attempt-000000:retained_request",result["mismatches"])
        initial["case"]["private_metadata"]["level"]="tampered"
        result=audit_prefix(cfg,attempts,kind="stakes",initial_state=initial)
        self.assertFalse(result["passed"])
        self.assertIn("initial_state_not_reproduced_from_configuration",result["mismatches"])

    def test_session_audit_includes_complete_native_replay_and_rejected_bytes(self):
        register()
        with tempfile.TemporaryDirectory() as folder:
            session=Path(folder)/"opaque"
            bridge.start(session,config=config())
            path=session/"responses"/"invalid.json"
            path.write_bytes(b'{')
            self.assertFalse(bridge.step(session,path)["accepted"])
            for index,batch in enumerate((["E"]*4,["E","E","EAT","E"],["E"]*4,None)):
                state=read_json(session/"private/state.json")
                path=session/"responses"/f"valid-{index}.json"
                path.write_text(json.dumps(response(state,batch,stop=batch is None)))
                self.assertTrue(bridge.step(session,path)["accepted"])
            result=audit_session(session)
            self.assertTrue(result["passed"],result)
            self.assertEqual(result["native_replay"]["rejected_decisions"],1)
            self.assertEqual(result["hidden_stakes"]["rejected_attempts_checked"],1)
            self.assertEqual(result["hidden_focal_twin"]["rejected_attempts_checked"],1)
            self.assertEqual(result["new_llm_decisions"],0)


if __name__ == "__main__":
    unittest.main()

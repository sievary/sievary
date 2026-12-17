"""The runner's verdict rules for agent gates (pipeline/agents/run_gate.py). Each test is one rule from
docs/process-standard.md; a change that breaks one changes which candidates reach a maintainer."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
import unittest.mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
import run_gate as rg

REPO = "https://github.com/numpy/numpy"


def g2_meta(expected, observed, tolerance=None):
    claim = {"expected": expected, "observed": observed}
    if tolerance:
        claim["tolerance"] = tolerance
    return {"claim": claim}


def g2_out(derived, **kw):
    return {"derived_expected": derived, "method": "m", "confidence": "high", "assumptions": [], "called_code_under_test": False,
            "code": "", **kw}


def match(url, relation="same_mechanism", covers="yes", discusses=True):
    return {"url": url, "relation": relation, "fix_covers_claim": covers, "discusses_this_api": discusses}


def g4_out(matches, fixed=False, verdict="pass"):
    return {"queries": [{"query": "q"}], "matches": matches, "fixed_on_main": fixed, "why": "", "verdict": verdict}


def g6_out(verdict="pass", unrelated=(), ok="yes"):
    return {"verdict": verdict, "hunks": [{"file": "f.py", "summary": "s", "needed": True, "why": ""}],
            "unrelated_changes": list(unrelated), "left_unfixed": [], "min_versions": {"ok": ok, "why": ""},
            "minimal_alternative": "", "why": ""}


def g8_out(verdict="pass", reproduced=True, patch=True, contained=True):
    return {"verdict": verdict, "reproduced": reproduced, "observed_output": "", "patch_verified": patch, "patch_check": "",
            "report_self_contained": contained, "confusions": [], "why": ""}


class G2(unittest.TestCase):
    def test_agrees_with_claim_not_library_passes(self):
        self.assertEqual(rg.verdict_g2(g2_meta("65536", "inf", "exact"), g2_out("65536.0"))[0], "pass")

    def test_agrees_with_library_fails(self):
        self.assertEqual(rg.verdict_g2(g2_meta("2.0", "1.0", "exact"), g2_out("1.0"))[0], "fail")

    def test_exact_rational_against_printed_double(self):
        meta = g2_meta("1.5372286728091292e+18", "-0.08333333333333333", "exact")
        self.assertEqual(rg.verdict_g2(meta, g2_out("1537228672809129301.25"))[0], "inconclusive")
        meta["claim"]["tolerance"] = "correctly rounded binary64"
        self.assertEqual(rg.verdict_g2(meta, g2_out("1537228672809129301.25"))[0], "pass")

    def test_prose_cannot_be_compared(self):
        verdict, result, summary = rg.verdict_g2(g2_meta("no zero-width bins", "9 zero-width bins"), g2_out("[1.0, 2.0]"))
        self.assertEqual(verdict, "inconclusive")
        self.assertIsNone(result["agrees_with_claim"])
        self.assertIn("Could not compare", summary)

    def test_crash_observation_is_not_compared(self):
        meta = g2_meta("nan", "Process killed by SIGFPE (signal 8); no value is returned", "exact")
        verdict, result, _ = rg.verdict_g2(meta, g2_out("nan"))
        self.assertEqual((verdict, result["agrees_with_claim"], result["agrees_with_library"]), ("pass", True, False))
        self.assertEqual(rg.verdict_g2(meta, g2_out("0.0"))[0], "inconclusive")
        # A literal the comparator declines (a one-element tuple against a scalar) is not "no value".
        self.assertIsNone(rg.verdict_g2(g2_meta("(1.0,)", "1.0", "exact"), g2_out("(1.0,)"))[1]["agrees_with_library"])

    def test_reference_that_calls_the_code_under_test_is_not_independent(self):
        out = g2_out("65536.0", called_code_under_test=True)
        self.assertEqual(rg.verdict_g2(g2_meta("65536", "inf", "exact"), out)[0], "inconclusive")


class G3(unittest.TestCase):
    def lane_a(self, verdict="pass", violated=True, supported=True, defeated=True):
        return {"verdict": verdict, "contract_violated": violated, "inputs_supported": supported, "citations": ["c"],
                "strongest_counterargument": "x", "counterargument_defeated": defeated, "why": ""}

    def refuter(self, concede, strength):
        return {"concede": concede, "sources": [], "best_argument": "x", "argument_type": "intended_design", "strength": strength, "why": ""}

    def test_contract_reader_needs_all_three(self):
        self.assertEqual(rg.verdict_g3("a", self.lane_a())[0], "pass")
        for field in ("violated", "supported", "defeated"):
            self.assertEqual(rg.verdict_g3("a", self.lane_a(**{field: False}))[0], "inconclusive")

    def test_refuter(self):
        self.assertEqual(rg.verdict_g3("refuter", self.refuter(True, "weak"))[0], "pass")
        self.assertEqual(rg.verdict_g3("refuter", self.refuter(False, "strong"))[0], "fail")
        self.assertEqual(rg.verdict_g3("refuter", self.refuter(False, "moderate"))[0], "inconclusive")


class G4(unittest.TestCase):
    def test_fixed_on_main_fails(self):
        self.assertEqual(rg.verdict_g4(REPO, g4_out([], fixed=True))[0], "fail")

    def test_exact_upstream_match_fails(self):
        self.assertEqual(rg.verdict_g4(REPO, g4_out([match(REPO + "/issues/1", "exact", covers="no")]))[0], "fail")

    def test_fix_that_covers_the_claim_fails(self):
        self.assertEqual(rg.verdict_g4(REPO, g4_out([match(REPO + "/pull/2")]))[0], "fail")

    def test_same_cause_discussing_this_function_goes_to_owner(self):
        verdict, _, _, notes = rg.verdict_g4(REPO, g4_out([match(REPO + "/pull/3", covers="no", discusses=True)]))
        self.assertEqual(verdict, "inconclusive")
        self.assertIn("owner", notes)

    def test_unknown_coverage_goes_to_owner(self):
        self.assertEqual(rg.verdict_g4(REPO, g4_out([match(REPO + "/pull/4", covers="unknown", discusses=False)]))[0], "inconclusive")

    def test_same_mistake_in_other_code_is_cited_not_blocking(self):
        verdict, _, summary, notes = rg.verdict_g4(REPO, g4_out([match(REPO + "/pull/5", covers="no", discusses=False)]))
        self.assertEqual(verdict, "pass")
        self.assertIn("1 in other code to cite", summary)
        self.assertIn(REPO + "/pull/5", notes)

    def test_registry_write_up_is_not_prior_art(self):
        other = "https://github.com/1337isnot1337/scientific-correctness/issues/9"
        self.assertEqual(rg.verdict_g4(REPO, g4_out([match(other, "exact")]))[0], "pass")
        self.assertEqual(rg.verdict_g4(REPO, g4_out([match(other, "exact")], verdict="fail"))[0], "inconclusive")

    def test_lookalike_repository_is_not_upstream(self):
        self.assertEqual(rg.verdict_g4(REPO, g4_out([match(REPO + "-fork/issues/1", "exact")]))[0], "pass")


class G5(unittest.TestCase):
    def out(self, scores, worth=True):
        keys = ("wrongness", "silence", "reach", "consequence")
        return {"scores": {k: {"score": s, "why": ""} for k, s in zip(keys, scores)}, "worth_reporting": worth, "why": ""}

    def test_bands(self):
        self.assertEqual(rg.verdict_g5(self.out([3, 3, 2, 2]))[1]["severity"], "S1")
        self.assertEqual(rg.verdict_g5(self.out([2, 2, 2, 1]))[1]["severity"], "S2")
        self.assertEqual(rg.verdict_g5(self.out([1, 1, 1, 1]))[1]["severity"], "S3")

    def test_s4_is_never_worth_reporting(self):
        self.assertEqual(rg.verdict_g5(self.out([1, 1, 1, 0]))[0], "fail")

    def test_agent_can_decline(self):
        self.assertEqual(rg.verdict_g5(self.out([3, 3, 3, 3], worth=False))[0], "fail")


class G6Review(unittest.TestCase):
    def test_clean_patch_passes(self):
        self.assertEqual(rg.verdict_g6_review(g6_out())[0], "pass")

    def test_unrelated_change_fails_even_if_agent_passed(self):
        verdict, result, _ = rg.verdict_g6_review(g6_out(unrelated=["renamed a variable"]))
        self.assertEqual(verdict, "fail")
        self.assertFalse(result["scope_ok"])

    def test_minimum_versions(self):
        self.assertEqual(rg.verdict_g6_review(g6_out(ok="no"))[0], "fail")
        verdict, result, _ = rg.verdict_g6_review(g6_out(ok="unknown"))
        self.assertEqual(verdict, "inconclusive")
        self.assertIsNone(result["min_versions_ok"])


class G8(unittest.TestCase):
    def test_pass_needs_reproduction_patch_and_self_contained_report(self):
        self.assertEqual(rg.verdict_g8(g8_out())[0], "pass")
        for field in ("reproduced", "patch", "contained"):
            self.assertEqual(rg.verdict_g8(g8_out(**{field: False}))[0], "inconclusive")


class G7Report(unittest.TestCase):
    def test_embedded_patch_is_the_patch_files(self):
        with TemporaryDirectory() as tmp:
            cand = Path(tmp)
            (cand / "patch").mkdir()
            (cand / "patch" / "fix.patch").write_text("--- a/f.py\n+++ b/f.py\n@@ -1,3 +1,3 @@\n x\n \n-y\n+z\n")
            (cand / "patch" / "test.patch").write_text("--- a/t.py\n+++ b/t.py\n@@ -1 +1,2 @@\n t\n+u\n")
            meta = {"patch": {"fix": "patch/fix.patch", "test": "patch/test.patch"}}
            retyped = "Text.\n\n```diff\n--- a/f.py\n+++ b/f.py\n@@ -1,3 +1,3 @@\n x\n-y\n+z\n```\n\nAfter.\n"
            fixed = rg.embed_patch(retyped, cand, meta)
            self.assertIn("```diff\n" + (cand / "patch" / "fix.patch").read_text() + (cand / "patch" / "test.patch").read_text() + "```", fixed)
            self.assertTrue(fixed.startswith("Text.") and fixed.endswith("After.\n"))
            self.assertEqual(rg.embed_patch("No diff block.\n", cand, meta), "No diff block.\n")


class PacketInputs(unittest.TestCase):
    def test_missing_upstream_copies_never_mean_the_working_directory(self):
        for g6 in (None, {"result": {}}, {"result": {"upstream_copies_dir": ""}}, {"result": {"upstream_copies_dir": "."}},
                   {"result": None}):
            self.assertIsNone(rg.upstream_copies(g6))

    def test_g6_lanes_have_separate_dependencies(self):
        with TemporaryDirectory() as tmp:
            cand = Path(tmp)
            (cand / "evidence").mkdir()
            for name in ("G1-2.json", "G6-3-script.json", "G6-1-review.json", "G7-1-a.json"):
                (cand / "evidence" / name).write_text("{}")
            self.assertEqual(rg.dependencies(cand, "G6", "script"), ["evidence/G1-2.json"])
            self.assertEqual(rg.dependencies(cand, "G6", "review"), ["evidence/G6-3-script.json"])
            self.assertEqual(rg.dependencies(cand, "G8", "a"), ["evidence/G6-1-review.json", "evidence/G6-3-script.json", "evidence/G7-1-a.json"])


class AgentIsolation(unittest.TestCase):
    """Only G4 may reach the web; no lane gets the owner's hooks, MCP servers or agent tools."""

    def command(self, agent, gate):
        seen = {}

        def fake_run(cmd, **kw):
            seen["cmd"] = cmd
            raise rg.subprocess.TimeoutExpired(cmd, 0)

        with TemporaryDirectory() as tmp, unittest.mock.patch.object(rg.subprocess, "run", fake_run):
            (Path(tmp) / "packet.json").write_text("{}")
            lane = {"G3": "refuter" if agent == "codex" else "a", "G6": "review"}.get(gate, "a")
            rg.run_agent(agent, gate, lane, Path(tmp))
        return seen["cmd"]

    def test_blind_codex_lanes_have_no_apps_and_no_web_search(self):
        for gate in sorted(rg.BLIND_NO_WEB - {"G6"}):
            cmd = " ".join(self.command("codex", gate))
            for flag in ("--ignore-user-config", "features.apps=false", "web_search=disabled", "features.hooks=false"):
                self.assertIn(flag, cmd, gate)

    def test_g4_keeps_the_github_app_and_web_search(self):
        cmd = " ".join(self.command("codex", "G4"))
        self.assertNotIn("features.apps=false", cmd)
        self.assertNotIn("web_search=disabled", cmd)
        self.assertIn("--ignore-user-config", cmd)

    def test_claude_lanes_load_no_user_settings_or_mcp(self):
        for gate in sorted(rg.BLIND_NO_WEB - {"G4"}):
            cmd = self.command("claude", gate)
            self.assertIn("--strict-mcp-config", cmd)
            self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project")
            denied = cmd[cmd.index("--disallowedTools") + 1:]
            for tool in ("WebSearch", "WebFetch", "Agent", "SendMessage"):
                self.assertIn(tool, denied, gate)


if __name__ == "__main__":
    unittest.main()

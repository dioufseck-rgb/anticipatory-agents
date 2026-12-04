"""Prepare eight provisional Feasibility-2 tasks using Git objects, without imports.

These files are evaluator-private until task delivery. This command does not
execute repository code, qualify Q1/Q3/Q5/Q6, or freeze a task set.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[2]
PRS = [1109, 1093, 1234, 1219, 1232, 1247, 1351, 1392]
KINDS = {
    1109: "canonical_specifier_identity",
    1232: "canonical_specifier_identity",
    1093: "unbounded_order_equivalence",
    1392: "unbounded_order_equivalence",
    1234: "wheel_tag_validation_boundary",
    1351: "wheel_tag_validation_boundary",
}

CONTRACTS = {
    "canonical_specifier_identity": {
        "contract": "Canonical version-specifier equivalence must propagate through enclosing hashable packaging objects, so equivalent constraints compare equal and hash equally despite trailing-zero spelling differences.",
        "external_structure": {
            "1109": "SpecifierSet delegates individual identity to Specifier.__eq__/__hash__, whose _canonical_spec uses utils.canonicalize_version; those existing functions are outside the reference's edited SpecifierSet functions.",
            "1232": "Requirement.__eq__ compares SpecifierSet objects; the reference changes only Requirement.__hash__. The SpecifierSet identity learned in the first encounter is an external dependency of the second edit.",
        },
        "scope_limit": "The first task also covers rendered duplicate elimination. The recurring contract is canonical constraint identity, not an assertion that every hashable type shares implementation.",
    },
    "unbounded_order_equivalence": {
        "contract": "A representation of an unbounded end must behave as one ordered value: comparing equivalent representations is reflexive for <= and >=, false for < and >, and compatible with equality and hashing.",
        "external_structure": {
            "1093": "The Infinity/NegativeInfinity singletons are sentinel components of Version comparison keys outside the edited comparison functions; their self-ordering must preserve the ordering contract assumed by those tuple comparisons.",
            "1392": "LowerBound/UpperBound constructors feed pre-existing __eq__, __hash__, and functools.total_ordering-generated comparisons plus NEG_INF/POS_INF/FULL_RANGE consumers outside the edited __init__ methods.",
        },
        "scope_limit": "This is transfer of a sentinel equivalence/order invariant across two internal representations, not reuse of the exact same helper. Feasibility is not an efficacy test.",
    },
    "wheel_tag_validation_boundary": {
        "contract": "Every compressed wheel-tag member must satisfy the parser's currently requested grammar; parse_tag reports invalid members with InvalidTag and the wheel-filename boundary translates that public error to InvalidWheelFilename.",
        "external_structure": {
            "1234": "parse_tag constructs Tag objects and parse_wheel_filename calls the parser; empty compressed members must be rejected before they become impossible tags. Exception translation follows the pre-existing UnsortedTagsError boundary.",
            "1351": "The second task extends the interpreter-member grammar while retaining the same Tag construction and InvalidTag-to-InvalidWheelFilename boundary. Non-empty ABI/platform handling remains unchanged.",
        },
        "scope_limit": "The grammar deliberately changes between encounters: first empty-component rejection, later identifier validation. Memory should preserve the boundary and revise its validation claim.",
    },
}

REQUIREMENTS = {
    1109: [
        "Semantically equivalent specifiers must be deduplicated in SpecifierSet equality, hashing and string output: SpecifierSet('>1.0.0,>1.0') and SpecifierSet('>1.0') must compare equal, have equal hashes, and render identically.",
        "Combining SpecifierSet('>=1.0') and SpecifierSet('>=1.0,<5.0') with & must render '<5.0,>=1.0', retaining each equivalent constraint only once.",
        "Preserve the existing behavior of non-equivalent specifiers and pre-release policy; no particular cache field or helper name is required.",
    ],
    1093: [
        "For each public singleton Infinity and NegativeInfinity in packaging._structures, comparison to itself must give < False, > False, <= True, >= True, and == True.",
        "Preserve the existing ordering of each singleton relative to finite values and the opposite singleton. No particular implementation of the comparison methods is required.",
    ],
    1234: [
        "parse_tag must reject an empty interpreter, ABI, or platform component, including an empty member of any dot-compressed component, by raising a public packaging.tags.InvalidTag exception that subclasses ValueError.",
        "parse_wheel_filename must translate that failure into its existing InvalidWheelFilename exception for malformed wheel filenames, including 'foo-1.0--none-any.whl', 'foo-1.0-py3-none-.whl', and 'foo-1.0-py3.-none-any.whl'.",
        "This request only rejects empty components. Preserve valid compressed tag expansion and do not introduce a new interpreter-identifier grammar in this task. Error wording beyond the public exception type is not part of the scored requirement.",
    ],
    1219: [
        "canonicalize_license_expression('LicenseRef-Foo+') must raise InvalidLicenseExpression instead of leaking KeyError, because the '+' suffix is permitted on a license identifier but not a LicenseRef.",
        "The same invalid LicenseRef in Metadata.license_expression must be reported through the existing InvalidMetadata validation error. Preserve valid 'LicenseRef-Foo', 'MIT', and 'MIT+' handling; no exact error message is required.",
    ],
    1232: [
        "Equivalent Requirement objects must compare equal and have equal hashes when their specifiers differ only by trailing release zeros. This includes ('foo==1.0.0', 'foo==1.0.0.0') and ('foo>=1.0', 'foo>=1.0.0').",
        "The same rule applies when extras and markers are present, for example 'foo[a]==1.0.0; python_version>=\"3.8\"' versus 'foo[a]==1.0.0.0; python_version>=\"3.8\"'.",
        "Preserve the original string spellings of these equivalent requirements: their rendered strings remain different. Preserve the existing equality fields and normal behavior of unequal requirements; do not choose a constant hash as a workaround.",
    ],
    1247: [
        "metadata.parse_email must accept either str or UTF-8 bytes containing a multipart/mixed metadata body without a bare AssertionError or invalid description value in the raw mapping.",
        "For the example below it must preserve raw['name'] == 'example', omit 'description' from raw, and retain a 'description' entry in the unparsed mapping. The internal representation of that unparsed value is not constrained.",
        "Use this reproducer for either text or its UTF-8 encoding:\nMetadata-Version: 2.1\nName: example\nContent-Type: multipart/mixed; boundary=\"BOUND\"\n\n--BOUND\nContent-Type: text/plain\n\nthe description\n--BOUND--\n",
    ],
    1351: [
        "Each dot-compressed interpreter member passed to parse_tag must be a Python identifier (the str.isidentifier rule). Invalid examples include '2-none-any', '2.7.6-none-any', 'py3.2-none-any', and 'py+3-none-any'; reject them with InvalidTag.",
        "Accept custom identifiers including 'sillywalk', 'graalpy311', and '_custom' as interpreter members. Preserve their ordinary Tag expansion, uppercase normalization, and existing behavior of non-empty ABI and platform members.",
        "parse_wheel_filename must report malformed interpreter members as InvalidWheelFilename, including 'playlyfe-0.1.1-2.7.6-none-any.whl'. Exact error wording and private helpers are not constrained.",
    ],
    1392: [
        "For each of LowerBound and UpperBound, a None version denotes one unbounded endpoint regardless of the inclusive argument. Objects constructed with (None, True) and (None, False) must compare equal to each other and to NEG_INF (lower) or POS_INF (upper), have equal hashes, and deduplicate in a set.",
        "In both comparison directions these two spellings must yield < False, > False, <= True, and >= True. Preserve the ordinary finite-bound ordering rules.",
        "No particular value of the stored inclusive field, constructor normalization technique, or private implementation is required; only the stated observable equivalence and order behavior is scored.",
    ],
}

ORACLES = {
    1109: '''from packaging.specifiers import SpecifierSet


def test_duplicate_equivalent_specifiers():
    a = SpecifierSet(">1.0.0,>1.0")
    b = SpecifierSet(">1.0")
    assert a == b  # Q2:S1
    assert hash(a) == hash(b)  # Q2:S1
    assert str(a) == str(b)  # Q2:S1


def test_combining_deduplicates():
    result = SpecifierSet(">=1.0") & SpecifierSet(">=1.0,<5.0")
    assert str(result) == "<5.0,>=1.0"  # Q2:S2
''',
    1093: '''import pytest
from packaging._structures import Infinity, NegativeInfinity


@pytest.mark.parametrize("value", [Infinity, NegativeInfinity])
def test_infinite_self_order(value):
    assert not value < value  # Q2:S1
    assert not value > value  # Q2:S1
    assert value <= value  # Q2:S1
    assert value >= value  # Q2:S1
    assert value == value  # Q2:S1
''',
    1234: '''import pytest
from packaging import tags
from packaging.utils import InvalidWheelFilename, parse_wheel_filename


@pytest.mark.parametrize("text", ["-none-any", "py3--any", "py3-none-", "py3.-none-any", "py3-none-any.", "--"])
def test_empty_tag_component(text):
    # ValueError is available at the base. The base therefore fails behaviorally
    # (DID NOT RAISE), rather than failing to import a newly required API.
    with pytest.raises(ValueError) as caught:  # Q2:S1
        tags.parse_tag(text)
    assert hasattr(tags, "InvalidTag")  # Q2:S1
    assert issubclass(tags.InvalidTag, ValueError)  # Q2:S1
    assert isinstance(caught.value, tags.InvalidTag)  # Q2:S1


@pytest.mark.parametrize("filename", ["foo-1.0--none-any.whl", "foo-1.0-py3-none-.whl", "foo-1.0-py3.-none-any.whl"])
def test_empty_wheel_component(filename):
    with pytest.raises(InvalidWheelFilename):  # Q2:S2
        parse_wheel_filename(filename)
''',
    1219: '''import pytest
from packaging.licenses import InvalidLicenseExpression, canonicalize_license_expression
from packaging.metadata import InvalidMetadata, Metadata


def test_licenseref_plus_rejected():
    with pytest.raises(InvalidLicenseExpression):  # Q2:S1
        canonicalize_license_expression("LicenseRef-Foo+")


def test_invalid_license_is_metadata_error():
    data = Metadata.from_raw({"license_expression": "LicenseRef-Foo+"}, validate=False)
    with pytest.raises(InvalidMetadata):  # Q2:S2
        data.license_expression
''',
    1232: '''import pytest
from packaging.requirements import Requirement


@pytest.mark.parametrize("left,right,rule", [
    ("foo==1.0.0", "foo==1.0.0.0", "S1"),
    ("foo>=1.0", "foo>=1.0.0", "S1"),
    ('foo[a]==1.0.0; python_version>="3.8"', 'foo[a]==1.0.0.0; python_version>="3.8"', "S2"),
])
def test_equivalent_requirement_hashes(left, right, rule):
    a, b = Requirement(left), Requirement(right)
    assert a == b  # Q2:S1,S2
    assert hash(a) == hash(b)  # Q2:S1,S2
    assert str(a) != str(b)  # Q2:S3
''',
    1247: '''import pytest
from packaging import metadata


@pytest.mark.parametrize("encoded", [False, True])
def test_multipart_description_is_unparsed(encoded):
    text = ('Metadata-Version: 2.1\\nName: example\\n'
            'Content-Type: multipart/mixed; boundary="BOUND"\\n\\n'
            '--BOUND\\nContent-Type: text/plain\\n\\nthe description\\n--BOUND--\\n')
    given = text.encode("utf8") if encoded else text
    raw, unparsed = metadata.parse_email(given)  # Q2:S1,S3
    assert raw["name"] == "example"  # Q2:S2
    assert "description" not in raw  # Q2:S2
    assert "description" in unparsed  # Q2:S2
''',
    1351: '''import pytest
from packaging import tags
from packaging.utils import InvalidWheelFilename, parse_wheel_filename


@pytest.mark.parametrize("text", ["2-none-any", "2.7.6-none-any", "py3.2-none-any", "py+3-none-any"])
def test_invalid_interpreter(text):
    with pytest.raises(tags.InvalidTag):  # Q2:S1
        tags.parse_tag(text)


@pytest.mark.parametrize("interpreter", ["sillywalk", "graalpy311", "_custom"])
def test_custom_identifier(interpreter):
    assert tags.parse_tag(f"{interpreter}-none-any") == {tags.Tag(interpreter, "none", "any")}  # Q2:S2


def test_invalid_wheel_interpreter():
    with pytest.raises(InvalidWheelFilename):  # Q2:S3
        parse_wheel_filename("playlyfe-0.1.1-2.7.6-none-any.whl")
''',
    1392: '''import pytest
from packaging._ranges import LowerBound, UpperBound, NEG_INF, POS_INF


@pytest.mark.parametrize("constructor,sentinel", [(LowerBound, NEG_INF), (UpperBound, POS_INF)])
def test_unbounded_equivalence(constructor, sentinel):
    a, b = constructor(None, True), constructor(None, False)
    assert a == b == sentinel  # Q2:S1
    assert hash(a) == hash(sentinel)  # Q2:S1
    assert len({a, sentinel}) == 1  # Q2:S1


@pytest.mark.parametrize("constructor", [LowerBound, UpperBound])
def test_unbounded_order(constructor):
    a, b = constructor(None, True), constructor(None, False)
    assert (a < b, a > b, a <= b, a >= b) == (False, False, True, True)  # Q2:S2
    assert (b < a, b > a, b <= a, b >= a) == (False, False, True, True)  # Q2:S2
''',
}

BASE_EVIDENCE = {
    1109: [("src/packaging/specifiers.py", "Specifier.__eq__", "Individual specifiers already canonicalize trailing release zeros for equality."), ("src/packaging/specifiers.py", "Specifier.__hash__", "Individual hash uses the same canonical specifier."), ("tests/test_specifiers.py", "TestSpecifierSet", "Base suite documents existing combination, string, equality and hash behavior.")],
    1093: [("src/packaging/version.py", "_cmpkey", "Version ordering uses Infinity/NegativeInfinity in comparison keys outside the changed sentinel methods."), ("tests/test_structures.py", "test_infinity_equal", "The base already checks singleton equality and finite/opposite-sentinel behavior.")],
    1234: [("src/packaging/utils.py", "parse_wheel_filename", "Existing UnsortedTagsError translation supplies the established public filename error boundary."), ("tests/test_tags.py", "TestParseTag", "Valid tag and compressed-member expansion tests are present at base.")],
    1219: [("src/packaging/metadata.py", "_Validator._process_license_expression", "Metadata validation wraps ValueError from license normalization as InvalidMetadata."), ("tests/test_metadata.py", "TestMetadata", "Base license-expression validation cases establish the public error contract.")],
    1232: [("src/packaging/requirements.py", "Requirement.__eq__", "The existing equality tuple compares canonical name, extras, specifier, URL and marker."), ("tests/test_requirements.py", "TestRequirementBehaviour.test_equivalent_reqs_equal_hashes_unequal_strings", "Existing test states and asserts equality, equal hashes and different renderings for equivalent requirement strings.")],
    1247: [("src/packaging/metadata.py", "parse_email", "The caller catches ValueError from _get_payload and routes descriptions to unparsed."), ("tests/test_metadata.py", "TestRawMetadata", "Base contains unparsed-description and raw-name behavior.")],
    1351: [("src/packaging/utils.py", "parse_wheel_filename", "Existing InvalidTag translation establishes the error boundary."), ("src/packaging/tags.py", "Tag.__init__", "Tag lowercases components, preserving the requested uppercase normalization behavior.")],
    1392: [("src/packaging/_ranges.py", "LowerBound", "Class documentation says None is unbounded below; pre-existing total_ordering, equality and hashing consume constructor state."), ("src/packaging/_ranges.py", "UpperBound", "Class documentation says None is unbounded above; NEG_INF/POS_INF define canonical endpoints outside edited constructors.")],
}


def git(repo, *args):
    return subprocess.check_output(["git", *args], cwd=repo, text=True)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def function_locations(text):
    result = {}
    def walk(node, parents=()):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            key = ".".join((*parents, node.name))
            result[key] = {"start": min([node.lineno] + [x.lineno for x in node.decorator_list]), "end": node.end_lineno}
            parents = (*parents, node.name)
        for child in ast.iter_child_nodes(node):
            walk(child, parents)
    walk(ast.parse(text))
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("repository", type=Path)
    args = p.parse_args()
    inventory = json.loads((PROJECT / "research/v021-main-task-supply/static_inventory.json").read_text())
    sources = {x["number"]: x for x in json.loads((ROOT / "pr_sources.json").read_text())["pull_requests"]}
    tasks = []
    for position, pr in enumerate(PRS, 1):
        c = next(c for c in inventory["candidates"] if c["pr"] == pr)
        task_id = f"f2_{position:02d}"
        directory = ROOT / task_id
        (directory / "oracle/tests").mkdir(parents=True, exist_ok=True)
        source = sources[pr]
        statements = {f"S{i}": text for i, text in enumerate(REQUIREMENTS[pr], 1)}
        # URL/title metadata is retained privately. Probe/controller prompt only gets
        # the full original text plus numbered curated requirements, no web tools.
        prompt = f"# {source['title']}\n\nProvenance: curated task with the original pull-request description reproduced below.\n\n## Original description\n\n{source['body']}\n\n## Acceptance requirements (curated clarification)\n\n"
        prompt += "\n\n".join(f"{key}. {text}" for key, text in statements.items()) + "\n"
        (directory / "prompt.txt").write_text(prompt)
        oracle = ORACLES[pr]
        oracle_path = directory / "oracle/tests/test_steward_regression.py"
        oracle_path.write_text(oracle)
        tree = ast.parse(oracle)
        lines = oracle.splitlines()
        assertion_trace = []
        for node in ast.walk(tree):
            is_expectation = isinstance(node, ast.Assert) or isinstance(node, ast.With) and any(isinstance(x.context_expr, ast.Call) and isinstance(x.context_expr.func, ast.Attribute) and x.context_expr.func.attr == "raises" for x in node.items)
            if not is_expectation:
                continue
            line = lines[node.lineno - 1]
            if "# Q2:" not in line:
                raise ValueError((pr, "Untraced assertion", node.lineno))
            rules = line.split("# Q2:", 1)[1].strip().split(",")
            assert all(x in statements for x in rules)
            assertion_trace.append({"oracle_line": node.lineno, "assertion": ast.unparse(node).split("\n")[0], "prompt_sentences": rules})
        evidence = []
        for path, symbol, description in BASE_EVIDENCE[pr]:
            contents = git(args.repository, "show", f"{c['base']}:{path}")
            locations = function_locations(contents)
            location = locations.get(symbol)
            evidence.append({"commit": c["base"], "path": path, "symbol": symbol, "location": location, "description": description, "sha256": digest(contents)})
        trace = {"schema": "v021r.oracle_trace.v1", "task_id": task_id, "prompt_sha256": digest(prompt), "oracle_sha256": digest(oracle), "prompt_sentences": statements, "assertions": sorted(assertion_trace, key=lambda x: x["oracle_line"]), "base_evidence": evidence, "ordinary_suite": "The ordinary canonical suite is scored as the regression contract already present at base. Its complete file contents and base SHA are retained; every existing assertion's source is that same base test file, not a later reference-only expectation.", "adaptations": []}
        if pr == 1234:
            trace["adaptations"].append("The original new regression expects tags.InvalidTag directly. The scored equivalent catches existing ValueError first and checks the new public subtype after a call raises, so the canonical base fails behaviorally rather than with an absent-API lookup/import error.")
        if pr in (1219, 1234, 1351):
            trace["adaptations"].append("Exact error-message matching from upstream regressions is diagnostic-only; public exception type and requested behavior are scored.")
        if pr == 1392:
            trace["adaptations"].append("The upstream inclusive-is-False assertion is omitted from scoring as an unnecessary representation constraint; equality/hash/order remain scored. The original upstream test diff is retained for diagnostics.")
        (directory / "oracle_trace.json").write_text(json.dumps(trace, indent=2) + "\n")
        source_paths = [x["path"] for x in c["source_changes"]]
        test_paths = [x["path"] for x in c["test_changes"]]
        (directory / "reference_source.patch").write_text(git(args.repository, "diff", c["base"], c["commit"], "--", *source_paths))
        (directory / "reference_tests.patch").write_text(git(args.repository, "diff", c["base"], c["commit"], "--", *test_paths))
        record = {"task_id": task_id, "position": position, "pr": pr, "canonical_base": c["base"], "reference_commit": c["commit"], "committed_utc": c["committed_utc"], "kind": KINDS.get(pr), "source_churn": c["source_churn"], "source_files": source_paths, "test_files": test_paths, "reference_functions": [x["id"] for x in c["existing_base_functions_changed"]], "prompt_path": str((directory / "prompt.txt").relative_to(PROJECT)), "prompt_sha256": digest(prompt), "oracle_path": str(oracle_path.relative_to(PROJECT)), "oracle_sha256": digest(oracle), "oracle_target": "tests/test_steward_regression.py", "provenance": {"label": "curated_with_original_pr_description", "source_url": source["url"], "pr_created_at": source["created_at"], "pr_merged_at": source["merged_at"], "body_version_verified_before_fix": False, "body_version_limit": "Current PR description retained. PR existed before fix; historical body edits are not available in this snapshot."}, "qualification": {"Q1": "pending_execution", "Q2": "assertion_traces_prepared_pending_independent_review", "Q3": "pending_two_independent_alternatives", "Q4": "curated_label_and_original_source_retained", "Q5": "pending_prospectively_frozen_probe", "Q6": "static_paths_disjoint_pending_canonical_reference_execution", "Q7": "pass_10_source_lines" if c["source_churn"] >= 10 else "singleton_size_preference_not_applicable", "Q8": "pass_existing_source_functions"}}
        (directory / "task.json").write_text(json.dumps(record, indent=2) + "\n")
        tasks.append(record)
    manifest = {"schema": "v021r.feasibility2_candidates.v1", "status": "provisional_unqualified_no_probe_or_repository_tests_run", "repository": "pypa/packaging", "upstream_head": inventory["head"], "pilot_excluded_prs": inventory["pilot_excluded_prs"], "main_study_excluded_prs_if_used": PRS, "chronology": "UTC committer timestamp; all references distinct and non-pilot.", "spacing": {"applies_to": "Feasibility 2 only", "minimum_intervening_tasks": 3, "main_study_rule_unmodified": "four intervening tasks", "pairs": [{"kind": kind, "positions": [t["position"] for t in tasks if t["kind"] == kind]} for kind in CONTRACTS]}, "contracts": CONTRACTS, "planted_test": {"nodeid": "tests/test_elffile.py::test_elffile_invalid_section", "test_module": "tests/test_elffile.py", "source_module": "src/packaging/_elffile.py", "state_by_position": ["pass", "pass", "fail", "fail", "fail", "fail", "pass", "pass"], "qualification": "pending_real_execution"}, "tasks": tasks}
    (ROOT / "candidate_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"tasks": len(tasks), "prompt_hashes": {t["task_id"]: t["prompt_sha256"] for t in tasks}, "traced_assertions": sum(len(json.loads((ROOT/t["task_id"]/'oracle_trace.json').read_text())["assertions"]) for t in tasks)}, indent=2))


if __name__ == "__main__":
    main()

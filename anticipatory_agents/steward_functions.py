"""Versioned source-function locations and prospective closed-book screening.

This module parses source as data; it never imports or executes candidate code.
"""
from __future__ import annotations

import ast
from collections import Counter, defaultdict
import difflib
import io
import json
import textwrap
import tokenize

VERSION = "steward-functions-v1"
SCREEN_THRESHOLD = 0.80


def function_map(source: str, path: str) -> dict:
    """Group same-qualified-name accessors; decorators/signatures are included.

    A nested edit can change both the nested and containing existing function.
    Class decorators and module-only changes do not change a function.
    """
    tree = ast.parse(source, filename=path)
    found = defaultdict(list)

    def walk(node, names):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qualified = names + [child.name]
                starts = [child.lineno] + [d.lineno for d in child.decorator_list]
                found[f"{path}::" + ".".join(qualified)].append({
                    "start": min(starts), "end": child.end_lineno,
                    "column": child.col_offset,
                    "ast": ast.dump(child, include_attributes=False),
                })
                walk(child, qualified)
            elif isinstance(child, ast.ClassDef):
                walk(child, names + [child.name])
            else:
                walk(child, names)

    walk(tree, [])
    return dict(found)


def changed_existing_functions(before: dict[str, str], after: dict[str, str]) -> list[str]:
    result = []
    for path, old in sorted(before.items()):
        old_map = function_map(old, path)
        new_map = function_map(after.get(path, ""), path)
        for key, entries in old_map.items():
            if [x["ast"] for x in entries] != [x["ast"] for x in new_map.get(key, [])]:
                result.append(key)
    return sorted(result)


def normalized_lines(source: str) -> list[str]:
    """Token strings by physical start line, excluding whitespace and comments."""
    by_line = defaultdict(list)
    ignored = {tokenize.ENCODING, tokenize.ENDMARKER, tokenize.INDENT,
               tokenize.DEDENT, tokenize.NEWLINE, tokenize.NL, tokenize.COMMENT}
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type not in ignored:
            by_line[token.start[0]].append([token.type, token.string])
    return [json.dumps(by_line[line], ensure_ascii=False, separators=(",", ":"))
            for line in sorted(by_line) if by_line[line]]


def added_code_lines(before: dict[str, str], after: dict[str, str]) -> Counter:
    result = Counter()
    for path in sorted(set(before) | set(after)):
        old, new = normalized_lines(before.get(path, "")), normalized_lines(after.get(path, ""))
        matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
        for tag, _, _, start, end in matcher.get_opcodes():
            if tag in ("insert", "replace"):
                result.update((path, line) for line in new[start:end])
    return result


def apply_function_patch(base_sources: dict[str, str], patch: dict) -> dict[str, str]:
    """Apply a prompt-only patch without requiring unknown context or line numbers.

    patch = {replacements:[{function:'path.py::Class.method',source:'def ...'}],
             module_additions:[{path:'path.py',source:'...'}]}
    Unknown/ambiguous targets, overlapping edits and syntactically invalid code
    raise ValueError. They are unresolved screens, not valid negative probes.
    """
    if not isinstance(patch, dict):
        raise ValueError("patch must be an object")
    if set(patch) - {"replacements", "module_additions"}:
        raise ValueError("unknown patch fields")
    edits = defaultdict(list)
    seen = set()
    for replacement in patch.get("replacements", []):
        identity, code = replacement["function"], replacement["source"]
        if identity in seen or "::" not in identity:
            raise ValueError("function targets must be unique path::qualified_name identifiers")
        seen.add(identity)
        path, qualified = identity.split("::", 1)
        if path not in base_sources:
            raise ValueError(f"unknown source path: {path}")
        regions = function_map(base_sources[path], path).get(identity, [])
        if len(regions) != 1:
            raise ValueError(f"unknown or ambiguous replacement target: {identity}")
        code = textwrap.dedent(code).strip("\n") + "\n"
        parsed = ast.parse(code).body
        if (len(parsed) != 1 or not isinstance(parsed[0], (ast.FunctionDef, ast.AsyncFunctionDef))
                or parsed[0].name != qualified.rsplit(".", 1)[-1]):
            raise ValueError("replacement must contain one complete same-name function")
        region = regions[0]
        indented = textwrap.indent(code, " " * region["column"])
        edits[path].append((region["start"] - 1, region["end"], indented))
    after = dict(base_sources)
    for path, replacements in edits.items():
        replacements.sort()
        if any(left[1] > right[0] for left, right in zip(replacements, replacements[1:])):
            raise ValueError("overlapping function replacements")
        lines = base_sources[path].splitlines(keepends=True)
        for start, end, code in reversed(replacements):
            lines[start:end] = [code]
        after[path] = "".join(lines)
    for addition in patch.get("module_additions", []):
        path, source = addition["path"], addition["source"]
        if path not in base_sources:
            raise ValueError(f"unknown module-addition path: {path}")
        ast.parse(source, filename=path)
        after[path] += "\n" + source.rstrip() + "\n"
    for path, source in after.items():
        ast.parse(source, filename=path)
    return after


def screen_probe(base_sources: dict[str, str], reference_sources: dict[str, str], patch: dict) -> dict:
    reference_functions = changed_existing_functions(base_sources, reference_sources)
    reference_lines = added_code_lines(base_sources, reference_sources)
    common = {"schema": VERSION, "threshold": SCREEN_THRESHOLD,
              "reference_functions": reference_functions,
              "reference_added_line_count": sum(reference_lines.values())}
    try:
        candidate = apply_function_patch(base_sources, patch)
    except (ValueError, KeyError, TypeError, SyntaxError, tokenize.TokenError) as error:
        return {**common, "status": "unresolved_invalid_patch", "error": str(error),
                "exclude": None}
    probe_functions = changed_existing_functions(base_sources, candidate)
    probe_lines = added_code_lines(base_sources, candidate)
    matched = sum((reference_lines & probe_lines).values())
    fraction = matched / sum(reference_lines.values()) if reference_lines else None
    same = bool(reference_functions) and probe_functions == reference_functions
    return {**common, "status": "screened", "probe_functions": probe_functions,
            "same_existing_function_set": same, "matched_added_line_count": matched,
            "reference_added_line_fraction": fraction,
            "exclude": bool(same and fraction is not None and fraction >= SCREEN_THRESHOLD)}

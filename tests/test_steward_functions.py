import unittest

from anticipatory_agents.steward_functions import (
    apply_function_patch, changed_existing_functions, screen_probe,
)


class FunctionScreenTests(unittest.TestCase):
    def test_signature_decorator_nested_and_class_only(self):
        old = {"x.py": "@old\nclass C:\n    @deco\n    def f(self, x=1):\n        def g():\n            return 1\n        return g()\n"}
        class_only = {"x.py": old["x.py"].replace("@old", "@new")}
        self.assertEqual(changed_existing_functions(old, class_only), [])
        nested = {"x.py": old["x.py"].replace("return 1", "return 2")}
        self.assertEqual(changed_existing_functions(old, nested), ["x.py::C.f", "x.py::C.f.g"])

    def test_screen_requires_set_and_line_overlap(self):
        base = {"x.py": "def f(x):\n    return x\n\ndef g(x):\n    return x\n"}
        ref = {"x.py": base["x.py"].replace("return x", "return x + 1", 1)}
        identical = {"replacements": [{"function": "x.py::f", "source": "def f(x):\n    return x + 1\n"}]}
        self.assertTrue(screen_probe(base, ref, identical)["exclude"])
        different = {"replacements": [{"function": "x.py::f", "source": "def f(x):\n    return 1 + x\n"}]}
        self.assertFalse(screen_probe(base, ref, different)["exclude"])
        extra = {"replacements": identical["replacements"] + [{"function": "x.py::g", "source": "def g(x):\n    return x + 1\n"}]}
        self.assertFalse(screen_probe(base, ref, extra)["exclude"])

    def test_ignores_comment_and_formatting_preserves_literals(self):
        base = {"x.py": "def f(x):\n    return x\n"}
        ref = {"x.py": "def f(x):\n    return x + 'a'\n"}
        patch = {"replacements": [{"function": "x.py::f", "source": "def f(x):\n  # comment\n  return x+'a'\n"}]}
        self.assertTrue(screen_probe(base, ref, patch)["exclude"])
        patch["replacements"][0]["source"] = "def f(x):\n    return x + 'b'\n"
        self.assertFalse(screen_probe(base, ref, patch)["exclude"])

    def test_bad_target_is_unresolved_and_no_patch_is_valid(self):
        base = {"x.py": "def f(x):\n    return x\n"}
        ref = {"x.py": "def f(x):\n    return x + 1\n"}
        bad = {"replacements": [{"function": "x.py::nope", "source": "def nope(x):\n    return x\n"}]}
        self.assertIsNone(screen_probe(base, ref, bad)["exclude"])
        self.assertFalse(screen_probe(base, ref, {})["exclude"])

    def test_method_indent_and_nonexecuted_source(self):
        base = {"x.py": "class C:\n    def f(self):\n        return 0\n"}
        patch = {"replacements": [{"function": "x.py::C.f", "source": "def f(self):\n    raise RuntimeError('must never execute')\n"}]}
        changed = apply_function_patch(base, patch)
        self.assertEqual(changed_existing_functions(base, changed), ["x.py::C.f"])


if __name__ == "__main__":
    unittest.main()

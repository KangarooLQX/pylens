"""Tests for complexity, nesting and function metadata helpers."""

from __future__ import annotations

import ast
import unittest

from pylens.astutils import (
    collect_function_infos,
    compute_complexity,
    compute_nesting,
    count_parameters,
)


def parse(source: str):
    return ast.parse(source)


def first_function(source: str):
    tree = parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return node
    raise AssertionError("no function found")


class ComplexityTests(unittest.TestCase):
    def test_straight_line_function_complexity_is_one(self):
        fn = first_function("def f():\n    x = 1\n    return x\n")
        self.assertEqual(compute_complexity(fn), 1)

    def test_if_and_else_each_add_one(self):
        fn = first_function(
            "def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n"
        )
        self.assertEqual(compute_complexity(fn), 2)

    def test_elif_chain_adds_one_per_branch(self):
        fn = first_function(
            "def f(x):\n    if x == 1:\n        return 1\n"
            "    elif x == 2:\n        return 2\n    else:\n        return 3\n"
        )
        self.assertEqual(compute_complexity(fn), 3)

    def test_loop_and_while_add_one(self):
        fn = first_function(
            "def f(items):\n    for i in items:\n        while i:\n            i -= 1\n"
        )
        self.assertEqual(compute_complexity(fn), 3)

    def test_except_handler_adds_one(self):
        fn = first_function(
            "def f():\n    try:\n        return 1\n    except ValueError:\n        return 2\n"
        )
        self.assertEqual(compute_complexity(fn), 2)

    def test_bool_op_adds_operands_minus_one(self):
        fn = first_function("def f(a, b, c):\n    return a and b and c\n")
        self.assertEqual(compute_complexity(fn), 3)

    def test_if_expression_adds_one(self):
        fn = first_function("def f(x):\n    return 1 if x else 0\n")
        self.assertEqual(compute_complexity(fn), 2)

    def test_comprehension_if_adds_one(self):
        fn = first_function("def f(items):\n    return [x for x in items if x > 0]\n")
        self.assertEqual(compute_complexity(fn), 2)

    def test_nested_function_not_counted_in_parent(self):
        fn = first_function(
            "def outer(x):\n    def inner(y):\n        if y:\n            return 1\n        return 0\n"
            "    return inner(x)\n"
        )
        self.assertEqual(compute_complexity(fn), 1)

    def test_nested_function_has_own_complexity(self):
        tree = parse(
            "def outer(x):\n    def inner(y):\n        if y:\n            return 1\n        return 0\n"
            "    return inner(x)\n"
        )
        infos = collect_function_infos(tree, "m.py")
        by_name = {i.name: i for i in infos}
        self.assertEqual(by_name["inner"].complexity, 2)
        self.assertEqual(by_name["outer"].complexity, 1)


class NestingTests(unittest.TestCase):
    def test_flat_function_has_depth_zero(self):
        fn = first_function("def f():\n    return 1\n")
        self.assertEqual(compute_nesting(fn), 0)

    def test_if_for_if_is_depth_three(self):
        fn = first_function(
            "def f(items):\n    if items:\n        for i in items:\n"
            "            if i:\n                return i\n    return 0\n"
        )
        self.assertEqual(compute_nesting(fn), 3)

    def test_elif_does_not_increase_depth(self):
        fn = first_function(
            "def f(x):\n    if x == 1:\n        return 1\n    elif x == 2:\n        return 2\n"
            "    elif x == 3:\n        return 3\n    return 0\n"
        )
        self.assertEqual(compute_nesting(fn), 1)

    def test_else_branch_adds_one_level(self):
        fn = first_function(
            "def f(x):\n    if x:\n        return 1\n    else:\n        y = x\n"
            "        if x > 1:\n            return 2\n    return 0\n"
        )
        self.assertEqual(compute_nesting(fn), 2)

    def test_try_with_and_handler_are_counted(self):
        fn = first_function(
            "def f():\n    try:\n        with open('x') as h:\n            if h:\n                return 1\n"
            "    except OSError:\n        return 0\n"
        )
        self.assertEqual(compute_nesting(fn), 3)

    def test_nested_function_not_counted_in_parent(self):
        fn = first_function(
            "def outer():\n    def inner():\n        if True:\n            if True:\n                return 1\n"
            "    return inner\n"
        )
        self.assertEqual(compute_nesting(fn), 0)


class ParameterAndInfoTests(unittest.TestCase):
    def test_self_is_not_counted_for_method(self):
        fn = first_function("class C:\n    def m(self, a, b):\n        return a + b\n")
        self.assertEqual(count_parameters(fn, is_method=True), 2)

    def test_cls_is_not_counted_for_classmethod(self):
        fn = first_function(
            "class C:\n    @classmethod\n    def m(cls, a):\n        return a\n"
        )
        self.assertEqual(count_parameters(fn, is_method=True), 1)

    def test_regular_function_counts_all_arguments(self):
        fn = first_function("def f(a, b, *args, c=1, **kwargs):\n    pass\n")
        self.assertEqual(count_parameters(fn, is_method=False), 5)

    def test_keyword_only_and_positional_only_are_counted(self):
        fn = first_function("def f(a, /, b, *, c=1):\n    pass\n")
        self.assertEqual(count_parameters(fn, is_method=False), 3)

    def test_qualname_and_method_flag_for_nested_scopes(self):
        tree = parse(
            "class Outer:\n    class Inner:\n        def method(self):\n            pass\n"
            "def top():\n    def inner():\n        pass\n"
        )
        infos = {i.qualified_name: i for i in collect_function_infos(tree, "m.py")}
        self.assertIn("Outer.Inner.method", infos)
        self.assertTrue(infos["Outer.Inner.method"].is_method)
        self.assertEqual(infos["Outer.Inner.method"].class_name, "Inner")
        self.assertIn("top.inner", infos)
        self.assertFalse(infos["top.inner"].is_method)
        self.assertIsNone(infos["top.inner"].class_name)

    def test_private_flag(self):
        tree = parse("def _private():\n    pass\n\ndef __dunder__():\n    pass\n")
        infos = {i.name: i for i in collect_function_infos(tree, "m.py")}
        self.assertTrue(infos["_private"].is_private)
        self.assertFalse(infos["__dunder__"].is_private)

    def test_docstring_flag_and_line_count(self):
        tree = parse('def f():\n    """doc"""\n    x = 1\n    return x\n')
        info = collect_function_infos(tree, "m.py")[0]
        self.assertTrue(info.has_docstring)
        self.assertEqual(info.line_count, 4)
        self.assertEqual(info.line, 1)
        self.assertEqual(info.end_line, 4)


if __name__ == "__main__":
    unittest.main()

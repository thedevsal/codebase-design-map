"""Python: imports (static, importlib, __import__) and file paths written as strings in code.

Only the syntax tree is used. Comments and docstrings are skipped here; the `comments` channel
records them, and they never count as evidence.
"""
import ast

from cdmap.channels.base import Channel, register
from cdmap.evidence import Evidence

IMPORT_FUNCS = {"import_module", "__import__"}


def parse(project, rel):
    try:
        return ast.parse(project.read(rel), filename=rel)
    except (SyntaxError, ValueError) as e:
        project.warn(f"{rel}: not parsed, Python channels skipped it ({e.__class__.__name__}: {e})")
        return None


def docstring_ids(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                ids.add(id(first.value))
    return ids


def _func_name(call):
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")


def literal_prefix(node):
    """The constant start of a computed string: "a.b." + x, f"a.b.{x}", "a.b.{}".format(x)."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
            return node.left.value
        return literal_prefix(node.left)
    if isinstance(node, ast.JoinedStr) and node.values:
        first = node.values[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            return first.value
    if isinstance(node, ast.Call) and _func_name(node) == "format" and isinstance(node.func, ast.Attribute):
        base = node.func.value
        if isinstance(base, ast.Constant) and isinstance(base.value, str):
            return base.value.split("{", 1)[0]
    return None


@register
class PythonImports(Channel):
    name = "imports"
    help = "import / from-import (absolute and relative), importlib.import_module and __import__"

    def collect(self, project):
        for rel in project.sources:
            if not rel.endswith(".py"):
                continue
            tree = parse(project, rel)
            if tree is None:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        yield from self._module(project, rel, node.lineno, alias.name, 0, "import " + alias.name)
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    text = f"from {'.' * node.level}{mod} import " + ", ".join(a.name for a in node.names)
                    yield from self._module(project, rel, node.lineno, mod, node.level, text)
                    for alias in node.names:
                        sub = f"{mod}.{alias.name}" if mod else alias.name
                        t = project.module_file(sub, rel, node.level)
                        if t and t != rel:
                            yield Evidence(t, self.name, "edge", rel, node.lineno, text)
                elif isinstance(node, ast.Call) and _func_name(node) in IMPORT_FUNCS and node.args:
                    arg = node.args[0]
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        t = project.module_file(arg.value)
                        if t and t != rel:
                            yield Evidence(t, self.name, "edge", rel, node.lineno, f"{_func_name(node)}({arg.value!r})")
                        continue
                    prefix = literal_prefix(arg)
                    if prefix and "." in prefix:
                        for t, dotted in project.modules_with_prefix(prefix):
                            if t != rel:
                                yield Evidence(t, self.name, "dynamic", rel, node.lineno,
                                               f"{_func_name(node)}({prefix!r} + ...) could load {dotted}")

    def _module(self, project, rel, line, dotted, level, text):
        parts = dotted.split(".") if dotted else []
        names = [".".join(parts[: i + 1]) for i in range(len(parts))] or [""]
        for name in names:
            t = project.module_file(name, rel, level)
            if t and t != rel:
                yield Evidence(t, self.name, "edge", rel, line, text)


@register
class PythonStrings(Channel):
    name = "code_strings"
    help = "file paths and dotted module names written as strings in Python (open, subprocess, spec_from_file_location...)"

    def collect(self, project):
        for rel in project.sources:
            if not rel.endswith(".py"):
                continue
            tree = parse(project, rel)
            if tree is None:
                continue
            docs = docstring_ids(tree)
            call_args, in_list = set(), set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    for a in list(node.args) + [k.value for k in node.keywords]:
                        if isinstance(a, (ast.List, ast.Tuple)):
                            call_args.add(id(a))
            for node in ast.walk(tree):
                if isinstance(node, (ast.List, ast.Tuple, ast.Set)) and id(node) not in call_args:
                    in_list.update(id(e) for e in node.elts)
                elif isinstance(node, ast.Dict):
                    in_list.update(id(k) for k in node.keys if k is not None)
                elif isinstance(node, ast.Compare):
                    in_list.update(id(e) for e in [node.left, *node.comparators])
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Constant) and isinstance(node.value, str)) or id(node) in docs:
                    continue
                s = node.value
                kind = "listed" if id(node) in in_list else "edge"
                targets = project.name_targets(s, rel)
                if not targets and s.count(".") >= 1 and s.replace(".", "").replace("_", "").isalnum():
                    mod = project.module_file(s)
                    targets = [mod] if mod else []
                for t in targets:
                    if t != rel:
                        detail = ("named in a list or comparison, not a call: " if kind == "listed" else "") + repr(s)
                        yield Evidence(t, self.name, kind, rel, node.lineno, detail)

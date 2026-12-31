"""A fingerprint of the code behind a saved result, so that parts of a long run made by different
versions are never added up as one.

It covers a module and every module of this project that it imports, directly or not, wherever the
import stands, and the versions of Python, numpy and scipy. Comments, docstrings and layout do not
count. Any other change does, even one that alters no number: the price of a false alarm is a quick
check, and that of a missed change is a wrong result.
"""

import ast
import hashlib
import importlib.util
import platform
from functools import lru_cache
from pathlib import Path

import numpy
import scipy

PROJECT = "fish_"


def _file(name: str) -> Path | None:
    """The source of module ``name``; None if there is no such module."""
    try:
        spec = importlib.util.find_spec(name)
    except ModuleNotFoundError:
        return None  # its parent is a module and not a package
    return Path(spec.origin) if spec and spec.origin else None


def _imports(tree: ast.Module) -> set[str]:
    """What a module may import from this project. ``from a import b`` may mean module a.b."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module is None:
                raise ValueError("a relative import: this project has none, and it is not followed")
            found |= {node.module, *(f"{node.module}.{alias.name}" for alias in node.names)}
    return {name for name in found if name.startswith(PROJECT)}


def _bare(tree: ast.Module) -> str:
    """The code without its docstrings, nor any other string that stands alone."""
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list):
            node.body = [  # type: ignore[attr-defined]
                line
                for line in body
                if not (
                    isinstance(line, ast.Expr)
                    and isinstance(line.value, ast.Constant)
                    and isinstance(line.value.value, str)
                )
            ]
    return ast.dump(tree)


def modules(name: str) -> dict[str, str]:
    """The bare code of ``name`` and of all it imports from this project, by module."""
    found: dict[str, str] = {}
    todo = [name]
    while todo:
        module = todo.pop()
        path = None if module in found else _file(module)
        if path is None:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        todo += sorted(_imports(tree))
        parent = module.rpartition(".")[0]
        todo += [parent] if parent else []
        found[module] = _bare(tree)
    return found


@lru_cache
def fingerprint(name: str) -> str:
    """16 hexadecimal digits for the code of ``name``. Read once in each process, so files changed
    during a run do not change what the run calls itself."""
    digest = hashlib.sha256()
    for part in (platform.python_version(), numpy.__version__, scipy.__version__):
        digest.update(part.encode() + b"\0")
    for module, code in sorted(modules(name).items()):
        digest.update(module.encode() + b"\0" + code.encode() + b"\0")
    return digest.hexdigest()[:16]

"""Every profile must hand TiledWriter to the RunEngine through BufferingWrapper.

The RunEngine calls subscribed callbacks inline on its event loop, so a bare
TiledWriter makes every Tiled HTTP round-trip part of the scan: a slow Tiled
server keeps the detector's file open after the last frame and stretches a
plain count by seconds (XPD-D, 2026-11-30, bp.count on pilatus1/dexela1).
"""

import ast
from pathlib import Path

import pytest

PROFILES = sorted(
    (Path(__file__).parents[1] / "src" / "xpd_tools" / "profiles").glob("*.py")
)


def _name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _bare_tiled_writers(source: str) -> list[int]:
    tree = ast.parse(source)
    wrapped = {
        id(arg)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and _name(node.func) == "BufferingWrapper"
        for arg in node.args
    }
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and _name(node.func) == "TiledWriter"
        and id(node) not in wrapped
    ]


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_tiled_writer_is_buffered(profile: Path):
    bare = _bare_tiled_writers(profile.read_text())
    assert not bare, (
        f"{profile.name}: TiledWriter at line(s) {bare} is not wrapped in "
        "BufferingWrapper, so Tiled latency blocks acquisition"
    )

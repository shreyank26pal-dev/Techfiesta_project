"""The every-choice check (plan section 5, 6.1).

A paper is a tree. A leaf is a question slot; a group says "attempt k of
its children". For one CO, a leaf is worth its marks if it tests the CO and
0 otherwise. Taking the k smallest children at every group, bottom-up, gives
the lowest marks any student can be tested on for that CO, and the leaves
picked on the way are the example shown to the teacher.

Why k-smallest is exact: the children of a group are independent choices,
so the student's minimum for the group is the sum of the k smallest
children minima. tests/test_everypath.py checks this against brute force.
"""

from __future__ import annotations

from typing import Any, Union

Leaf = dict[str, Any]   # {"id", "marks", "co_id"}
Group = dict[str, Any]  # {"attempt", "children": [...]}
Node = Union[Leaf, Group]


def lowest(node: Node, co: str) -> tuple[int, list[str]]:
    """Return (lowest marks a student can get on this CO, questions they pick)."""
    if "children" not in node:
        return (node["marks"] if node.get("co_id") == co else 0), [node["id"]]
    results = [lowest(child, co) for child in node["children"]]
    results.sort(key=lambda r: r[0])  # stable: ties keep paper order
    picked = results[: node["attempt"]]
    return sum(m for m, _ in picked), [q for _, ids in picked for q in ids]

"""The every-choice check must equal trying every combination (plan section 12)."""

from itertools import combinations, product

from hypothesis import given, settings
from hypothesis import strategies as st

from app.engines.everypath import lowest


def all_totals(node, co):
    """Every CO total a student could end up with, by trying every combination."""
    if "children" not in node:
        return [node["marks"] if node.get("co_id") == co else 0]
    out = set()
    for picked in combinations(node["children"], node["attempt"]):
        for combo in product(*(all_totals(c, co) for c in picked)):
            out.add(sum(combo))
    return sorted(out)


COS = ["CO1", "CO2", "CO3", None]


_ids = iter(range(10**9))


@st.composite
def trees(draw, depth=0):
    """Random small papers: groups ("attempt k of n") nested up to 3 levels."""
    if depth >= 3 or (depth > 0 and draw(st.booleans())):
        return {"id": f"Q{next(_ids)}", "marks": draw(st.integers(1, 10)),
                "co_id": draw(st.sampled_from(COS))}
    children = draw(st.lists(trees(depth=depth + 1), min_size=1, max_size=4))
    return {"attempt": draw(st.integers(1, len(children))), "children": children}


def leaves(node):
    if "children" not in node:
        return {node["id"]: node}
    out = {}
    for c in node["children"]:
        out.update(leaves(c))
    return out


@settings(max_examples=1000, deadline=None)
@given(trees(), st.sampled_from(["CO1", "CO2", "CO3"]))
def test_matches_brute_force(tree, co):
    got, picked = lowest(tree, co)
    assert got == min(all_totals(tree, co))
    # the example questions really give that total
    by_id = leaves(tree)
    assert sum(by_id[q]["marks"] for q in picked if by_id[q].get("co_id") == co) == got


def test_or_choice():
    # Q1 OR Q2: only one is answered
    tree = {"attempt": 1, "children": [
        {"id": "Q1", "marks": 6, "co_id": "CO1"},
        {"id": "Q2", "marks": 6, "co_id": "CO2"},
    ]}
    assert lowest(tree, "CO1") == (0, ["Q2"])
    assert lowest(tree, "CO2") == (0, ["Q1"])

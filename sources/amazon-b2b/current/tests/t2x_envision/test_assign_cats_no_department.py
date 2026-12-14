"""assign_cats.py never files a product under a department (B3, 2 Dec 2026): 'Consumer & Other' (29850) is not a leaf, so the
page gate fails the page (D03) and it is hidden after publish. 30 pages of waves b65-b73 went that way."""
import importlib.util
import json
from pathlib import Path

DIR = Path(__file__).resolve().parents[2] / "scripts/t2x_envision/m360_t0t2"
DEPARTMENTS = {29850}


def load():
    spec = importlib.util.spec_from_file_location("assign_cats", DIR / "assign_cats.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_no_learned_or_rule_target_is_a_department():
    learned = json.loads((DIR / "category_learned.json").read_text(encoding="utf-8"))
    assert not DEPARTMENTS & set(learned.values())
    ac = load()
    targets = {c for rules in (ac.CAT_RULES, ac.TITLE_RULES) for _, c in rules}
    assert not DEPARTMENTS & targets


def test_place_holds_instead_of_returning_a_department():
    ac = load()
    ac.DEPARTMENTS = {29850}
    ac._place = lambda d, learned: (29850, "learned:x")
    assert ac.place({"title": "t", "category": "x"}, {}) == (None, "learned:x -> department 29850, not a leaf")
    ac._place = lambda d, learned: (32635, "ok")
    assert ac.place({"title": "t", "category": "x"}, {}) == (32635, "ok")


def test_toys_are_held_not_filed_under_the_department():
    ac = load()
    cid, _ = ac.place({"title": "Building set 100 pieces", "category": "building sets", "brand": "Acme"}, {})
    assert cid is None

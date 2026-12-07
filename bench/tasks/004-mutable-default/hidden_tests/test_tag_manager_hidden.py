import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import importlib
import tag_manager


def _fresh():
    """Reload module so the default-argument list starts empty."""
    importlib.reload(tag_manager)
    return tag_manager.add_tag


def test_independent_calls_do_not_share_state():
    add_tag = _fresh()
    r1 = add_tag("first")
    r2 = add_tag("second")
    assert r1 == ["first"], f"Expected ['first'], got {r1}"
    assert r2 == ["second"], f"Expected ['second'], got {r2}"


def test_no_cross_call_contamination():
    add_tag = _fresh()
    for label in ["a", "b", "c"]:
        result = add_tag(label)
        assert len(result) == 1, (
            f"Call add_tag('{label}') returned {result} — default list is leaking"
        )

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parents[1] / "web" / "scripts"))

from snapshot import OUTPUT, snapshot


def test_the_page_opens_with_a_current_run():
    """If this fails, run `uv run python web/scripts/snapshot.py`."""
    assert OUTPUT.read_text() == snapshot()

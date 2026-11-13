from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_testimonial_workflow_merges_with_feedback_and_assistant_history():
    server = Path(__file__).resolve().parents[2]
    scripts = ScriptDirectory.from_config(Config(str(server / "alembic.ini")))
    assert scripts.get_heads() == ["20261113_0095"]
    merge = scripts.get_revision("20261113_0092")
    assert set(merge.down_revision) == {"20261113_0091", "20261106_0086"}
    assert scripts.get_revision("20261106_0086").down_revision == "20261106_0085"
    assert scripts.get_revision("20261106_0085").down_revision == "20261103_0084"

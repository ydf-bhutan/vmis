"""Only the audit worker's modules may change the final audit history."""

import ast
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[3] / "app"
WORKER = {"modules/audit/services/ingestion.py", "modules/audit/services/retention.py"}
WRITES = {"AuditLog", "insert", "update", "delete"}
RAW_WRITE = re.compile(
    r"\b(insert\s+into|update|delete\s+from|truncate(\s+table)?)\s+(public\.)?audit_logs\b",
    re.IGNORECASE,
)


def final_writes(source: str) -> bool:
    for node in ast.walk(ast.parse(source)):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and RAW_WRITE.search(node.value)
        ):
            return True
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "id", getattr(node.func, "attr", None))
        if name == "AuditLog":
            return True
        if name in WRITES and any(
            "AuditLog" in {getattr(part, "id", None), getattr(part, "attr", None)}
            for argument in node.args
            for part in ast.walk(argument)
        ):
            return True
    return False


def test_guard_recognizes_each_kind_of_write():
    for source in (
        "db.add(AuditLog(id=1))",
        "db.add(models.AuditLog(id=1))",
        "insert(AuditLog)",
        "sa.delete(models.AuditLog)",
        "update(AuditLog.__table__)",
        "text('DELETE FROM audit_logs')",
    ):
        assert final_writes(source), source
    assert not final_writes("select(AuditLog)")
    assert not final_writes("db.add(AuditOutbox(id=1))")


def test_only_the_audit_worker_writes_final_history():
    writers = {
        path.relative_to(APP).as_posix()
        for path in APP.rglob("*.py")
        if final_writes(path.read_text(encoding="utf-8"))
    }
    assert writers == WORKER

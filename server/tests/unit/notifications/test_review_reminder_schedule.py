from datetime import UTC, datetime, timedelta

from app.modules.notifications.services.review_reminders import _cutoff


def test_items_become_due_together_once_a_day():
    morning = datetime(2026, 12, 30, 3, 0, tzinfo=UTC)  # 9 AM in Bhutan
    assert _cutoff(morning) == morning - timedelta(days=3)
    assert _cutoff(morning + timedelta(hours=23)) == _cutoff(morning)
    assert _cutoff(morning - timedelta(minutes=1)) == morning - timedelta(days=4)

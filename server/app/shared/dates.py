from datetime import date, datetime
from zoneinfo import ZoneInfo


def business_today() -> date:
    return datetime.now(ZoneInfo("Asia/Thimphu")).date()

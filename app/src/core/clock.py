from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.core.config import settings

_TZ = ZoneInfo(settings.timezone)


def now() -> datetime:
    return datetime.now(_TZ)


def today() -> date:
    return now().date()


def to_local_date(value: datetime) -> date:
    if value.tzinfo is None:
        return value.date()
    return value.astimezone(_TZ).date()

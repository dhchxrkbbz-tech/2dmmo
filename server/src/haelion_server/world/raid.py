from datetime import datetime, timedelta, timezone

RESET_WEEKDAY = 2  # Wednesday


def next_reset(now: float) -> int:
    """Unix time of the next weekly raid reset: the first Wednesday 00:00 UTC strictly after `now`."""
    t = datetime.fromtimestamp(now, timezone.utc)
    reset = (t + timedelta(days=(RESET_WEEKDAY - t.weekday()) % 7)).replace(hour=0, minute=0, second=0, microsecond=0)
    if reset <= t:
        reset += timedelta(days=7)
    return int(reset.timestamp())

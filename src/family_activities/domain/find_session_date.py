from datetime import date, timedelta

from .models import CulturalActivity


def find_session_date(
    activity: CulturalActivity, first_day: date, last_day: date
) -> date | None:
    """Primer día entre `first_day` y `last_day` en que se celebra la actividad.

    Sin días de la semana publicados solo consta el día de inicio, así que no se
    supone que una actividad de varios días abra todos ellos.
    """
    start, end = activity.start_date, activity.end_date
    if not activity.weekdays or end is None or end == start:
        return start if first_day <= start <= last_day else None
    day = max(first_day, start)
    while day <= min(last_day, end):
        if day.weekday() in activity.weekdays and day not in activity.excluded_dates:
            return day
        day += timedelta(days=1)
    return None

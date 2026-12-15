from family_culture_bot.application.format_activity_cards import format_activity_date
from family_culture_bot.application.plan_buttons import (
    CLEAR_PLAN_KEY,
    PLAN_BUTTONS_PER_ROW,
    REMOVE_FROM_PLAN_PREFIX,
)
from family_culture_bot.application.planned_activities import PlannedActivity
from family_culture_bot.application.rich_message import (
    MessageButton,
    RichMessage,
    TextSpan,
)


def compose_plan(
    activities: tuple[PlannedActivity, ...],
    *,
    confirmation: str | None = None,
    highlight: str | None = None,
) -> RichMessage:
    if not activities:
        text = "🗓 Tu agenda está vacía. ¡Añade alguna actividad desde los resultados!"
        if confirmation is not None:
            text = f"{confirmation}\n\n{text}"
        return RichMessage((TextSpan(text),))

    spans: tuple[TextSpan, ...] = (TextSpan("🗓 Tu agenda", bold=True),)
    if confirmation is not None:
        spans = (TextSpan(confirmation + "\n\n"),) + spans
    buttons: list[MessageButton] = []
    for position, activity in enumerate(activities, 1):
        when = format_activity_date(activity.start_date)
        if activity.start_time is not None:
            when += f" a las {activity.start_time:%H:%M}"
        badge = "🆕 " if activity.fingerprint == highlight else ""
        spans += (
            TextSpan(f"\n\n{badge}{position}. {activity.title}", bold=True),
            TextSpan(f"\n📅 {when}\n📍 {activity.venue}\n🔗 "),
            TextSpan("Más información", url=activity.source_url),
        )
        buttons.append(
            MessageButton(
                f"🗑 Quitar {position}",
                REMOVE_FROM_PLAN_PREFIX + activity.fingerprint[:24],
            )
        )
    buttons.append(MessageButton("🗑 Vaciar agenda", CLEAR_PLAN_KEY))
    return RichMessage(spans, tuple(buttons), PLAN_BUTTONS_PER_ROW)

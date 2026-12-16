from family_activities.application.compose_plan import compose_plan
from family_activities.application.find_cultural_activities import (
    ActivitySource,
    ActivitySourceError,
)
from family_activities.application.plan_buttons import split_plan_reference
from family_activities.application.planned_activities import (
    PlannedActivities,
    PlannedActivity,
)
from family_activities.application.rich_message import RichMessage, TextSpan
from family_activities.application.send_weekly_recommendations import MessageSender
from family_activities.domain.weekly_delivery import (
    find_activity_fingerprint,
    find_activity_reference,
)


def add_activity_to_plan(
    chat_id: int,
    reference: str,
    *,
    source: ActivitySource,
    plans: PlannedActivities,
    sender: MessageSender,
) -> None:
    try:
        agenda = source.find_cultural_activities()
    except ActivitySourceError:
        sender.send_message(
            chat_id,
            RichMessage(
                (
                    TextSpan(
                        "😕 Ahora no puedo añadirla. Inténtalo de nuevo en un momento."
                    ),
                )
            ),
        )
        return
    try:
        activity_reference, day = split_plan_reference(reference)
    except ValueError:
        # Un botón alterado se trata como una actividad que no existe.
        activity_reference, day = "", None
    found = next(
        (
            activity
            for activity in agenda.activities
            if find_activity_reference(activity.source_url, activity.start_date)
            == activity_reference
        ),
        None,
    )
    if found is None:
        sender.send_message(
            chat_id,
            RichMessage((TextSpan("🤷 Esa actividad ya no está disponible."),)),
        )
        return
    # Una actividad en curso se guarda con el día elegido, no con el de estreno.
    planned_day = day or found.start_date
    planned = PlannedActivity(
        fingerprint=find_activity_fingerprint(found.source_url, planned_day),
        title=found.title,
        start_date=planned_day,
        end_date=found.end_date,
        start_time=found.start_time,
        venue=found.venue,
        source_url=found.source_url,
    )
    added = plans.save_planned_activity(chat_id, planned)
    if not added:
        sender.send_message(
            chat_id,
            RichMessage((TextSpan("👌 Esa actividad ya estaba en tu agenda."),)),
        )
        return
    sender.send_message(
        chat_id,
        compose_plan(
            plans.find_planned_activities(chat_id),
            confirmation="✅ ¡Añadida a tu agenda!",
            highlight=planned.fingerprint,
        ),
    )


def remove_activity_from_plan(
    chat_id: int,
    reference: str,
    *,
    plans: PlannedActivities,
    sender: MessageSender,
) -> None:
    removed = plans.remove_planned_activity(chat_id, reference)
    confirmation = (
        "✅ Actividad eliminada." if removed else "👌 La actividad ya no estaba."
    )
    sender.send_message(
        chat_id,
        compose_plan(plans.find_planned_activities(chat_id), confirmation=confirmation),
    )


def clear_plan(
    chat_id: int, *, plans: PlannedActivities, sender: MessageSender
) -> None:
    plans.clear_planned_activities(chat_id)
    sender.send_message(chat_id, compose_plan((), confirmation="✅ ¡Agenda vaciada!"))

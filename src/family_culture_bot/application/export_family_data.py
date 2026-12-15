import json

from family_culture_bot.application.compose_registration_messages import (
    compose_data_export,
    compose_no_data,
)
from family_culture_bot.application.family_accounts import FamilyAccounts
from family_culture_bot.application.planned_activities import PlannedActivities
from family_culture_bot.application.send_weekly_recommendations import (
    DeliveryLog,
    MessageSender,
)

_CHUNK_CHARS = 3500


def export_family_data(
    chat_id: int,
    *,
    accounts: FamilyAccounts,
    plans: PlannedActivities,
    log: DeliveryLog,
    sender: MessageSender,
) -> None:
    """`/exportar`: entrega los datos del chat en JSON, sin la clave cifrada."""
    account = accounts.find_family_account(chat_id)
    if account is None:
        sender.send_message(chat_id, compose_no_data())
        return
    consents = accounts.find_family_consents(chat_id)
    data = {
        "registered_on": account.registered_on.isoformat(),
        "state": account.state.value,
        "home_area": account.home_area,
        "child_ages": [str(age) for age in account.child_ages],
        "llm_provider": None
        if account.llm_provider is None
        else account.llm_provider.value,
        "has_llm_key": account.has_llm_key,
        "processing_restricted": accounts.find_processing_restricted(chat_id),
        "consents": {
            "data": _consent(consents.data_version, consents.data_given_at),
            "llm": _consent(consents.llm_version, consents.llm_given_at),
        },
        "weekly_deliveries": log.find_confirmed_delivery_count(chat_id),
        "planned_activities": [
            {
                "title": plan.title,
                "start_date": plan.start_date.isoformat(),
                "end_date": None
                if plan.end_date is None
                else plan.end_date.isoformat(),
                "start_time": None
                if plan.start_time is None
                else plan.start_time.isoformat(),
                "venue": plan.venue,
                "source_url": plan.source_url,
            }
            for plan in plans.find_planned_activities(chat_id)
        ],
    }
    text = json.dumps(data, ensure_ascii=False, indent=2)
    for start in range(0, len(text), _CHUNK_CHARS):
        sender.send_message(
            chat_id, compose_data_export(text[start : start + _CHUNK_CHARS])
        )


def _consent(version: str | None, given_at: object) -> dict[str, str | None]:
    return {
        "version": version,
        "given_at": None if given_at is None else given_at.isoformat(),  # type: ignore[attr-defined]
    }

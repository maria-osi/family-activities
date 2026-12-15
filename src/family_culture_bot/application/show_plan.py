from family_culture_bot.application.compose_plan import compose_plan
from family_culture_bot.application.planned_activities import PlannedActivities
from family_culture_bot.application.send_weekly_recommendations import MessageSender


def show_plan(chat_id: int, *, plans: PlannedActivities, sender: MessageSender) -> None:
    sender.send_message(chat_id, compose_plan(plans.find_planned_activities(chat_id)))

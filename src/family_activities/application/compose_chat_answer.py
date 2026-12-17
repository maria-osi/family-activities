from datetime import date
from enum import Enum

from family_activities.application.chat_examples import CHAT_EXAMPLES
from family_activities.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_activities.application.format_activity_cards import (
    PARTIAL_FAILURE_NOTICE,
    format_activity_cards,
    format_activity_date,
)
from family_activities.application.plan_buttons import (
    PLAN_BUTTONS_PER_ROW,
    compose_add_to_plan_buttons,
)
from family_activities.application.rich_message import (
    MessageButton,
    RichMessage,
    TextSpan,
)

AI_UNAVAILABLE_NOTICE = "🤖 La IA no ha respondido esta vez."
AI_INTERPRETATION_NOTICE = (
    "🤖 Esta pregunta la he interpretado con un modelo de IA. "
    "Las actividades salen de las agendas municipales."
)


AI_FREE_ANSWER_NOTICE = (
    "🤖 Respuesta de un modelo de IA con actividades de las agendas municipales. "
    "Comprueba los detalles en el enlace."
)


class ChatAnswerKind(Enum):
    ACTIVITIES = "ACTIVITIES"
    NO_MATCHES = "NO_MATCHES"
    EMPTY_AGENDA = "EMPTY_AGENDA"
    SOURCE_FAILURE = "SOURCE_FAILURE"
    AREA_CLARIFICATION = "AREA_CLARIFICATION"
    DATE_CLARIFICATION = "DATE_CLARIFICATION"
    HOME_AREA_CLARIFICATION = "HOME_AREA_CLARIFICATION"
    FREE_ANSWER = "FREE_ANSWER"


class ChatGuide(Enum):
    HELP = "HELP"
    TEXT_ONLY = "TEXT_ONLY"
    TOO_LONG = "TOO_LONG"
    RATE_LIMITED = "RATE_LIMITED"


_ANSWER_TEXTS = {
    ChatAnswerKind.NO_MATCHES: (
        "🤷 No he encontrado actividades que encajen con tu búsqueda en esas fechas. ¡Prueba con otro día!"
    ),
    ChatAnswerKind.EMPTY_AGENDA: (
        "📭 La agenda cultural no tiene actividades publicadas por ahora. ¡Vuelve a mirar pronto!"
    ),
    ChatAnswerKind.SOURCE_FAILURE: (
        "😕 No he podido consultar la agenda cultural. Inténtalo de nuevo en un rato."
    ),
    ChatAnswerKind.AREA_CLARIFICATION: (
        "🤔 No he entendido la zona o hay más de una posible. "
        "Dime un solo distrito o barrio, por ejemplo «en [zona]», "
        "o quita la zona y busco en todas 🗺️"
    ),
    ChatAnswerKind.DATE_CLARIFICATION: (
        "📅 Necesito una fecha concreta y que no haya pasado. "
        "Prueba con «hoy», «mañana», «este sábado», «próximo domingo», "
        "«este finde», «esta semana», «la semana que viene», "
        "«pasado mañana», «en dos días», «el 15 de diciembre» "
        "o una fecha como 15/12."
    ),
    ChatAnswerKind.HOME_AREA_CLARIFICATION: (
        "🏠 Tu perfil no tiene zona de residencia, así que no sé cuál es la tuya. "
        "Nómbrame un distrito o barrio, por ejemplo «en [zona]»."
    ),
}

_GUIDE_TEXTS = {
    ChatGuide.TEXT_ONLY: "✏️ Por ahora solo entiendo mensajes de texto.",
    ChatGuide.TOO_LONG: "✂️ Tu pregunta es demasiado larga. ¿Me la cuentas más cortita?",
    ChatGuide.RATE_LIMITED: (
        "⏳ ¡Vas muy rápido! Espera un minuto antes de volver a preguntar."
    ),
}

_HELP_SPANS = (
    TextSpan("💡 Cómo preguntar", bold=True),
    TextSpan(
        "\nPregúntame por planes culturales para peques con una fecha y, si "
        "quieres, una zona: distrito, barrio o un sitio como «Gran Vía». Sin "
        "zona busco en todas; «mi zona» o «mi barrio» usan la de tu perfil 🏠"
        "\n\n📅 Fechas: hoy, mañana, este sábado, próximo domingo, este finde, "
        "esta semana, la semana que viene, el 15 de diciembre, 15/12, "
        "del 20 al 22 de diciembre, este mes, en enero"
        "\n\n⌨️ Comandos:"
        "\n• /agenda: tus actividades guardadas"
        "\n• /configuracion: zona, edades, proveedor de IA y clave"
        "\n• /perfil: cambiar zona y edades"
        "\n• /clave: cambiar o quitar la clave de IA"
        "\n• /exportar: descargar tus datos"
        "\n• /limitar y /reanudar: pausar o retomar envíos e IA"
        "\n• /borrar: eliminar tu cuenta y tus datos"
        "\n• /help (o /ayuda, /start): esta ayuda"
        "\n\n✨ Ejemplos:"
        + "".join(f"\n• {example.question}" for example in CHAT_EXAMPLES)
        + "\n\n🔒 Solo respondo en este chat y no guardo tus preguntas."
    ),
)
_HELP_BUTTONS = tuple(
    MessageButton(text=example.question, key=example.key) for example in CHAT_EXAMPLES
)


def _format_title(start_date: date, end_date: date, walking: bool) -> TextSpan:
    title = f"Actividades del {format_activity_date(start_date)}"
    if start_date != end_date:
        title += f" al {format_activity_date(end_date)}"
    if walking:
        title += ", a unos 30 minutos andando"
    return TextSpan(title + ":", bold=True)


def _format_years(age: int) -> str:
    return f"{age} {'año' if age == 1 else 'años'}"


def _no_matches_text(area: str | None, requested_age: int | None, walking: bool) -> str:
    """Dice qué zona y edad se han buscado, para saber qué cambiar."""
    if requested_age is None and area is None and not walking:
        return _ANSWER_TEXTS[ChatAnswerKind.NO_MATCHES]
    searched = ""
    if walking:
        searched += " a unos 30 minutos andando"
    elif area is not None:
        searched += f" en {area}"
    if requested_age is not None:
        searched += f" para {_format_years(requested_age)}"
    hint = "otro día" if area is None or walking else "otro día o sin la zona"
    return (
        f"🤷 No he encontrado actividades{searched} en esas fechas. ¡Prueba con {hint}!"
    )


def _missing_age_spans(
    activities: tuple[CulturalActivitySummary, ...], requested_age: int | None
) -> tuple[TextSpan, ...]:
    """Primera línea cuando ninguna ficha confirma la edad pedida."""
    if requested_age is None or not all(item.age_unconfirmed for item in activities):
        return ()
    return (
        TextSpan(
            f"👶 No he detectado actividades para {_format_years(requested_age)}. "
            "Te propongo estas, con la edad sin confirmar.\n\n"
        ),
    )


def compose_activity_answer(
    kind: ChatAnswerKind,
    activities: tuple[CulturalActivitySummary, ...],
    start_date: date,
    end_date: date,
    *,
    partial_failure: bool = False,
    ai_interpreted: bool = False,
    ai_unavailable: bool = False,
    walking: bool = False,
    requested_age: int | None = None,
    area: str | None = None,
) -> RichMessage:
    notice = (
        (TextSpan("\n\n" + PARTIAL_FAILURE_NOTICE),)
        if partial_failure and kind is not ChatAnswerKind.SOURCE_FAILURE
        else ()
    )
    if ai_unavailable:
        notice += (TextSpan("\n\n" + AI_UNAVAILABLE_NOTICE),)
    if ai_interpreted:
        notice += (TextSpan("\n\n" + AI_INTERPRETATION_NOTICE),)
    if kind is not ChatAnswerKind.ACTIVITIES:
        text = (
            _no_matches_text(area, requested_age, walking)
            if kind is ChatAnswerKind.NO_MATCHES
            else _ANSWER_TEXTS[kind]
        )
        return RichMessage((TextSpan(text),) + notice)
    if not activities:
        raise ValueError("Una respuesta con fichas necesita al menos una ficha.")
    message, included = format_activity_cards(
        _missing_age_spans(activities, requested_age)
        + (_format_title(start_date, end_date, walking),),
        activities,
        notice=notice,
        numbered=True,
    )
    return RichMessage(
        message.spans, compose_add_to_plan_buttons(included), PLAN_BUTTONS_PER_ROW
    )


def compose_free_answer(
    text: str,
    activities: tuple[CulturalActivitySummary, ...],
    *,
    requested_age: int | None = None,
) -> RichMessage:
    """Texto libre de la IA y, debajo, las fichas reales que recomienda."""
    notice = (TextSpan("\n\n" + AI_FREE_ANSWER_NOTICE),)
    if not activities:
        return RichMessage((TextSpan(text),) + notice)
    message, included = format_activity_cards(
        _missing_age_spans(activities, requested_age) + (TextSpan(text),),
        activities,
        notice=notice,
        numbered=True,
    )
    return RichMessage(
        message.spans, compose_add_to_plan_buttons(included), PLAN_BUTTONS_PER_ROW
    )


def compose_chat_guide(guide: ChatGuide) -> RichMessage:
    if guide is ChatGuide.HELP:
        return RichMessage(_HELP_SPANS, _HELP_BUTTONS)
    return RichMessage((TextSpan(_GUIDE_TEXTS[guide]),))

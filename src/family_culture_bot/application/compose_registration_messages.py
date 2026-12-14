from datetime import datetime

from family_culture_bot.application.family_accounts import FamilyConsents
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.registration_buttons import (
    AREA_KEY_PREFIX,
    CONSENT_DATA_KEY,
    CONSENT_GROQ_KEY,
    REMOVE_KEY_KEY,
    SKIP_KEY_KEY,
)
from family_culture_bot.application.rich_message import (
    MessageButton,
    RichMessage,
    TextSpan,
)


def _text(text: str) -> RichMessage:
    return RichMessage((TextSpan(text),))


def compose_data_consent_request(notice: PrivacyNotice) -> RichMessage:
    return RichMessage(
        (TextSpan(notice.basic),),
        (MessageButton("Acepto y continúo", CONSENT_DATA_KEY),),
    )


def compose_area_request(districts: tuple[str, ...]) -> RichMessage:
    return RichMessage(
        (TextSpan("¿En qué distrito vivís? Elige uno de la lista."),),
        tuple(MessageButton(name, f"{AREA_KEY_PREFIX}{name}") for name in districts),
    )


def compose_ages_request() -> RichMessage:
    return _text(
        "Escribe la franja de edad del menor: una edad (4) o un rango (3-5). "
        "Si hay varios, sepáralos con comas (3-5, 8). "
        "No escribas nombres ni fechas de nacimiento."
    )


def compose_ages_invalid() -> RichMessage:
    return _text(
        "No he entendido la franja de edad. Escribe una edad (4) o un rango "
        "(3-5), y si hay varios, sepáralos con comas (3-5, 8)."
    )


def compose_groq_consent_request(
    notice: PrivacyNotice, *, can_cancel: bool
) -> RichMessage:
    skip = "Cancelar" if can_cancel else "Omitir"
    return RichMessage(
        (TextSpan(notice.groq),),
        (
            MessageButton("Acepto el envío a Groq", CONSENT_GROQ_KEY),
            MessageButton(skip, SKIP_KEY_KEY),
        ),
    )


def compose_key_request(*, replacing: bool, has_key: bool) -> RichMessage:
    text = (
        "Envía tu clave de Groq en un solo mensaje, sin espacios. "
        "Borraré el mensaje en cuanto la guarde."
    )
    if not replacing:
        return RichMessage((TextSpan(text),), (MessageButton("Omitir", SKIP_KEY_KEY),))
    buttons = (MessageButton("Cancelar", SKIP_KEY_KEY),)
    if has_key:
        buttons = (MessageButton("Quitar la clave", REMOVE_KEY_KEY),) + buttons
    return RichMessage((TextSpan(text),), buttons)


def compose_key_invalid() -> RichMessage:
    return _text(
        "Esa clave no es válida: no puede estar vacía, pasar de 200 caracteres "
        "ni llevar espacios. Envíala de nuevo."
    )


def compose_key_saved(*, message_deleted: bool) -> RichMessage:
    text = "He guardado tu clave cifrada."
    if not message_deleted:
        text += (
            " No he podido borrar tu mensaje: bórralo tú a mano para que la clave "
            "no quede en el chat."
        )
    return _text(text)


def compose_key_removed() -> RichMessage:
    return _text(
        "He quitado tu clave y el consentimiento de Groq. Las preguntas se "
        "interpretan solo en local. Te recomiendo revocar la clave en Groq."
    )


def compose_key_unchanged() -> RichMessage:
    return _text("No he cambiado tu clave.")


def compose_registration_finished() -> RichMessage:
    return _text(
        "Alta completada. Cada viernes te enviaré un resumen y puedes preguntarme "
        "por actividades. Escribe /privacidad para ver tus datos."
    )


def compose_profile_updated() -> RichMessage:
    return _text("He guardado tu zona y tu franja de edad.")


def compose_family_cap_reached() -> RichMessage:
    return _text("El bot está completo ahora mismo y no admite más familias.")


def compose_data_erased() -> RichMessage:
    return _text(
        "He retirado tu consentimiento y suprimido tus datos. Si usaste una clave "
        "de Groq, te recomiendo revocarla en Groq. Si me escribes de nuevo, "
        "empezará un alta nueva."
    )


def compose_no_data() -> RichMessage:
    return _text("No guardo datos de este chat.")


def compose_key_problem_notice() -> RichMessage:
    return _text(
        "No he podido usar tu clave de Groq y he respondido en local. "
        "Envíala de nuevo con /clave."
    )


def _format_consent(version: str | None, given_at: datetime | None) -> str:
    if version is None or given_at is None:
        return "no dado"
    return f"{given_at.date().isoformat()}, versión {version}"


def compose_family_data(
    notice: PrivacyNotice,
    *,
    state: str,
    home_area: str | None,
    child_ages: tuple[tuple[int, int], ...],
    has_llm_key: bool,
    registered_on: str,
    consents: FamilyConsents,
    delivery_count: int,
) -> RichMessage:
    ages = ", ".join(
        str(low) if low == high else f"{low}-{high}" for low, high in child_ages
    )
    lines = (
        "Datos que guardo de este chat:",
        f"• Zona: {home_area or 'sin indicar'}",
        f"• Franja de edad: {ages or 'sin indicar'}",
        f"• Clave de Groq: {'hay clave' if has_llm_key else 'no hay clave'}",
        f"• Estado: {state}",
        f"• Fecha de alta: {registered_on}",
        "• Consentimiento de datos: "
        + _format_consent(consents.data_version, consents.data_given_at),
        "• Consentimiento de Groq: "
        + _format_consent(consents.groq_version, consents.groq_given_at),
        f"• Viernes con envío registrado: {delivery_count}",
    )
    return RichMessage(
        (
            TextSpan(notice.full),
            TextSpan("\n\n"),
            TextSpan("\n".join(lines)),
        )
    )


def compose_full_privacy_notice(notice: PrivacyNotice) -> RichMessage:
    return _text(notice.full)

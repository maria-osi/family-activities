from datetime import datetime

from family_culture_bot.application.family_accounts import FamilyConsents
from family_culture_bot.application.privacy_notice import PrivacyNotice
from family_culture_bot.application.registration_buttons import (
    AREA_KEY_PREFIX,
    CHANGE_PROFILE_KEY,
    CHANGE_PROVIDER_KEY,
    CONSENT_DATA_KEY,
    CONSENT_GROQ_KEY,
    CONSENT_LLM_KEY,
    PROVIDER_KEY_PREFIX,
    REMOVE_KEY_KEY,
    SKIP_KEY_KEY,
)
from family_culture_bot.application.rich_message import (
    MessageButton,
    RichMessage,
    TextSpan,
)
from family_culture_bot.domain.age_band import AgeBand
from family_culture_bot.domain.llm_provider import LlmProvider


def _text(text: str) -> RichMessage:
    return RichMessage((TextSpan(text),))


def compose_data_consent_request(notice: PrivacyNotice) -> RichMessage:
    return RichMessage(
        (TextSpan(notice.basic),),
        (MessageButton("Acepto y continúo", CONSENT_DATA_KEY),),
    )


def compose_area_request(districts: tuple[str, ...]) -> RichMessage:
    return RichMessage(
        (
            TextSpan(
                "🏠 ¿En qué distrito vivís? Elige uno de la lista y te cuento lo que pasa cerca de casa."
            ),
        ),
        tuple(MessageButton(name, f"{AREA_KEY_PREFIX}{name}") for name in districts),
    )


def compose_ages_request() -> RichMessage:
    return _text(
        "👶 ¡Genial! Cuéntame la edad de tu peque: una edad (4) o un rango (3-5). "
        "Si hay varios, sepáralos con comas (3-5, 8). "
        "Por favor, sin nombres ni fechas de nacimiento 🙏"
    )


def compose_ages_invalid() -> RichMessage:
    return _text(
        "🤔 Uy, no he entendido la edad. Escribe una edad (4) o un rango "
        "(3-5); si hay varios, sepáralos con comas (3-5, 8)."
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


def compose_provider_request(*, replacing: bool, has_key: bool) -> RichMessage:
    skip = "Cancelar" if replacing else "Omitir"
    provider_order = (
        LlmProvider.OPENAI,
        LlmProvider.GEMINI,
        LlmProvider.CLAUDE,
        LlmProvider.GROQ,
    )
    buttons = tuple(
        MessageButton(provider.public_name, f"{PROVIDER_KEY_PREFIX}{provider.value}")
        for provider in provider_order
    )
    if replacing and has_key:
        buttons += (MessageButton("Quitar la clave", REMOVE_KEY_KEY),)
    buttons += (MessageButton(skip, SKIP_KEY_KEY),)
    return RichMessage(
        (
            TextSpan(
                "🤖 Elige el proveedor de IA para las preguntas que no pueda entender yo solito en local."
            ),
        ),
        buttons,
    )


def compose_llm_consent_request(
    notice: PrivacyNotice, provider: LlmProvider, *, can_cancel: bool
) -> RichMessage:
    buttons = (
        MessageButton(
            f"Añadir token de {provider.public_name}",
            CONSENT_LLM_KEY,
        ),
        MessageButton("Cancelar" if can_cancel else "Volver", SKIP_KEY_KEY),
    )
    return RichMessage((TextSpan(notice.for_provider(provider)),), buttons)


def compose_key_request(
    *,
    replacing: bool,
    has_key: bool,
    provider: LlmProvider = LlmProvider.GROQ,
    current_provider: LlmProvider | None = None,
) -> RichMessage:
    if has_key:
        current_name = (current_provider or provider).public_name
        text = (
            f"✍️ Escribe aquí, en un mensaje, tu clave de {provider.public_name} "
            "(sin espacios). Borraré el mensaje al guardarla.\n"
            f"🔐 Ya tienes una clave de {current_name} guardada y cifrada: "
            "la nueva la sustituirá."
        )
    else:
        text = (
            f"🔑 Envíame tu clave de {provider.public_name} en un solo mensaje, "
            "sin espacios. Borraré el mensaje en cuanto la guarde 🔐"
        )
    if not replacing:
        return RichMessage((TextSpan(text),), (MessageButton("Omitir", SKIP_KEY_KEY),))
    buttons = (MessageButton("Cancelar", SKIP_KEY_KEY),)
    if has_key:
        buttons = (
            MessageButton("Quitar la clave", REMOVE_KEY_KEY),
            MessageButton("Elegir otro proveedor", CHANGE_PROVIDER_KEY),
        ) + buttons
    return RichMessage((TextSpan(text),), buttons)


def compose_key_invalid() -> RichMessage:
    return _text(
        "😅 Esa clave no me vale: no puede estar vacía, pasar de 200 caracteres "
        "ni llevar espacios. Envíamela de nuevo."
    )


def compose_key_removed(provider: LlmProvider | None = None) -> RichMessage:
    name = "el proveedor" if provider is None else provider.public_name
    return _text(
        "✅ Listo, he quitado tu clave, el proveedor y su consentimiento. Las "
        f"preguntas se interpretan solo en local 🏠 Te recomiendo revocar la clave en {name}."
    )


def compose_key_unchanged() -> RichMessage:
    return _text("👌 Todo igual: no he cambiado tu clave.")


def compose_registration_finished(
    *,
    home_area: str | None,
    child_ages: tuple[AgeBand, ...],
    provider: LlmProvider | None,
    has_llm_key: bool,
    message_deleted: bool | None = None,
) -> RichMessage:
    provider_name = provider.public_name if provider is not None else "modo local"
    key_state = "guardada y cifrada" if has_llm_key else "no configurada"
    text = (
        "🎉 ¡Todo listo!\n"
        f"• Zona: {home_area or 'sin indicar'}\n"
        f"• Edad: {_format_age_bands(child_ages) or 'sin indicar'}\n"
        f"• IA: {provider_name}\n"
        f"• Clave: {key_state}\n\n"
        "📬 Te mandaré un resumen cada viernes, a la hora configurada. "
        "También puedes preguntarme, por ejemplo: «¿Qué hay este fin de "
        "semana?», «¿Hay algo gratis mañana en Retiro?» o «¿Qué hay para 4 "
        "años en mi zona?» 🔎 Con /configuracion puedes ver o cambiar estos "
        "ajustes."
    )
    if message_deleted is False:
        text += (
            " ⚠️ No he podido borrar el mensaje con la clave: bórralo tú a mano "
            "para que no quede en el chat."
        )
    return _text(text)


def compose_profile_updated() -> RichMessage:
    return _text("✅ ¡Hecho! He guardado tu zona y la edad de tu peque.")


def compose_family_configuration(
    *,
    home_area: str | None,
    child_ages: tuple[AgeBand, ...],
    provider: LlmProvider | None,
    has_llm_key: bool,
) -> RichMessage:
    provider_name = provider.public_name if provider is not None else "modo local"
    return RichMessage(
        (
            TextSpan(
                "⚙️ Tu configuración actual:\n"
                f"• Distrito: {home_area or 'sin indicar'}\n"
                f"• Edad: {_format_age_bands(child_ages) or 'sin indicar'}\n"
                f"• Interpretación: {provider_name}\n"
                f"• Clave: {'guardada y cifrada' if has_llm_key else 'no configurada'}"
            ),
        ),
        (
            MessageButton("Cambiar distrito o edades", CHANGE_PROFILE_KEY),
            MessageButton("Cambiar proveedor de IA", CHANGE_PROVIDER_KEY),
        ),
    )


def compose_family_cap_reached() -> RichMessage:
    return _text(
        "😔 Ahora mismo el bot está completo y no admite más familias. ¡Lo siento!"
    )


def compose_data_erased(provider: LlmProvider | None) -> RichMessage:
    revocation = (
        "Si usaste una clave de un proveedor de IA, revócala también allí."
        if provider is None
        else f"Te recomiendo revocar también la clave en {provider.public_name}."
    )
    return _text(
        "🗑️ Hecho: he retirado tu consentimiento y suprimido tus datos. "
        f"{revocation} Si me escribes de nuevo, empezamos un alta nueva 👋"
    )


def compose_no_data() -> RichMessage:
    return _text("🤷 No guardo ningún dato de este chat.")


def compose_key_problem_notice(provider: LlmProvider | None = None) -> RichMessage:
    name = "tu proveedor de IA" if provider is None else provider.public_name
    return _text(
        f"⚠️ No he podido usar la clave de {name} y he respondido en local. "
        "Envíamela de nuevo con /clave."
    )


def _format_consent(version: str | None, given_at: datetime | None) -> str:
    if version is None or given_at is None:
        return "no dado"
    return f"{given_at.date().isoformat()}, versión {version}"


def _format_age_bands(child_ages: tuple[AgeBand, ...]) -> str:
    return ", ".join(
        str(low) if low == high else f"{low}-{high}" for low, high in child_ages
    )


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
    llm_provider: LlmProvider | None = None,
) -> RichMessage:
    ages = _format_age_bands(child_ages)
    lines = (
        "🗂️ Datos que guardo de este chat:",
        f"• Zona: {home_area or 'sin indicar'}",
        f"• Franja de edad: {ages or 'sin indicar'}",
        f"• Proveedor de IA: {llm_provider.public_name if llm_provider else 'ninguno'}",
        f"• Clave del proveedor: {'hay clave' if has_llm_key else 'no hay clave'}",
        f"• Estado: {state}",
        f"• Fecha de alta: {registered_on}",
        "• Consentimiento de datos: "
        + _format_consent(consents.data_version, consents.data_given_at),
        "• Consentimiento del proveedor: "
        + _format_consent(consents.llm_version, consents.llm_given_at),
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


def compose_processing_restricted() -> RichMessage:
    return _text(
        "⏸️ He limitado el tratamiento de tus datos: no te enviaré el resumen "
        "semanal, no responderé preguntas ni cambiaré tu agenda. Conservo tus "
        "datos sin usarlos. Escribe /reanudar cuando quieras volver; "
        "/exportar y /borrar siguen disponibles."
    )


def compose_processing_resumed() -> RichMessage:
    return _text("▶️ ¡Vuelvo! He levantado la limitación y retomo tu resumen semanal 📬")


def compose_processing_is_restricted() -> RichMessage:
    return _text(
        "⏸️ Tengo tus datos en pausa. Escribe /reanudar para volver a usar el bot 😊"
    )


def compose_data_export(text: str) -> RichMessage:
    return _text(text)

from typing import Protocol

BOT_DESCRIPTION = (
    "👋 ¡Hola! Te ayudo a encontrar planes culturales para peques en las "
    "agendas municipales de Madrid 🎭\n\n"
    "📅 Resumen cada viernes y preguntas libres, como «¿Qué hay este sábado?»\n"
    "🤖 IA opcional (Groq, OpenAI, Claude o Gemini) con tu propia clave: "
    "solo ve el texto de las preguntas que no entiendo\n"
    "🔒 Guardo tu chat, distrito y edad (sin nombres) y nunca tus preguntas. "
    "Datos en la UE\n"
    "🛠️ /exportar, /perfil, /limitar y /borrar para tus derechos"
)
BOT_SHORT_DESCRIPTION = (
    "🎭 Planes culturales para peques en Madrid · 🤖 IA opcional · "
    "🔒 No guardo tus preguntas"
)
# Límites de la API de Telegram.
MAX_DESCRIPTION_LENGTH = 512
MAX_SHORT_DESCRIPTION_LENGTH = 120


class BotDescriptionPublisher(Protocol):
    def publish_bot_description(
        self, description: str, short_description: str
    ) -> None: ...


def publish_bot_description(publisher: BotDescriptionPublisher) -> None:
    """Publica la guía general en el perfil público del bot."""
    publisher.publish_bot_description(BOT_DESCRIPTION, BOT_SHORT_DESCRIPTION)

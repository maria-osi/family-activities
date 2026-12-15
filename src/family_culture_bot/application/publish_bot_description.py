from typing import Protocol

BOT_DESCRIPTION = (
    "👋 ¡Hola! Te ayudo a encontrar planes culturales para peques en las "
    "agendas municipales de Madrid 🎭\n"
    "Configura tu distrito y las edades y recibirás un resumen cada semana 📅 "
    "También puedes preguntarme, por ejemplo: «¿Qué hay este sábado en Retiro?» 🔎\n"
    "Uso IA para entender algunas preguntas, solo si tú la activas 🤖 "
    "No guardo el texto de lo que me escribes 🔒"
)
BOT_SHORT_DESCRIPTION = (
    "🎭 Planes culturales para peques en las agendas municipales de Madrid."
)


class BotDescriptionPublisher(Protocol):
    def publish_bot_description(
        self, description: str, short_description: str
    ) -> None: ...


def publish_bot_description(publisher: BotDescriptionPublisher) -> None:
    """Publica la guía general en el perfil público del bot."""
    publisher.publish_bot_description(BOT_DESCRIPTION, BOT_SHORT_DESCRIPTION)

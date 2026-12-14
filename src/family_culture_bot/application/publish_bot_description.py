from typing import Protocol

BOT_DESCRIPTION = (
    "Encuentra actividades culturales infantiles publicadas en las agendas "
    "municipales de Madrid. Tras configurar el distrito y las edades, recibirás "
    "un resumen semanal y podrás preguntar por una fecha y, si quieres, por un "
    "distrito o barrio. Por ejemplo: «¿Qué hay este sábado en Retiro?». "
    "El bot no guarda el texto de tus preguntas."
)
BOT_SHORT_DESCRIPTION = (
    "Actividades culturales infantiles de las agendas municipales de Madrid."
)


class BotDescriptionPublisher(Protocol):
    def publish_bot_description(
        self, description: str, short_description: str
    ) -> None: ...


def publish_bot_description(publisher: BotDescriptionPublisher) -> None:
    """Publica la guía general en el perfil público del bot."""
    publisher.publish_bot_description(BOT_DESCRIPTION, BOT_SHORT_DESCRIPTION)

from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    ActivitySource,
    ActivitySourceError,
)


class ReadOnceActivitySource:
    """Lee las agendas una sola vez y reparte el mismo resultado a cada familia."""

    def __init__(self, source: ActivitySource) -> None:
        self._source = source
        self._result: ActivitySearchResult | None = None
        self._error: ActivitySourceError | None = None

    def find_cultural_activities(self) -> ActivitySearchResult:
        if self._error is not None:
            raise self._error
        if self._result is None:
            try:
                self._result = self._source.find_cultural_activities()
            except ActivitySourceError as error:
                self._error = error
                raise
        return self._result

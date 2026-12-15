import logging
from collections.abc import Callable
from datetime import date
from typing import Protocol

from family_culture_bot.application.find_cultural_activities import (
    ActivitySearchResult,
    ActivitySource,
    ActivitySourceError,
    CulturalActivitySummary,
)
from family_culture_bot.domain.retention import find_catalog_cutoff

_LOGGER = logging.getLogger(__name__)


class ActivityCatalogError(RuntimeError):
    def __init__(self, *, cause: BaseException | None = None) -> None:
        super().__init__("No se pudo usar el catálogo de actividades.")
        self.cause = cause


class ActivityCatalog(Protocol):
    def save_source_activities(
        self, source_key: str, activities: tuple[CulturalActivitySummary, ...]
    ) -> None:
        """Deja el catálogo de la fuente igual a `activities`."""
        ...

    def find_source_activities(
        self, source_key: str
    ) -> tuple[CulturalActivitySummary, ...]: ...

    def remove_expired_activities(self, cutoff: date) -> int: ...


class PersistedActivitySource:
    """Guarda lo que lee una fuente y lo devuelve si la fuente falla."""

    def __init__(
        self,
        source: ActivitySource,
        catalog: ActivityCatalog,
        *,
        source_key: str,
        today: Callable[[], date],
    ) -> None:
        self._source = source
        self._catalog = catalog
        self._source_key = source_key
        self._today = today

    def find_cultural_activities(self) -> ActivitySearchResult:
        try:
            result = self._source.find_cultural_activities()
        except ActivitySourceError:
            stored = self._find_stored_after_failure()
            if not stored:
                raise
            return ActivitySearchResult(
                activities=stored, rejected_count=0, failed_source_count=1
            )
        try:
            self._catalog.save_source_activities(self._source_key, result.activities)
        except ActivityCatalogError:
            _log_catalog_failure()
        self._remove_expired()
        return result

    def _find_stored_after_failure(self) -> tuple[CulturalActivitySummary, ...]:
        self._remove_expired()
        try:
            return self._catalog.find_source_activities(self._source_key)
        except ActivityCatalogError:
            _log_catalog_failure()
            return ()

    def _remove_expired(self) -> None:
        try:
            self._catalog.remove_expired_activities(find_catalog_cutoff(self._today()))
        except ActivityCatalogError:
            _log_catalog_failure()


def _log_catalog_failure() -> None:
    _LOGGER.warning("event=activity_catalog_failed")

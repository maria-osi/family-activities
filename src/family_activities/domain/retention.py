from datetime import date, timedelta

DELIVERY_RETENTION_DAYS = 56
UNFINISHED_REGISTRATION_RETENTION_DAYS = 7
LLM_USAGE_RETENTION_DAYS = 90
CATALOG_RETENTION_DAYS = 7
# Plazo pendiente de confirmar con una persona asesora.
BLOCKED_DATA_RETENTION_YEARS = 3


def find_delivery_cutoff(today: date) -> date:
    return today - timedelta(days=DELIVERY_RETENTION_DAYS)


def find_unfinished_registration_cutoff(today: date) -> date:
    return today - timedelta(days=UNFINISHED_REGISTRATION_RETENTION_DAYS)


def find_llm_usage_cutoff(today: date) -> date:
    return today - timedelta(days=LLM_USAGE_RETENTION_DAYS)


def find_catalog_cutoff(today: date) -> date:
    return today - timedelta(days=CATALOG_RETENTION_DAYS)


def find_blocked_data_cutoff(today: date) -> date:
    try:
        return today.replace(year=today.year - BLOCKED_DATA_RETENTION_YEARS)
    except ValueError:  # 29 de febrero sin año bisiesto
        return today.replace(year=today.year - BLOCKED_DATA_RETENTION_YEARS, day=28)

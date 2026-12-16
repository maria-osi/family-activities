import unicodedata

_SHOW_PLAN_REQUESTS = frozenset(
    {
        "mi agenda",
        "mi plan",
        "ver mi agenda",
        "que hay en mi agenda",
        "que tengo en mi agenda",
        "que hay en mi plan",
        "que tengo en mi plan",
    }
)
_CLEAR_PLAN_REQUESTS = frozenset(
    {"borra mi agenda", "borrar mi agenda", "vacia mi agenda", "vaciar mi agenda"}
)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join("".join(char if char.isalnum() else " " for char in plain).split())


def is_show_plan_request(text: str) -> bool:
    return _normalize(text) in _SHOW_PLAN_REQUESTS


def is_clear_plan_request(text: str) -> bool:
    return _normalize(text) in _CLEAR_PLAN_REQUESTS

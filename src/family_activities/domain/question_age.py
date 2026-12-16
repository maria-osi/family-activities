from .question_period import find_number_word_value

MAX_CHILD_AGE = 17
_YEAR_WORDS = frozenset({"ano", "anos"})


def is_child_age(value: object) -> bool:
    return type(value) is int and 0 <= value <= MAX_CHILD_AGE


def find_question_age(tokens: list[str]) -> int | None:
    """Edad escrita como «10 años» o «diez años» en una pregunta normalizada."""
    for index in range(len(tokens) - 1):
        if tokens[index + 1] not in _YEAR_WORDS:
            continue
        token = tokens[index]
        value = int(token) if token.isascii() and token.isdigit() else None
        if value is None:
            value = find_number_word_value(token)
        if is_child_age(value):
            return value
    return None


def mentions_age(tokens: list[str]) -> bool:
    """Hay un «año(s)» en la pregunta, aunque no se sepa leer la edad."""
    return any(token in _YEAR_WORDS for token in tokens)

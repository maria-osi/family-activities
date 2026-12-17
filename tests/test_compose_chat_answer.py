from dataclasses import replace
from datetime import date, time
from decimal import Decimal

import pytest

from family_activities.application.chat_examples import CHAT_EXAMPLES
from family_activities.application.compose_chat_answer import (
    AI_INTERPRETATION_NOTICE,
    ChatAnswerKind,
    ChatGuide,
    compose_activity_answer,
    compose_chat_guide,
)
from family_activities.application.find_cultural_activities import (
    CulturalActivitySummary,
)
from family_activities.application.format_activity_cards import (
    TELEGRAM_MESSAGE_LIMIT,
)
from family_activities.application.rich_message import measure_length

THURSDAY = date(2026, 12, 10)
FRIDAY = date(2026, 12, 11)
SATURDAY = date(2026, 12, 12)
SUNDAY = date(2026, 12, 13)
ACTIVITY = CulturalActivitySummary(
    title="Taller ficticio",
    venue="Centro cultural de ejemplo",
    area="Hortaleza",
    start_date=THURSDAY,
    start_time=time(10, 30),
    source="Ayuntamiento de Madrid",
    source_url="https://www.madrid.es/taller-ficticio",
    price_eur=Decimal("4.50"),
    is_free=False,
)
FIXED_KINDS = (
    ChatAnswerKind.NO_MATCHES,
    ChatAnswerKind.EMPTY_AGENDA,
    ChatAnswerKind.SOURCE_FAILURE,
    ChatAnswerKind.AREA_CLARIFICATION,
    ChatAnswerKind.DATE_CLARIFICATION,
    ChatAnswerKind.HOME_AREA_CLARIFICATION,
)


def activity_text(*activities: CulturalActivitySummary, **options) -> str:
    return compose_activity_answer(
        ChatAnswerKind.ACTIVITIES,
        activities,
        options.pop("start", THURSDAY),
        options.pop("end", THURSDAY),
        **options,
    ).plain_text


def test_title_and_card_show_resolved_date_and_card_fields() -> None:
    message = compose_activity_answer(
        ChatAnswerKind.ACTIVITIES, (ACTIVITY,), THURSDAY, THURSDAY
    )

    text = message.plain_text
    assert text.startswith("Actividades del jueves 10 de diciembre:")
    assert message.spans[0].bold is True
    for expected in ("Taller ficticio", "10:30", "Centro cultural de ejemplo", "4,50"):
        assert expected in text
    links = [span for span in message.spans if span.url]
    assert [(span.text, span.url) for span in links] == [
        ("Más información", ACTIVITY.source_url)
    ]
    assert ACTIVITY.source_url not in text


def test_title_names_both_dates_for_a_weekend() -> None:
    text = activity_text(ACTIVITY, start=SATURDAY, end=SUNDAY)

    assert text.startswith(
        "Actividades del sábado 12 de diciembre al domingo 13 de diciembre:"
    )


def test_cards_follow_date_then_proximity_with_generic_headings() -> None:
    far = replace(ACTIVITY, title="Lejana", proximity=2)
    near = replace(ACTIVITY, title="Cercana", proximity=0)
    later = replace(ACTIVITY, title="Posterior", start_date=FRIDAY, proximity=0)

    text = activity_text(near, far, later, start=THURSDAY, end=FRIDAY)

    assert text.index("Cercana") < text.index("Lejana") < text.index("Posterior")
    assert text.index("En tu distrito") < text.index("En otros distritos")
    assert "Hortaleza" not in text


def test_answer_fits_telegram_limit() -> None:
    many = tuple(
        replace(ACTIVITY, title=f"Actividad número {number:03d}")
        for number in range(80)
    )

    message = compose_activity_answer(
        ChatAnswerKind.ACTIVITIES,
        many,
        THURSDAY,
        THURSDAY,
        partial_failure=True,
    )

    text = message.plain_text
    assert measure_length(text) <= TELEGRAM_MESSAGE_LIMIT
    assert "Actividad número 000" in text
    assert "Actividad número 079" not in text
    included = [n for n in range(80) if f"Actividad número {n:03d}" in text]
    assert included == list(range(len(included)))
    assert "puede faltar alguna actividad" in text


def test_partial_failure_adds_notice_only_when_requested() -> None:
    assert "puede faltar alguna actividad" in activity_text(
        ACTIVITY, partial_failure=True
    )
    assert "puede faltar" not in activity_text(ACTIVITY)


def test_activities_kind_without_cards_is_rejected() -> None:
    with pytest.raises(ValueError):
        compose_activity_answer(ChatAnswerKind.ACTIVITIES, (), THURSDAY, THURSDAY)


def test_fixed_texts_are_distinct() -> None:
    texts = [
        compose_activity_answer(kind, (), THURSDAY, THURSDAY).plain_text
        for kind in FIXED_KINDS
    ]
    guides = [compose_chat_guide(guide).plain_text for guide in ChatGuide]

    assert all(texts)
    assert len(set(texts + guides)) == len(texts) + len(guides)


@pytest.mark.parametrize("kind", FIXED_KINDS)
def test_fixed_texts_do_not_promise_the_friday_retry(kind: ChatAnswerKind) -> None:
    text = compose_activity_answer(kind, (), THURSDAY, THURSDAY).plain_text

    assert "viernes" not in text.lower()


def test_partial_failure_notice_is_ignored_for_total_source_failure() -> None:
    plain = compose_activity_answer(
        ChatAnswerKind.SOURCE_FAILURE, (), THURSDAY, THURSDAY
    )
    flagged = compose_activity_answer(
        ChatAnswerKind.SOURCE_FAILURE, (), THURSDAY, THURSDAY, partial_failure=True
    )

    assert plain == flagged


def test_help_lists_examples_and_privacy_notice() -> None:
    text = compose_chat_guide(ChatGuide.HELP).plain_text

    for form in ("hoy", "mañana", "este", "próximo", "finde", "15/12"):
        assert form in text
    assert "Ejemplos" in text
    assert text.count("•") >= 8
    assert "solo respondo en este chat" in text.lower()
    assert "no guardo tus preguntas" in text.lower()


def test_help_and_guides_do_not_name_profile_data() -> None:
    texts = [compose_chat_guide(guide).plain_text for guide in ChatGuide]

    assert all(
        text and measure_length(text) <= TELEGRAM_MESSAGE_LIMIT for text in texts
    )
    assert "años" not in "".join(texts)


def test_help_has_one_button_per_chat_example() -> None:
    message = compose_chat_guide(ChatGuide.HELP)

    assert [(button.text, button.key) for button in message.buttons] == [
        (example.question, example.key) for example in CHAT_EXAMPLES
    ]
    for example in CHAT_EXAMPLES:
        assert f"• {example.question}" in message.plain_text
    assert "esta semana" in message.plain_text
    assert "la semana que viene" in message.plain_text
    assert "mi zona" in message.plain_text and "mi barrio" in message.plain_text


def test_help_examples_come_only_from_the_catalogue() -> None:
    text = compose_chat_guide(ChatGuide.HELP).plain_text
    examples = text.split("Ejemplos:")[1].split("Solo respondo")[0]

    bullets = [line for line in examples.splitlines() if line.startswith("•")]
    assert bullets == [f"• {example.question}" for example in CHAT_EXAMPLES]


def test_only_help_has_buttons() -> None:
    for guide in ChatGuide:
        has_buttons = bool(compose_chat_guide(guide).buttons)
        assert has_buttons is (guide is ChatGuide.HELP)
    for kind in FIXED_KINDS:
        assert compose_activity_answer(kind, (), THURSDAY, THURSDAY).buttons == ()
    activity_message = compose_activity_answer(
        ChatAnswerKind.ACTIVITIES, (ACTIVITY,), THURSDAY, THURSDAY
    )
    assert [button.text for button in activity_message.buttons] == ["➕ Añadir 1"]
    assert activity_message.buttons[0].key.startswith("plan:add:")


def test_buttons_do_not_name_profile_data() -> None:
    message = compose_chat_guide(ChatGuide.HELP)

    for button in message.buttons:
        assert "mi zona" in button.text.lower()
        assert "años" not in button.text


def test_date_clarification_names_the_week_expressions() -> None:
    text = compose_activity_answer(
        ChatAnswerKind.DATE_CLARIFICATION, (), THURSDAY, THURSDAY
    ).plain_text

    assert "esta semana" in text and "la semana que viene" in text


def test_home_area_clarification_asks_for_a_district_or_neighbourhood() -> None:
    text = compose_activity_answer(
        ChatAnswerKind.HOME_AREA_CLARIFICATION, (), THURSDAY, THURSDAY
    ).plain_text

    assert "distrito o barrio" in text


def test_week_answer_has_date_range_title_and_fits_limit() -> None:
    many = tuple(
        replace(
            ACTIVITY,
            title=f"Actividad número {number:03d}",
            start_date=date(2026, 12, 7 + number % 7),
        )
        for number in range(80)
    )

    message = compose_activity_answer(
        ChatAnswerKind.ACTIVITIES, many, date(2026, 12, 7), date(2026, 12, 13)
    )

    text = message.plain_text
    assert text.startswith(
        "Actividades del lunes 7 de diciembre al domingo 13 de diciembre:"
    )
    assert measure_length(text) <= TELEGRAM_MESSAGE_LIMIT
    assert "Hortaleza" not in text


@pytest.mark.parametrize("kind", FIXED_KINDS)
def test_ai_notice_closes_fixed_answers(kind: ChatAnswerKind) -> None:
    text = compose_activity_answer(
        kind, (), THURSDAY, THURSDAY, ai_interpreted=True
    ).plain_text

    assert text.endswith("\n\n" + AI_INTERPRETATION_NOTICE)


def test_ai_notice_follows_partial_failure_notice() -> None:
    text = compose_activity_answer(
        ChatAnswerKind.NO_MATCHES,
        (),
        THURSDAY,
        THURSDAY,
        partial_failure=True,
        ai_interpreted=True,
    ).plain_text

    assert text.index("puede faltar alguna actividad") < text.index(
        AI_INTERPRETATION_NOTICE
    )
    assert text.endswith(AI_INTERPRETATION_NOTICE)


def test_ai_notice_closes_cards() -> None:
    assert activity_text(ACTIVITY, ai_interpreted=True).endswith(
        AI_INTERPRETATION_NOTICE
    )


def test_ai_notice_survives_card_truncation() -> None:
    many = tuple(
        replace(ACTIVITY, title=f"Actividad número {number:03d}")
        for number in range(80)
    )

    text = compose_activity_answer(
        ChatAnswerKind.ACTIVITIES,
        many,
        THURSDAY,
        THURSDAY,
        partial_failure=True,
        ai_interpreted=True,
    ).plain_text

    assert measure_length(text) <= TELEGRAM_MESSAGE_LIMIT
    assert "Actividad número 079" not in text
    assert "puede faltar alguna actividad" in text
    assert text.endswith(AI_INTERPRETATION_NOTICE)


@pytest.mark.parametrize("kind", FIXED_KINDS)
def test_answers_without_ai_have_no_notice(kind: ChatAnswerKind) -> None:
    text = compose_activity_answer(kind, (), THURSDAY, THURSDAY).plain_text

    assert AI_INTERPRETATION_NOTICE not in text
    assert AI_INTERPRETATION_NOTICE not in activity_text(ACTIVITY)
    assert AI_INTERPRETATION_NOTICE not in activity_text(ACTIVITY, partial_failure=True)


def test_help_lists_every_command_the_bot_handles() -> None:
    import re
    from pathlib import Path

    import family_activities.presentation.telegram.telegram_updates as updates

    handled = set(re.findall(r'"(/[a-z]+)"', Path(updates.__file__).read_text()))
    text = compose_chat_guide(ChatGuide.HELP).plain_text

    assert handled >= {"/borrar", "/clave", "/configuracion", "/agenda"}
    assert {command for command in handled if command not in text} == set()


def test_a_walking_search_says_the_criterion_in_the_title() -> None:
    message = compose_activity_answer(
        ChatAnswerKind.ACTIVITIES,
        (ACTIVITY,),
        date(2026, 12, 19),
        date(2026, 12, 19),
        walking=True,
    )

    assert "a unos 30 minutos andando:" in message.plain_text


def test_unconfirmed_age_has_its_own_section_after_confirmed_ones() -> None:
    confirmed = replace(ACTIVITY, title="Con edad", min_age_years=6)
    family = replace(ACTIVITY, title="Familiar", age_unconfirmed=True)

    text = activity_text(confirmed, family, replace(family, title="Otra"))

    section = text.index("👪 PARA FAMILIAS, EDAD SIN CONFIRMAR")
    assert text.index("Con edad") < section < text.index("Familiar")
    assert text.count("EDAD SIN CONFIRMAR") == 1
    assert text.count("📅 JUEVES 10 DE DICIEMBRE") == 2
    assert "👶 sin confirmar" in text[section:]
    assert "EDAD SIN CONFIRMAR" not in activity_text(confirmed)


def test_ongoing_activity_shows_the_asked_day_and_not_its_first_one() -> None:
    ongoing = replace(ACTIVITY, start_date=date(2026, 10, 1), session_date=SATURDAY)

    text = activity_text(ongoing, start=SATURDAY, end=SATURDAY)

    assert "📅 SÁBADO 12 DE DICIEMBRE" in text
    assert "OCTUBRE" not in text


@pytest.mark.parametrize(("unconfirmed", "warned"), [(True, True), (False, False)])
def test_first_line_warns_when_no_card_confirms_the_requested_age(
    unconfirmed: bool, warned: bool
) -> None:
    card = replace(ACTIVITY, age_unconfirmed=unconfirmed)

    message = compose_activity_answer(
        ChatAnswerKind.ACTIVITIES, (card,), SATURDAY, SATURDAY, requested_age=4
    )

    first_line = message.plain_text.splitlines()[0]
    assert ("No he detectado actividades para 4 años" in first_line) is warned


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (
            {"area": "Latina", "requested_age": 1},
            "en Latina para 1 año en esas fechas. ¡Prueba con otro día o sin la zona!",
        ),
        (
            {"area": "Latina"},
            "en Latina en esas fechas. ¡Prueba con otro día o sin la zona!",
        ),
        (
            {"requested_age": 8},
            "para 8 años en esas fechas. ¡Prueba con otro día!",
        ),
        (
            {"area": "Centro", "walking": True},
            "a unos 30 minutos andando en esas fechas. ¡Prueba con otro día!",
        ),
    ],
)
def test_no_matches_says_what_was_searched(options: dict, expected: str) -> None:
    today = date(2026, 12, 17)

    message = compose_activity_answer(
        ChatAnswerKind.NO_MATCHES, (), today, today, **options
    )

    assert message.plain_text == f"🤷 No he encontrado actividades {expected}"

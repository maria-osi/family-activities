"""Compara Groq y OpenAI sobre el conjunto sintético de preguntas.

Lee `QUESTIONS_PATH` (opcional), `GROQ_API_KEY`, `OPENAI_API_KEY`, `GROQ_MODEL` y `OPENAI_MODEL` del entorno.
Mide aciertos, latencia y coste con las tarifas de PRICES_USD_PER_MILLION.
No forma parte de `python -m pytest`.
"""

import importlib.util
import os
import statistics
import sys
import time
from pathlib import Path

from family_culture_bot.application.llm_usage_recorder import LlmUsage
from family_culture_bot.infrastructure.groq.groq_query_interpreter import (
    DEFAULT_GROQ_MODEL,
    GroqQueryInterpreter,
)
from family_culture_bot.infrastructure.openai.openai_query_interpreter import (
    DEFAULT_OPENAI_MODEL,
    OpenAIQueryInterpreter,
)
from family_culture_bot.infrastructure.profiles.yaml_area_map_reader import (
    YamlAreaMapReader,
)

_SCRIPTS = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "evaluate_groq_interpreter", _SCRIPTS / "evaluate_groq_interpreter.py"
)
base = importlib.util.module_from_spec(_spec)
sys.modules["evaluate_groq_interpreter"] = base
_spec.loader.exec_module(base)

# (entrada, salida) en USD por millón de tokens.
PRICES_USD_PER_MILLION = {
    "openai/gpt-oss-20b": (0.075, 0.30),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "gpt-4o-mini": (0.15, 0.60),
}


class _Collector:
    def __init__(self) -> None:
        self.usages: list[LlmUsage] = []

    def record_llm_usage(self, usage: LlmUsage) -> None:
        self.usages.append(usage)


def _run(name, factory, key, model, area_map, cases, pause):
    collector = _Collector()
    interpreter = factory(key, model, area_map, usage_recorder=collector)
    results = base.evaluate_groq_cases(cases, interpreter, area_map, sleep=pause)
    hits = sum(r.outcome is base.CaseOutcome.HIT for r in results)
    ok = [u for u in collector.usages if u.succeeded]
    tin = sum(u.input_tokens or 0 for u in ok)
    tout = sum(u.output_tokens or 0 for u in ok)
    price_in, price_out = PRICES_USD_PER_MILLION.get(model, (0.0, 0.0))
    cost = (tin * price_in + tout * price_out) / 1_000_000
    latencies = sorted(u.latency_ms for u in ok)
    print(f"\n== {name} ({model}) ==")
    for number, (case, result) in enumerate(zip(cases, results), start=1):
        if result.outcome is not base.CaseOutcome.HIT:
            print(f"  Caso {number} {base._describe(result)}: {case.question}")
    print(f"Aciertos: {hits} de {len(results)}")
    if latencies:
        print(
            f"Latencia: mediana {statistics.median(latencies)} ms, "
            f"máx. {latencies[-1]} ms"
        )
    print(f"Tokens: {tin} entrada, {tout} salida -> {cost:.5f} USD")
    print(f"Coste por 1000 preguntas: {cost / len(cases) * 1000:.4f} USD")


def main() -> int:
    env = os.environ
    area_map = YamlAreaMapReader(base.AREAS_PATH).find_area_map()
    custom = env.get("QUESTIONS_PATH", "").strip()
    cases = base.load_cases(Path(custom)) if custom else base.load_cases()
    providers = (
        (
            "Groq",
            GroqQueryInterpreter,
            env.get("GROQ_API_KEY", "").strip(),
            env.get("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODEL,
            time.sleep,
        ),
        (
            "OpenAI",
            OpenAIQueryInterpreter,
            env.get("OPENAI_API_KEY", "").strip(),
            env.get("OPENAI_MODEL", "").strip() or DEFAULT_OPENAI_MODEL,
            lambda _seconds: None,
        ),
    )
    for name, factory, key, model, pause in providers:
        if not key:
            print(f"Falta la clave de {name}.", file=sys.stderr)
            return 2
        _run(name, factory, key, model, area_map, cases, pause)
    return 0


if __name__ == "__main__":
    sys.exit(main())

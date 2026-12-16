CREATE TABLE llm_usage_daily (
    day TEXT NOT NULL,
    provider TEXT NOT NULL CHECK (provider IN ('groq', 'openai', 'claude', 'gemini')),
    outcome TEXT NOT NULL,
    calls INTEGER NOT NULL DEFAULT 0 CHECK (calls >= 0),
    total_latency_ms INTEGER NOT NULL DEFAULT 0 CHECK (total_latency_ms >= 0),
    max_latency_ms INTEGER NOT NULL DEFAULT 0 CHECK (max_latency_ms >= 0),
    input_tokens INTEGER NOT NULL DEFAULT 0 CHECK (input_tokens >= 0),
    output_tokens INTEGER NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
    calls_without_tokens INTEGER NOT NULL DEFAULT 0 CHECK (calls_without_tokens >= 0),
    estimated_cost_microusd INTEGER NOT NULL DEFAULT 0 CHECK (estimated_cost_microusd >= 0),
    calls_without_cost INTEGER NOT NULL DEFAULT 0 CHECK (calls_without_cost >= 0),
    PRIMARY KEY (day, provider, outcome)
)

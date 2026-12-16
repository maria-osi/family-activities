ALTER TABLE families ADD COLUMN llm_provider TEXT
    CHECK (llm_provider IN ('groq', 'openai', 'claude', 'gemini'));
ALTER TABLE families ADD COLUMN llm_consent_version TEXT;
ALTER TABLE families ADD COLUMN llm_consented_at TEXT;
ALTER TABLE families ADD COLUMN pending_llm_provider TEXT
    CHECK (pending_llm_provider IN ('groq', 'openai', 'claude', 'gemini'));
ALTER TABLE families ADD COLUMN pending_llm_consent_version TEXT;
ALTER TABLE families ADD COLUMN pending_llm_consented_at TEXT;

UPDATE families
SET llm_provider = 'groq',
    llm_consent_version = groq_consent_version,
    llm_consented_at = groq_consented_at
WHERE llm_key_ciphertext IS NOT NULL OR groq_consent_version IS NOT NULL;

UPDATE families
SET state = 'awaiting_provider'
WHERE state = 'awaiting_key'
  AND llm_provider IS NULL;

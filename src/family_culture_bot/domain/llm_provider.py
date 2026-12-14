from enum import StrEnum


class LlmProvider(StrEnum):
    GROQ = "groq"
    OPENAI = "openai"
    CLAUDE = "claude"
    GEMINI = "gemini"

    @property
    def public_name(self) -> str:
        return {
            self.GROQ: "Groq",
            self.OPENAI: "OpenAI",
            self.CLAUDE: "Claude",
            self.GEMINI: "Gemini",
        }[self]

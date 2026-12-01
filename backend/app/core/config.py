from pydantic import Field, field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    # Rate-limit counters (slowapi): in process by default, so a fresh install (also on
    # Windows, which has no native Redis) needs no Redis; set redis://… to share them.
    REDIS_URL: str = "memory://"
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    LLM_PROVIDER: str = "ollama"
    OLLAMA_BASE_URL: str = "http://host.docker.internal:11434"
    OLLAMA_MODEL: str = "gemma4:e4b"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    MIRA_REALTIME_MODEL: str = "gpt-realtime-2.1"
    MIRA_REALTIME_VOICE: str = "marin"
    MIRA_OPENROUTER_AUDIO_MODEL: str = "openai/gpt-audio"
    MIRA_OPENROUTER_AUDIO_VOICE: str = "nova"
    GEMINI_API_KEY: str = ""
    MIRA_GEMINI_LIVE_MODEL: str = "models/gemini-2.5-flash-native-audio-latest"
    MIRA_GEMINI_VOICE: str = "Aoede"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-haiku-latest"
    ANTHROPIC_MAX_TOKENS: int = 8192
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_MODEL: str = "deepseek-chat"
    # No OPENROUTER_API_KEY: every account saves its own key in Settings → Dein Konto
    # (app.services.learner.api_keys). A leftover line in an old .env is ignored.
    # Every OpenRouter call tries free models first, then MIRA_FALLBACK_MODEL (at most 3
    # models in all: OpenRouter's limit). A feature setting left empty uses MIRA_FREE_MODELS;
    # set one to a comma-separated list to give that feature its own models.
    MIRA_FREE_MODELS: str = "nvidia/nemotron-3.5-super-vl:free,openrouter/free"  # openrouter/free: any free model
    MIRA_FALLBACK_MODEL: str = "openrouter/auto"  # only when every free model fails or is rate-limited
    # openrouter/auto stays in the cheapest band and never picks these (wildcards allowed).
    MIRA_AUTO_ROUTER_COST_TIER: str = "low"
    MIRA_AUTO_ROUTER_EXCLUDED: str = "anthropic/*,openai/*"
    OPENROUTER_MODEL: str = ""  # typed replies (Einfach Reden)
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    MIRA_EXAM_MODEL: str = ""  # B1/B2 evaluation
    MIRA_TAFEL_MODEL: str = ""  # learner corrections on the Tafel
    MIRA_SATZMASCHINE_MODEL: str = ""  # Satzmaschine sentence analysis
    MIRA_BAUSTEINE_MODEL: str = ""  # Bausteine sentences: splitting into bricks and proofreading swaps
    # Modelltest (Sahil's choice, 2026-10-17): free models could not write trustworthy Sprachbausteine,
    # so it runs on two cheap models (neither Anthropic nor OpenAI), about 2–5 cents per full paper.
    MIRA_MOCK_EXAM_MODEL: str = "deepseek/deepseek-v4.1-flash"  # writes the telc Teile, rates Schreiben
    MIRA_MOCK_EXAM_SOLVER_MODEL: str = "z-ai/glm-5.3-flash"  # solves each Teil blind to check its key
    MIRA_PIPECAT_MODEL: str = ""  # Mira's replies in live calls
    MIRA_PIPECAT_TTS_VOICE: str = "aura-2-viktoria-de"
    # Live calls end after this long without learner speech, and at this total length,
    # so a forgotten tab cannot keep streaming (billed) microphone audio.
    MIRA_CALL_IDLE_TIMEOUT_SECS: int = Field(default=180, ge=30)
    MIRA_CALL_MAX_DURATION_SECS: int = Field(default=1800, ge=60)
    DEEPGRAM_API_KEY: str = ""
    LIVEKIT_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: str = ""
    # Accounts (invite-only): login lasts this many days; new invites expire after INVITE_DEFAULT_DAYS.
    AUTH_SESSION_DAYS: int = Field(default=30, ge=1, le=365)
    INVITE_DEFAULT_DAYS: int = Field(default=14, ge=1, le=365)
    # Address in invite links made on the command line (the app uses the address it was opened with).
    PUBLIC_BASE_URL: str = "http://127.0.0.1:8000"
    RATE_LIMIT_ENABLED: bool = True
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]
    LOG_LEVEL: str = "INFO"

    # Default AI usage quotas for new/subscribed users. A quota value of 0 means unlimited.
    DEFAULT_CONVERSATION_MAX_DURATION: int = 1800
    DEFAULT_CONVERSATION_INACTIVITY_TIMEOUT: int = 180
    DEFAULT_CONVERSATION_WEEKLY_SESSIONS: int = 0
    DEFAULT_CONVERSATION_DAILY_MINUTES: int = 30
    DEFAULT_CONVERSATION_WEEKLY_MINUTES: int = 90
    DEFAULT_MONTHLY_TOKENS_LIMIT: int = 1_000_000

    # Freemium quotas for unsubscribed users when STRIPE_ENABLED=true.
    # A quota value of 0 means the feature is entirely blocked for free users.
    FREEMIUM_CHAT_DAILY_MESSAGES: int = 5
    FREEMIUM_LESSONS_DAILY: int = 3
    FREEMIUM_LISTENING_WEEKLY: int = 3
    FREEMIUM_READING_WEEKLY: int = 3
    FREEMIUM_VOICE_WEEKLY_MINUTES: int = 5
    FREEMIUM_TRIAL_ENABLED: bool = True

    # Stripe (for paid plans and billing management)
    STRIPE_ENABLED: bool = False

    @field_validator(
        "DEFAULT_CONVERSATION_WEEKLY_SESSIONS",
        "DEFAULT_CONVERSATION_DAILY_MINUTES",
        "DEFAULT_CONVERSATION_WEEKLY_MINUTES",
        "DEFAULT_MONTHLY_TOKENS_LIMIT",
    )
    @classmethod
    def validate_unlimited_quota(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Quota defaults must be greater than or equal to 0")
        return value

    @field_validator("DEFAULT_CONVERSATION_MAX_DURATION")
    @classmethod
    def validate_default_max_duration(cls, value: int) -> int:
        if value not in (900, 1800):
            raise ValueError("DEFAULT_CONVERSATION_MAX_DURATION must be 900 or 1800")
        return value

    @field_validator("DEFAULT_CONVERSATION_INACTIVITY_TIMEOUT")
    @classmethod
    def validate_default_inactivity_timeout(cls, value: int) -> int:
        if value not in (60, 180, 300):
            raise ValueError("DEFAULT_CONVERSATION_INACTIVITY_TIMEOUT must be 60, 180, or 300")
        return value

    @field_validator(
        "FREEMIUM_CHAT_DAILY_MESSAGES",
        "FREEMIUM_LESSONS_DAILY",
        "FREEMIUM_LISTENING_WEEKLY",
        "FREEMIUM_READING_WEEKLY",
        "FREEMIUM_VOICE_WEEKLY_MINUTES",
    )
    @classmethod
    def validate_freemium_quotas(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Freemium quota values must be >= 0")
        return value

    # Ignore stale keys from older .env files instead of refusing to start.
    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()

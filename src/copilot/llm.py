"""Build the chat model for the configured provider.

Everything else in the project only calls build_chat_model(), so switching between
the local Ollama model and the hosted Groq model is one line in .env.
"""

from copilot.config import settings

LLM_TIMEOUT_S = 120  # one LLM call may not take longer than this
MAX_OUTPUT_TOKENS = 1024  # stops a model that keeps generating


def default_model(provider: str) -> str:
    return settings.groq_model if provider == "groq" else settings.llm_model


def build_chat_model(provider: str | None = None, model: str | None = None):
    provider = provider or settings.llm_provider
    model = model or default_model(provider)

    if provider == "groq":
        if settings.groq_api_key is None or not settings.groq_api_key.get_secret_value():
            raise RuntimeError("GROQ_API_KEY is missing: add it to .env (never commit it).")
        from langchain_core.rate_limiters import InMemoryRateLimiter
        from langchain_groq import ChatGroq

        # Pace calls a little below the free-tier limit instead of hitting "too many requests".
        pacing = InMemoryRateLimiter(
            requests_per_second=settings.groq_requests_per_minute * 0.9 / 60,
            check_every_n_seconds=0.5,
            max_bucket_size=1,
        )

        return ChatGroq(
            model=model,
            api_key=settings.groq_api_key,
            temperature=0,
            max_tokens=MAX_OUTPUT_TOKENS,
            timeout=LLM_TIMEOUT_S,
            max_retries=3,  # waits and retries when the free tier still says "too many requests"
            rate_limiter=pacing,
            reasoning_format="hidden",  # no <think> text in the answer
        )

    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model,
            base_url=settings.ollama_base_url,
            temperature=0,
            reasoning=False,
            num_predict=MAX_OUTPUT_TOKENS,
            client_kwargs={"timeout": LLM_TIMEOUT_S},
        )

    raise ValueError(f"Unknown LLM provider: {provider}")

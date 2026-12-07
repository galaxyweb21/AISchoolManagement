import hashlib
import logging
import time

from django.conf import settings
from django.core.cache import cache

from .models import AIModelConfig, AgentLog

logger = logging.getLogger("ai_agent")

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    import anthropic
except ImportError:
    anthropic = None

try:
    from groq import Groq
except ImportError:
    Groq = None


class AIRateLimitExceeded(Exception):
    """Raised when a user exceeds their daily AI request quota."""


class AIProviderError(Exception):
    """Raised when every retry attempt against a provider has failed."""


# Requests per user per rolling 24h window. Override with AI_DAILY_REQUEST_LIMIT in settings/env.
DAILY_REQUEST_LIMIT = getattr(settings, "AI_DAILY_REQUEST_LIMIT", 200)

# How long identical low-risk prompts are cached for, in seconds. 0 disables caching.
CACHE_TTL_SECONDS = getattr(settings, "AI_CACHE_TTL_SECONDS", 600)

# Retry policy for transient provider errors (timeouts, 429s, connection resets).
MAX_RETRIES = getattr(settings, "AI_MAX_RETRIES", 2)
RETRY_BACKOFF_SECONDS = getattr(settings, "AI_RETRY_BACKOFF_SECONDS", 1.5)


def _get_default_config():
    return AIModelConfig.objects.filter(is_default=True).first() or AIModelConfig()


def _rate_limit_key(user):
    from django.utils import timezone
    today = timezone.now().strftime("%Y%m%d")
    uid = getattr(user, "id", "anonymous")
    return f"ai_quota:{uid}:{today}"


def _check_and_increment_rate_limit(user):
    """Simple sliding-per-day counter backed by the Django cache.

    This intentionally avoids a new DB model/migration: it's a soft, in-process
    guardrail against runaway AI spend, not a strict billing meter. For hard
    multi-tenant quota enforcement, back this with a persisted model instead.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return
    key = _rate_limit_key(user)
    count = cache.get(key, 0)
    if count >= DAILY_REQUEST_LIMIT:
        raise AIRateLimitExceeded(
            f"Daily AI request limit ({DAILY_REQUEST_LIMIT}) reached. Try again tomorrow."
        )
    # 26h TTL so the counter always outlives "today" regardless of timezone edges.
    cache.set(key, count + 1, timeout=26 * 3600)


def _cache_key(prompt, config):
    raw = f"{config.provider}:{config.model_name}:{config.temperature}:{prompt}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"ai_response:{digest}"


def _call_openai(prompt, config):
    if OpenAI is None:
        raise RuntimeError("openai package not installed")
    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    resp = client.chat.completions.create(
        model=config.model_name,
        messages=[{"role": "user", "content": prompt}],
        temperature=config.temperature,
        max_tokens=config.max_tokens,
    )
    return resp.choices[0].message.content, resp.usage.total_tokens


def _call_anthropic(prompt, config):
    if anthropic is None:
        raise RuntimeError("anthropic package not installed")
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    msg = client.messages.create(
        model=config.model_name,
        max_tokens=config.max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    tokens = getattr(getattr(msg, "usage", None), "input_tokens", 0) + getattr(
        getattr(msg, "usage", None), "output_tokens", 0
    )
    return msg.content[0].text, tokens


def _call_groq(prompt, config):
    """Groq's OpenAI-compatible chat completions API - very low latency, useful
    as a cheap/fast default or as an automatic fallback provider."""
    if Groq is None:
        raise RuntimeError("groq package not installed")
    api_key = getattr(settings, "GROQ_API_KEY", "")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=config.model_name,
        messages=[{"role": "user", "content": prompt}],
        temperature=config.temperature,
        max_tokens=config.max_tokens,
    )
    tokens = getattr(getattr(resp, "usage", None), "total_tokens", 0) or 0
    return resp.choices[0].message.content, tokens


_PROVIDER_DISPATCH = {
    AIModelConfig.Provider.OPENAI: _call_openai,
    AIModelConfig.Provider.ANTHROPIC: _call_anthropic,
    AIModelConfig.Provider.GROQ: _call_groq,
}


def _call_provider_with_retry(prompt, config):
    """Call the configured provider, retrying transient failures with backoff."""
    call_fn = _PROVIDER_DISPATCH.get(config.provider)
    if call_fn is None:
        return "[LOCAL MODEL STUB]", 0

    last_exc = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            return call_fn(prompt, config)
        except Exception as exc:  # noqa: BLE001 - provider SDKs raise varied exception types
            last_exc = exc
            logger.warning(
                "AI provider call failed (attempt %s/%s) provider=%s model=%s: %s",
                attempt + 1, MAX_RETRIES + 1, config.provider, config.model_name, exc,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
    raise AIProviderError(f"{config.provider} call failed after {MAX_RETRIES + 1} attempts: {last_exc}")


def run_agent(prompt: str, user=None, agent_name="generic", risk="LOW", requires_approval=False, use_cache=None):
    """Main entry point. Always logs to AgentLog.

    - Enforces a per-user daily request quota (raises AIRateLimitExceeded).
    - Caches identical LOW-risk prompts briefly to cut latency and cost.
    - Retries transient provider failures before giving up.
    """
    _check_and_increment_rate_limit(user)

    config = _get_default_config()
    should_cache = CACHE_TTL_SECONDS > 0 and (use_cache if use_cache is not None else risk == "LOW")
    cache_key = _cache_key(prompt, config) if should_cache else None

    log = AgentLog.objects.create(
        user=user, agent_name=agent_name, prompt=prompt,
        provider=config.provider, model_name=config.model_name,
        risk_level=risk, requires_approval=requires_approval,
    )

    if cache_key:
        cached = cache.get(cache_key)
        if cached is not None:
            log.response = cached["text"]
            log.tokens_used = cached["tokens"]
            log.save(update_fields=["response", "tokens_used"])
            logger.info("AI cache hit agent=%s user=%s", agent_name, getattr(user, "id", None))
            return log

    started = time.monotonic()
    try:
        text, tokens = _call_provider_with_retry(prompt, config)
        latency_ms = int((time.monotonic() - started) * 1000)
        log.response = text
        log.tokens_used = tokens
        log.save(update_fields=["response", "tokens_used"])
        logger.info(
            "AI call ok agent=%s provider=%s model=%s tokens=%s latency_ms=%s",
            agent_name, config.provider, config.model_name, tokens, latency_ms,
        )
        if cache_key:
            cache.set(cache_key, {"text": text, "tokens": tokens}, timeout=CACHE_TTL_SECONDS)
        return log
    except Exception as exc:
        log.response = f"ERROR: {exc}"
        log.save(update_fields=["response"])
        logger.error("AI call failed agent=%s provider=%s: %s", agent_name, config.provider, exc)
        raise

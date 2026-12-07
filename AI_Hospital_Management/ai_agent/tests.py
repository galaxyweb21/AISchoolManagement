from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from . import services
from .models import AgentLog

User = get_user_model()


class RunAgentTests(TestCase):
    """These exercise the guardrails around run_agent - quota, caching and
    retries - without making any real network calls to an AI provider."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username="nurse1", password="x", role=User.Role.NURSE)

    def tearDown(self):
        cache.clear()

    @patch("ai_agent.services._call_provider_with_retry", return_value=("mocked response", 42))
    def test_run_agent_logs_and_returns_response(self, mock_call):
        log = services.run_agent("hello", user=self.user, agent_name="test", risk="LOW")
        self.assertEqual(log.response, "mocked response")
        self.assertEqual(log.tokens_used, 42)
        self.assertTrue(AgentLog.objects.filter(pk=log.pk).exists())
        mock_call.assert_called_once()

    @patch("ai_agent.services._call_provider_with_retry", return_value=("cached!", 10))
    def test_identical_low_risk_prompt_is_served_from_cache(self, mock_call):
        services.run_agent("same prompt", user=self.user, agent_name="test", risk="LOW")
        services.run_agent("same prompt", user=self.user, agent_name="test", risk="LOW")
        # Provider should only be hit once - the second call is a cache hit.
        self.assertEqual(mock_call.call_count, 1)
        self.assertEqual(AgentLog.objects.count(), 2)

    @patch("ai_agent.services._call_provider_with_retry", return_value=("fresh", 5))
    def test_high_risk_prompts_are_never_cached(self, mock_call):
        services.run_agent("diagnose this", user=self.user, agent_name="test", risk="HIGH")
        services.run_agent("diagnose this", user=self.user, agent_name="test", risk="HIGH")
        self.assertEqual(mock_call.call_count, 2)

    @patch("ai_agent.services._call_provider_with_retry", return_value=("ok", 1))
    def test_daily_rate_limit_is_enforced_per_user(self, mock_call):
        original_limit = services.DAILY_REQUEST_LIMIT
        services.DAILY_REQUEST_LIMIT = 2
        try:
            services.run_agent("q1", user=self.user, agent_name="test", risk="MEDIUM")
            services.run_agent("q2", user=self.user, agent_name="test", risk="MEDIUM")
            with self.assertRaises(services.AIRateLimitExceeded):
                services.run_agent("q3", user=self.user, agent_name="test", risk="MEDIUM")
        finally:
            services.DAILY_REQUEST_LIMIT = original_limit

    @patch(
        "ai_agent.services._call_provider_with_retry",
        side_effect=services.AIProviderError("boom"),
    )
    def test_provider_failure_is_logged_and_reraised(self, mock_call):
        with self.assertRaises(services.AIProviderError):
            services.run_agent("will fail", user=self.user, agent_name="test", risk="LOW")
        log = AgentLog.objects.latest("created_at")
        self.assertIn("ERROR", log.response)

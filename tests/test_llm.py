from __future__ import annotations

from io import BytesIO
import json
import urllib.error
import unittest
from unittest import mock

from pointerflow.llm import (
    FakePlannerProvider,
    LLMPlanner,
    OllamaChatProvider,
    PlannerError,
    PlannerPrompt,
    PlannerRequest,
    PlannerResponseError,
    PlannerTimeoutError,
    ProviderNotConfiguredError,
    _post_json,
    _ollama_chat_url,
    build_planner_prompt,
    load_provider_from_env,
    parse_planner_action,
)


class TimeoutProvider:
    name = "timeout"
    model = "timeout-model"

    def complete(self, prompt, timeout):
        del prompt, timeout
        raise TimeoutError("too slow")


class LLMPlannerTests(unittest.TestCase):
    def request(self):
        return PlannerRequest(
            task="open Finder",
            observation={
                "app": {"name": "Finder", "pid": 42},
                "window": {"title": "Downloads"},
                "controls": [{"role": "AXButton", "label": "Back"}],
            },
            memory_hits=[{"app": "Finder", "control": "Downloads"}],
            history=[{"type": "open_app", "app": "Finder"}],
            last_error="button not found",
        )

    def test_build_prompt_includes_task_observation_memory_history_and_error(self):
        prompt = build_planner_prompt(self.request(), model="model-a")
        payload = json.loads(prompt.user)

        self.assertEqual(prompt.model, "model-a")
        self.assertIn("PointerFlow macOS navigation planner", prompt.system)
        self.assertEqual(payload["task"], "open Finder")
        self.assertEqual(payload["observation"]["app"]["name"], "Finder")
        self.assertEqual(payload["memory_hits"][0]["control"], "Downloads")
        self.assertEqual(payload["history"][0]["type"], "open_app")
        self.assertEqual(payload["last_error"], "button not found")
        self.assertTrue(payload["allowed_actions"])
        self.assertIn("output_rules", payload)
        self.assertIn("success", prompt.system)
        done_schema = next(action for action in payload["allowed_actions"] if action["type"] == "done")
        self.assertEqual(done_schema["example"]["success"], True)
        self.assertIn("reason", done_schema["example"])

    def test_parse_valid_planner_response_as_action(self):
        action = parse_planner_action('{"type": "click", "x": 10, "y": 20}')

        self.assertEqual(action.type, "click")
        self.assertEqual(action.payload["x"], 10.0)

    def test_parse_rejects_free_form_response(self):
        with self.assertRaises(PlannerResponseError) as context:
            parse_planner_action('Click the button at {"x": 10, "y": 20}')

        self.assertTrue(context.exception.retryable)

    def test_parse_rejects_malformed_action_json(self):
        with self.assertRaises(PlannerResponseError) as context:
            parse_planner_action('{"type": "click", "x": "bad", "y": 20}')

        self.assertIn("action validation", str(context.exception))
        self.assertTrue(context.exception.retryable)

    def test_fake_provider_planner_returns_validated_decision(self):
        provider = FakePlannerProvider(
            responses=['{"type": "open_app", "app": "Finder"}'],
            model="fake-planner",
        )
        planner = LLMPlanner(provider=provider)

        decision = planner.plan(self.request())

        self.assertEqual(decision.action.type, "open_app")
        self.assertEqual(decision.as_dict()["provider"], "fake")
        self.assertEqual(len(provider.calls), 1)

    def test_timeout_is_wrapped_as_planner_timeout(self):
        planner = LLMPlanner(provider=TimeoutProvider(), timeout=0.01)

        with self.assertRaises(PlannerTimeoutError):
            planner.plan(self.request())

    def test_missing_provider_configuration_is_clear(self):
        with self.assertRaises(ProviderNotConfiguredError) as context:
            load_provider_from_env({})

        self.assertIn("POINTERFLOW_LLM_PROVIDER", str(context.exception))

    def test_missing_model_configuration_is_clear(self):
        with self.assertRaises(ProviderNotConfiguredError) as context:
            load_provider_from_env({"POINTERFLOW_LLM_PROVIDER": "openai"})

        self.assertIn("POINTERFLOW_LLM_MODEL", str(context.exception))

    def test_provider_specific_api_keys_are_loaded_from_environment(self):
        openai_provider = load_provider_from_env(
            {
                "POINTERFLOW_LLM_PROVIDER": "openai",
                "POINTERFLOW_LLM_MODEL": "model-a",
                "OPENAI_API_KEY": "key",
            }
        )
        anthropic_provider = load_provider_from_env(
            {
                "POINTERFLOW_LLM_PROVIDER": "anthropic",
                "POINTERFLOW_LLM_MODEL": "model-b",
                "ANTHROPIC_API_KEY": "key",
            }
        )

        self.assertEqual(openai_provider.name, "openai")
        self.assertEqual(openai_provider.model, "model-a")
        self.assertEqual(anthropic_provider.name, "anthropic")
        self.assertEqual(anthropic_provider.model, "model-b")

    def test_ollama_provider_loads_without_api_key(self):
        provider = load_provider_from_env(
            {
                "POINTERFLOW_LLM_PROVIDER": "ollama",
                "POINTERFLOW_LLM_MODEL": "qwen3.5",
            }
        )

        self.assertEqual(provider.name, "ollama")
        self.assertEqual(provider.model, "qwen3.5")
        self.assertEqual(provider.base_url, "http://127.0.0.1:11434")

    def test_provider_base_urls_can_be_overridden(self):
        openai_provider = load_provider_from_env(
            {
                "POINTERFLOW_LLM_PROVIDER": "openai",
                "POINTERFLOW_LLM_MODEL": "model-a",
                "OPENAI_API_KEY": "key",
                "OPENAI_BASE_URL": "http://127.0.0.1:8080/v1/chat/completions",
            }
        )
        anthropic_provider = load_provider_from_env(
            {
                "POINTERFLOW_LLM_PROVIDER": "anthropic",
                "POINTERFLOW_LLM_MODEL": "model-b",
                "ANTHROPIC_API_KEY": "key",
                "ANTHROPIC_BASE_URL": "http://127.0.0.1:8081/v1/messages",
            }
        )

        self.assertEqual(openai_provider.base_url, "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(anthropic_provider.base_url, "http://127.0.0.1:8081/v1/messages")

    def test_ollama_base_url_can_be_overridden(self):
        provider = load_provider_from_env(
            {
                "POINTERFLOW_LLM_PROVIDER": "ollama",
                "POINTERFLOW_LLM_MODEL": "qwen3.5",
                "OLLAMA_BASE_URL": "http://localhost:11435/",
            }
        )

        self.assertEqual(provider.base_url, "http://localhost:11435/")
        self.assertEqual(_ollama_chat_url(provider.base_url), "http://localhost:11435/api/chat")
        self.assertEqual(
            _ollama_chat_url("http://localhost:11435/api/chat"),
            "http://localhost:11435/api/chat",
        )

    def test_missing_provider_specific_api_key_is_clear(self):
        with self.assertRaises(ProviderNotConfiguredError) as context:
            load_provider_from_env(
                {
                    "POINTERFLOW_LLM_PROVIDER": "anthropic",
                    "POINTERFLOW_LLM_MODEL": "model-b",
                }
            )

        self.assertIn("ANTHROPIC_API_KEY", str(context.exception))

    def test_command_provider_loads_without_real_api_key(self):
        provider = load_provider_from_env(
            {
                "POINTERFLOW_LLM_PROVIDER": "command",
                "POINTERFLOW_LLM_MODEL": "local-model",
                "POINTERFLOW_LLM_COMMAND": '"/tmp/planner command" --mode "json output"',
            }
        )

        self.assertEqual(provider.name, "command")
        self.assertEqual(provider.model, "local-model")
        self.assertEqual(provider.command, ["/tmp/planner command", "--mode", "json output"])

    def test_command_provider_reports_unparseable_command(self):
        with self.assertRaises(ProviderNotConfiguredError) as context:
            load_provider_from_env(
                {
                    "POINTERFLOW_LLM_PROVIDER": "command",
                    "POINTERFLOW_LLM_MODEL": "local-model",
                    "POINTERFLOW_LLM_COMMAND": '"unterminated',
                }
            )

        self.assertIn("POINTERFLOW_LLM_COMMAND", str(context.exception))

    def test_ollama_provider_posts_native_json_chat_request(self):
        provider = OllamaChatProvider(model="qwen3.5")
        prompt = PlannerPrompt(system="system", user="user", model="qwen3.5")

        with mock.patch(
            "pointerflow.llm._post_json",
            return_value={"message": {"content": '{"type": "done", "success": true, "reason": "ok"}'}},
        ) as post_json:
            response = provider.complete(prompt, timeout=2)

        self.assertEqual(response.provider, "ollama")
        self.assertEqual(response.content, '{"type": "done", "success": true, "reason": "ok"}')
        url, payload = post_json.call_args.args
        self.assertEqual(url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(payload["model"], "qwen3.5")
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["format"], "json")
        self.assertFalse(payload["think"])
        self.assertEqual(payload["options"]["temperature"], 0)
        self.assertEqual(payload["options"]["num_predict"], 256)

    def test_ollama_provider_requires_message_content(self):
        provider = OllamaChatProvider(model="qwen3.5")
        prompt = PlannerPrompt(system="system", user="user", model="qwen3.5")

        with mock.patch("pointerflow.llm._post_json", return_value={"message": {}}):
            with self.assertRaises(PlannerResponseError) as context:
                provider.complete(prompt, timeout=2)

        self.assertIn("Ollama response", str(context.exception))

    def test_http_provider_errors_include_status_and_body(self):
        error = urllib.error.HTTPError(
            "https://api.example.test",
            401,
            "Unauthorized",
            hdrs={},
            fp=BytesIO(b'{"error":"bad key"}'),
        )

        with mock.patch("pointerflow.llm.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(PlannerError) as context:
                _post_json("https://api.example.test", {}, timeout=1, headers={})

        self.assertIn("status 401", str(context.exception))
        self.assertIn("bad key", str(context.exception))

    def test_url_provider_errors_are_wrapped(self):
        error = urllib.error.URLError("network down")

        with mock.patch("pointerflow.llm.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(PlannerError) as context:
                _post_json("https://api.example.test", {}, timeout=1, headers={})

        self.assertIn("network down", str(context.exception))


if __name__ == "__main__":
    unittest.main()

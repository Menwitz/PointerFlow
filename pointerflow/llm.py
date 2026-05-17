"""Provider-neutral LLM planner adapter for PointerFlow autonomy."""

from __future__ import annotations

import json
import os
import shlex
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, Sequence

from pointerflow.actions import ActionValidationError, ValidatedAction, action_schema_catalog, validate_action

DEFAULT_PLANNER_TIMEOUT_SECONDS = 30.0
MAX_PROVIDER_ERROR_BODY_LENGTH = 500
OPENAI_CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"
ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
OLLAMA_DEFAULT_BASE_URL = "http://127.0.0.1:11434"

PLANNER_SYSTEM_PROMPT = (
    "You are the PointerFlow macOS navigation planner. Return exactly one JSON "
    "object representing the next validated action. The object must include a "
    "top-level string field named type and every field listed as required for "
    "that action type. Do not include prose, Markdown, code fences, wrapper "
    "objects, or multiple actions. If you choose type done, include boolean "
    "success and non-empty string reason."
)

PLANNER_OUTPUT_RULES = (
    "Return one bare JSON object only.",
    "Do not wrap the action in an action, response, message, or tool_calls field.",
    "Use exactly one type from allowed_actions.",
    "Copy every field listed in the selected action schema's required list.",
    'For done, use {"type":"done","success":true,"reason":"short reason"} or success false with a reason.',
    "Use only fields listed by the selected schema as required or optional.",
)


class PlannerError(RuntimeError):
    """Base class for LLM planner failures."""


class ProviderNotConfiguredError(PlannerError):
    """Raised when environment variables do not describe a usable provider."""


class PlannerTimeoutError(PlannerError):
    """Raised when a provider call exceeds the configured timeout."""


class PlannerResponseError(PlannerError):
    """Raised when the model response is not one valid action JSON object."""

    def __init__(self, message: str, *, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


class PlannerProvider(Protocol):
    """Provider adapter protocol used by the future agent loop."""

    name: str
    model: str

    def complete(self, prompt: "PlannerPrompt", timeout: float) -> "PlannerResponse":
        """Return raw model text for one planner prompt."""


@dataclass(frozen=True)
class PlannerPrompt:
    """Prompt payload passed to any provider implementation."""

    system: str
    user: str
    model: str


@dataclass(frozen=True)
class PlannerRequest:
    """Structured planner input assembled by the agent loop."""

    task: str
    observation: Mapping[str, Any]
    memory_hits: Sequence[Mapping[str, Any]] = ()
    history: Sequence[Mapping[str, Any]] = ()
    last_error: str | None = None


@dataclass(frozen=True)
class PlannerResponse:
    """Raw provider response before strict action parsing."""

    content: str
    provider: str
    model: str
    raw: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class PlannerDecision:
    """Validated planner decision ready for action execution."""

    action: ValidatedAction
    prompt: PlannerPrompt
    response: PlannerResponse

    def as_dict(self) -> dict[str, Any]:
        return {
            "action": self.action.as_dict(),
            "provider": self.response.provider,
            "model": self.response.model,
        }


@dataclass
class LLMPlanner:
    """Planner facade that builds prompts and validates provider output."""

    provider: PlannerProvider
    timeout: float = DEFAULT_PLANNER_TIMEOUT_SECONDS

    def plan(self, request: PlannerRequest) -> PlannerDecision:
        prompt = build_planner_prompt(request, model=self.provider.model)
        try:
            response = self.provider.complete(prompt, timeout=self.timeout)
        except TimeoutError as error:
            raise PlannerTimeoutError("planner model call timed out") from error
        except socket.timeout as error:
            raise PlannerTimeoutError("planner model call timed out") from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, socket.timeout):
                raise PlannerTimeoutError("planner model call timed out") from error
            raise

        action = parse_planner_action(response.content)
        return PlannerDecision(action=action, prompt=prompt, response=response)


@dataclass
class FakePlannerProvider:
    """Deterministic provider for tests and non-live agent fixtures."""

    responses: list[str]
    model: str = "fake-model"
    name: str = "fake"
    calls: list[PlannerPrompt] = field(default_factory=list)

    def complete(self, prompt: PlannerPrompt, timeout: float) -> PlannerResponse:
        del timeout
        self.calls.append(prompt)
        if not self.responses:
            raise PlannerResponseError("fake provider has no queued responses", retryable=False)
        return PlannerResponse(
            content=self.responses.pop(0),
            provider=self.name,
            model=self.model,
        )


@dataclass(frozen=True)
class OpenAIChatProvider:
    """Minimal OpenAI-compatible chat completions adapter using stdlib HTTP."""

    api_key: str
    model: str
    base_url: str = OPENAI_CHAT_COMPLETIONS_URL
    name: str = "openai"

    def complete(self, prompt: PlannerPrompt, timeout: float) -> PlannerResponse:
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": prompt.system},
                {"role": "user", "content": prompt.user},
            ],
        }
        response = _post_json(
            self.base_url,
            payload,
            timeout=timeout,
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        try:
            content = response["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise PlannerResponseError("OpenAI response did not include message content") from error
        return PlannerResponse(content=content, provider=self.name, model=self.model, raw=response)


@dataclass(frozen=True)
class AnthropicMessagesProvider:
    """Minimal Anthropic messages adapter using stdlib HTTP."""

    api_key: str
    model: str
    base_url: str = ANTHROPIC_MESSAGES_URL
    name: str = "anthropic"

    def complete(self, prompt: PlannerPrompt, timeout: float) -> PlannerResponse:
        payload = {
            "model": self.model,
            "max_tokens": 1024,
            "system": prompt.system,
            "messages": [{"role": "user", "content": prompt.user}],
        }
        response = _post_json(
            self.base_url,
            payload,
            timeout=timeout,
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        try:
            content = "".join(
                block.get("text", "")
                for block in response["content"]
                if block.get("type") == "text"
            )
        except (KeyError, TypeError) as error:
            raise PlannerResponseError("Anthropic response did not include text content") from error
        return PlannerResponse(content=content, provider=self.name, model=self.model, raw=response)


@dataclass(frozen=True)
class OllamaChatProvider:
    """Local Ollama chat adapter using the native `/api/chat` endpoint."""

    model: str
    base_url: str = OLLAMA_DEFAULT_BASE_URL
    name: str = "ollama"

    def complete(self, prompt: PlannerPrompt, timeout: float) -> PlannerResponse:
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "think": False,
            "options": {"temperature": 0, "num_predict": 256},
            "messages": [
                {"role": "system", "content": prompt.system},
                {"role": "user", "content": prompt.user},
            ],
        }
        response = _post_json(
            _ollama_chat_url(self.base_url),
            payload,
            timeout=timeout,
            headers={},
        )
        try:
            content = response["message"]["content"]
        except (KeyError, TypeError) as error:
            raise PlannerResponseError("Ollama response did not include message content") from error
        return PlannerResponse(content=content, provider=self.name, model=self.model, raw=response)


@dataclass(frozen=True)
class CommandPlannerProvider:
    """Local command adapter for custom providers without adding SDK dependencies."""

    command: Sequence[str]
    model: str
    name: str = "command"

    def complete(self, prompt: PlannerPrompt, timeout: float) -> PlannerResponse:
        import subprocess

        try:
            completed = subprocess.run(
                list(self.command),
                input=json.dumps({"system": prompt.system, "user": prompt.user, "model": prompt.model}),
                capture_output=True,
                check=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as error:
            raise PlannerTimeoutError("planner command timed out") from error
        except (OSError, subprocess.CalledProcessError) as error:
            raise PlannerError("planner command failed") from error
        return PlannerResponse(content=completed.stdout.strip(), provider=self.name, model=self.model)


def load_provider_from_env(env: Mapping[str, str] | None = None) -> PlannerProvider:
    values = env or os.environ
    provider_name = values.get("POINTERFLOW_LLM_PROVIDER", "").strip().lower()
    model = values.get("POINTERFLOW_LLM_MODEL", "").strip()

    if provider_name == "":
        raise ProviderNotConfiguredError("set POINTERFLOW_LLM_PROVIDER to openai, anthropic, ollama, command, or fake")
    if model == "":
        raise ProviderNotConfiguredError("set POINTERFLOW_LLM_MODEL for the configured planner provider")

    if provider_name == "fake":
        return FakePlannerProvider(responses=[], model=model)
    if provider_name == "openai":
        api_key = values.get("OPENAI_API_KEY", "").strip()
        if api_key == "":
            raise ProviderNotConfiguredError("set OPENAI_API_KEY for POINTERFLOW_LLM_PROVIDER=openai")
        base_url = values.get("OPENAI_BASE_URL", OPENAI_CHAT_COMPLETIONS_URL).strip() or OPENAI_CHAT_COMPLETIONS_URL
        return OpenAIChatProvider(api_key=api_key, model=model, base_url=base_url)
    if provider_name == "anthropic":
        api_key = values.get("ANTHROPIC_API_KEY", "").strip()
        if api_key == "":
            raise ProviderNotConfiguredError("set ANTHROPIC_API_KEY for POINTERFLOW_LLM_PROVIDER=anthropic")
        base_url = values.get("ANTHROPIC_BASE_URL", ANTHROPIC_MESSAGES_URL).strip() or ANTHROPIC_MESSAGES_URL
        return AnthropicMessagesProvider(api_key=api_key, model=model, base_url=base_url)
    if provider_name == "ollama":
        base_url = values.get("OLLAMA_BASE_URL", OLLAMA_DEFAULT_BASE_URL).strip() or OLLAMA_DEFAULT_BASE_URL
        return OllamaChatProvider(model=model, base_url=base_url)
    if provider_name == "command":
        command = values.get("POINTERFLOW_LLM_COMMAND", "").strip()
        if command == "":
            raise ProviderNotConfiguredError("set POINTERFLOW_LLM_COMMAND for POINTERFLOW_LLM_PROVIDER=command")
        try:
            argv = shlex.split(command)
        except ValueError as error:
            raise ProviderNotConfiguredError("POINTERFLOW_LLM_COMMAND could not be parsed as shell-style argv") from error
        if not argv:
            raise ProviderNotConfiguredError("set POINTERFLOW_LLM_COMMAND for POINTERFLOW_LLM_PROVIDER=command")
        return CommandPlannerProvider(command=argv, model=model)

    raise ProviderNotConfiguredError(f"unsupported POINTERFLOW_LLM_PROVIDER {provider_name!r}")


def _ollama_chat_url(base_url: str) -> str:
    normalized = base_url.rstrip("/")
    if normalized.endswith("/api/chat"):
        return normalized
    return f"{normalized}/api/chat"


def build_planner_prompt(request: PlannerRequest, *, model: str) -> PlannerPrompt:
    payload = {
        "task": request.task,
        "observation": request.observation,
        "memory_hits": list(request.memory_hits),
        "history": list(request.history),
        "last_error": request.last_error,
        "allowed_actions": action_schema_catalog(),
        "output_rules": list(PLANNER_OUTPUT_RULES),
        "output_contract": "Return exactly one JSON object with top-level field type and all required fields for that action.",
    }
    return PlannerPrompt(
        system=PLANNER_SYSTEM_PROMPT,
        user=json.dumps(payload, indent=2, sort_keys=True),
        model=model,
    )


def parse_planner_action(content: str) -> ValidatedAction:
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as error:
        raise PlannerResponseError("planner response must be one JSON object") from error

    if not isinstance(payload, dict):
        raise PlannerResponseError("planner response must be one JSON object")
    try:
        return validate_action(payload)
    except ActionValidationError as error:
        raise PlannerResponseError(f"planner response failed action validation: {error}") from error


def _post_json(
    url: str,
    payload: Mapping[str, Any],
    *,
    timeout: float,
    headers: Mapping[str, str],
) -> Mapping[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            **dict(headers),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = _read_http_error_body(error)
        detail = f": {body}" if body else ""
        raise PlannerError(f"planner HTTP request failed with status {error.code}{detail}") from error
    except urllib.error.URLError as error:
        if isinstance(error.reason, socket.timeout):
            raise PlannerTimeoutError("planner model call timed out") from error
        raise PlannerError(f"planner HTTP request failed: {error.reason}") from error
    except TimeoutError as error:
        raise PlannerTimeoutError("planner model call timed out") from error
    except socket.timeout as error:
        raise PlannerTimeoutError("planner model call timed out") from error


def _read_http_error_body(error: urllib.error.HTTPError) -> str:
    try:
        body = error.read().decode("utf-8", errors="replace").strip()
    except Exception:
        return ""
    if len(body) > MAX_PROVIDER_ERROR_BODY_LENGTH:
        return body[:MAX_PROVIDER_ERROR_BODY_LENGTH] + "...[truncated]"
    return body

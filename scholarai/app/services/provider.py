"""Small provider facade for server-side AI integrations."""
import requests

from app.services.errors import IntegrationError


def provider_status(config):
    provider = str(config.get("AI_PROVIDER", "gemini")).lower()
    if provider == "gemini":
        configured = bool(config.get("GEMINI_API_KEY"))
        model = config.get("GEMINI_MODEL")
    elif provider == "claude":
        configured = bool(config.get("ANTHROPIC_API_KEY") and config.get("CLAUDE_MODEL"))
        model = config.get("CLAUDE_MODEL")
    elif provider == "hybrid":
        configured = bool(config.get("GEMINI_API_KEY") and config.get("ANTHROPIC_API_KEY") and config.get("CLAUDE_MODEL"))
        model = f'{config.get("GEMINI_MODEL")} + {config.get("CLAUDE_MODEL")}'
    elif provider == "openai-compatible":
        configured = bool(config.get("OPENAI_COMPATIBLE_API_KEY") and config.get("OPENAI_COMPATIBLE_BASE_URL"))
        model = config.get("OPENAI_COMPATIBLE_MODEL")
    elif provider == "ollama":
        configured = bool(config.get("OLLAMA_MODEL"))
        model = config.get("OLLAMA_MODEL")
    else:
        configured = False
        model = ""
    return {"provider": provider, "configured": configured, "model": model or "default"}


def check_provider(config):
    status = provider_status(config)
    if not status["configured"]:
        return status | {"available": False, "error": "Provider is not configured."}
    if status["provider"] == "ollama":
        try:
            response = requests.get(
                f"{config.get('OLLAMA_BASE_URL', 'http://127.0.0.1:11434')}/api/tags",
                timeout=5,
            )
            return status | {"available": response.ok}
        except requests.exceptions.RequestException:
            return status | {"available": False, "error": "Could not reach the local Ollama server."}
    return status | {"available": True, "error": ""}

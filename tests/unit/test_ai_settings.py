"""AI endpoint resolution tests; no model server or network is required."""
import pytest

from config.settings import resolve_ai_base_url
from mailpilot.ai.providers.ollama import _assert_localhost


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        ("http://localhost:11434", "http://host.docker.internal:11434"),
        ("http://127.0.0.1:1234/v1", "http://host.docker.internal:1234/v1"),
        ("http://[::1]:8080/v1?x=1", "http://host.docker.internal:8080/v1?x=1"),
    ],
)
def test_docker_loopback_urls_route_to_host(configured, expected):
    assert resolve_ai_base_url(configured, in_docker=True) == expected


def test_native_install_preserves_loopback_url():
    configured = "http://localhost:11434"
    assert resolve_ai_base_url(configured, in_docker=False) == configured


@pytest.mark.parametrize(
    "configured",
    [
        "http://ollama:11434",
        "http://host.docker.internal:11434",
        "https://api.example.com/v1",
    ],
)
def test_docker_preserves_service_and_remote_urls(configured):
    assert resolve_ai_base_url(configured, in_docker=True) == configured


def test_invalid_url_is_left_for_provider_validation():
    configured = "http://[invalid"
    assert resolve_ai_base_url(configured, in_docker=True) == configured


def test_host_gateway_is_allowed_for_native_ollama():
    _assert_localhost("http://host.docker.internal:11434")


def test_remote_native_ollama_is_still_blocked():
    with pytest.raises(ValueError, match="must be local only"):
        _assert_localhost("http://192.168.1.20:11434")

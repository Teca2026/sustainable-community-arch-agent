"""Unit tests for PII redaction (regex + mocked Cloud DLP) and Secret Manager loading."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from eco_arch_agent.security.pii_redactor import PIIRedactor
from eco_arch_agent.security.secrets import SecretConfigurationError, SecretProvider


def test_pii_redactor_scrubs_contact_info_addresses_and_tokens() -> None:
    redactor = PIIRedactor()
    synthetic_token = "AIza" + "SyntheticUnitTestToken987654321"
    raw = (
        "Client Name: Elena Vance requested a quote for 742 Evergreen Terrace Avenue. "
        "Email elena.vance@example.org, phone (555) 234-5678, SSN 123-45-6789, "
        f"key {synthetic_token}."
    )
    result = redactor.redact_text(raw)
    assert result.had_pii is True
    assert "elena.vance@example.org" not in result.redacted_text
    assert "234-5678" not in result.redacted_text
    assert "123-45-6789" not in result.redacted_text
    assert "742 Evergreen Terrace Avenue" not in result.redacted_text
    assert synthetic_token not in result.redacted_text
    assert "[REDACTED_EMAIL]" in result.redacted_text
    assert "[REDACTED_API_KEY]" in result.redacted_text


def test_pii_redactor_supports_cloud_dlp_client_when_enabled() -> None:
    class _FakeDlpClient:
        def deidentify_content(self, request):
            value = request["item"]["value"].replace("Secret Person", "[PERSON_NAME]")
            summary = SimpleNamespace(
                info_type=SimpleNamespace(name="PERSON_NAME"),
                results=[SimpleNamespace(count=1)],
            )
            return SimpleNamespace(
                item=SimpleNamespace(value=value),
                overview=SimpleNamespace(transformation_summaries=[summary]),
            )

    redactor = PIIRedactor(
        gcp_project_id="demo-project",
        use_cloud_dlp=True,
        dlp_client=_FakeDlpClient(),
    )
    res = redactor.redact_text("Contact Secret Person at test@example.com")
    assert res.engine == "cloud_dlp+regex"
    assert "[PERSON_NAME]" in res.redacted_text
    assert "[REDACTED_EMAIL]" in res.redacted_text


def test_secret_provider_reads_env_and_rejects_placeholders(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "your-gemini-api-key-here")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "FALSE")

    provider = SecretProvider(use_secret_manager=False)
    with pytest.raises(SecretConfigurationError):
        provider.ensure_gemini_api_key()

    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-local-dev-key-value")
    assert provider.ensure_gemini_api_key() == "synthetic-local-dev-key-value"


def test_secret_provider_reads_mocked_gcp_secret_manager() -> None:
    class _FakeSecretManagerClient:
        def access_secret_version(self, request):
            assert request["name"] == "projects/demo-gcp-proj/secrets/gemini-api-key/versions/latest"
            return SimpleNamespace(
                payload=SimpleNamespace(data=b"synthetic-sm-secret-value")
            )

    provider = SecretProvider(
        gcp_project_id="demo-gcp-proj",
        use_secret_manager=True,
        sm_client=_FakeSecretManagerClient(),
    )
    secret = provider.get_secret("GEMINI_API_KEY", secret_id="gemini-api-key")
    assert secret == "synthetic-sm-secret-value"

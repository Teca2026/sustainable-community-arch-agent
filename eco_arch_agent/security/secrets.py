"""Secure secret loading backed by Google Cloud Secret Manager with local env fallback.

Never hardcodes API keys or credentials. In Google Cloud deployments, secrets are
retrieved from Secret Manager using Application Default Credentials (ADC). For local
development with an AI Studio Gemini API key, secrets are read from environment
variables (loaded from an untracked `.env` file).
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any


class SecretConfigurationError(RuntimeError):
    """Raised when a required secret is missing or still set to a placeholder."""


_PLACEHOLDER_PREFIXES = ("your-", "replace-with-", "changeme", "dummy-placeholder")


class SecretProvider:
    """Retrieves secrets securely from Google Cloud Secret Manager or environment vars."""

    def __init__(
        self,
        *,
        gcp_project_id: str | None = None,
        use_secret_manager: bool = False,
        sm_client: Any | None = None,
    ) -> None:
        self.gcp_project_id = gcp_project_id
        self.use_secret_manager = use_secret_manager
        self._sm_client = sm_client

    def _get_secret_manager_client(self) -> Any:
        if self._sm_client is None:
            from google.cloud import secretmanager  # type: ignore[import-untyped]

            self._sm_client = secretmanager.SecretManagerServiceClient()
        return self._sm_client

    def _fetch_from_secret_manager(self, secret_id: str, version: str = "latest") -> str:
        if not self.gcp_project_id:
            raise SecretConfigurationError(
                "GCP_PROJECT_ID must be set when ECO_ARCH_USE_SECRET_MANAGER=true."
            )
        client = self._get_secret_manager_client()
        resource_name = (
            f"projects/{self.gcp_project_id}/secrets/{secret_id}/versions/{version}"
        )
        response = client.access_secret_version(request={"name": resource_name})
        return response.payload.data.decode("utf-8").strip()

    @staticmethod
    def _is_placeholder(value: str) -> bool:
        lowered = value.strip().lower()
        return not lowered or any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)

    def get_secret(
        self,
        env_var: str,
        *,
        secret_id: str | None = None,
        fallback_env_vars: tuple[str, ...] = (),
        required: bool = True,
    ) -> str | None:
        """Fetch a secret from Secret Manager (when enabled) or environment variables.

        Args:
            env_var: Primary environment variable name (e.g., ``GEMINI_API_KEY``).
            secret_id: Secret Manager secret ID (defaults to lower-kebab ``env_var``).
            fallback_env_vars: Alternate environment variable names checked locally.
            required: If True, raises ``SecretConfigurationError`` when unavailable.
        """
        if self.use_secret_manager and self.gcp_project_id:
            resolved_secret_id = secret_id or env_var.lower().replace("_", "-")
            value = self._fetch_from_secret_manager(resolved_secret_id)
            if not self._is_placeholder(value):
                return value

        for candidate in (env_var, *fallback_env_vars):
            env_value = os.getenv(candidate, "").strip()
            if env_value and not self._is_placeholder(env_value):
                return env_value

        if required:
            raise SecretConfigurationError(
                f"Required secret '{env_var}' is not configured. "
                "Set it in your local untracked .env file or enable Google Cloud Secret Manager."
            )
        return None

    def ensure_gemini_api_key(self) -> str | None:
        """Ensure ``GEMINI_API_KEY`` is injected into the process environment for ADK/GenAI.

        Returns None when Vertex AI mode (`GOOGLE_GENAI_USE_VERTEXAI=TRUE`) is active,
        since Vertex AI authenticates via IAM/ADC rather than an API key.
        """
        if os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "FALSE").strip().upper() == "TRUE":
            return None

        api_key = self.get_secret(
            "GEMINI_API_KEY",
            secret_id="gemini-api-key",
            fallback_env_vars=("GOOGLE_API_KEY",),
            required=True,
        )
        if api_key:
            os.environ["GEMINI_API_KEY"] = api_key
        return api_key


@lru_cache(maxsize=4)
def get_secret_provider(
    gcp_project_id: str | None = None,
    use_secret_manager: bool = False,
) -> SecretProvider:
    """Return a cached SecretProvider instance."""
    return SecretProvider(
        gcp_project_id=gcp_project_id,
        use_secret_manager=use_secret_manager,
    )

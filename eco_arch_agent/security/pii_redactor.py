"""Active PII scrubbing for logging, tool payloads, and persistent memory pipelines.

Supports Google Cloud Sensitive Data Protection (Cloud DLP) when configured in a
Google Cloud environment, and always enforces a deterministic local regex redactor
so PII is scrubbed even during offline local execution and CI tests.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RedactionResult:
    """Structured result of scrubbing a text payload for PII/secrets."""

    redacted_text: str
    redactions_applied: dict[str, int] = field(default_factory=dict)
    engine: str = "regex"

    @property
    def had_pii(self) -> bool:
        """Return True if at least one sensitive entity was scrubbed."""
        return sum(self.redactions_applied.values()) > 0


# Ordered from most specific to most general to avoid partial replacements.
_PII_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "API_KEY",
        re.compile(
            r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,})\b"
        ),
        "[REDACTED_API_KEY]",
    ),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "SSN",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
    ),
    (
        "PHONE",
        re.compile(
            r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}(?!\w)"
        ),
        "[REDACTED_PHONE]",
    ),
    (
        "CREDIT_CARD",
        re.compile(r"\b(?:\d{4}[\s-]?){3}\d{4}\b"),
        "[REDACTED_CARD]",
    ),
    (
        "STREET_ADDRESS",
        re.compile(
            r"\b\d{1,5}\s+[A-Z][a-zA-Z0-9.\s]{1,35}\s+"
            r"(?:Street|St\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|Road|Rd\.?|Lane|Ln\.?|Drive|Dr\.?|Way|Court|Ct\.?)\b"
        ),
        "[REDACTED_ADDRESS]",
    ),
    (
        "CLIENT_NAME",
        re.compile(
            r"(?i)(client\s+name|contact\s+name|owner\s+name|architect\s+name)\s*[:=]\s*"
            r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})"
        ),
        r"\1: [REDACTED_PERSON_NAME]",
    ),
)

_DLP_INFO_TYPES: tuple[str, ...] = (
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "PERSON_NAME",
    "STREET_ADDRESS",
    "US_SOCIAL_SECURITY_NUMBER",
    "CREDIT_CARD_NUMBER",
)


class PIIRedactor:
    """Scrubs PII and credentials before text reaches logs, traces, or memory stores."""

    def __init__(
        self,
        *,
        gcp_project_id: str | None = None,
        use_cloud_dlp: bool = False,
        dlp_client: Any | None = None,
    ) -> None:
        self.gcp_project_id = gcp_project_id
        self.use_cloud_dlp = use_cloud_dlp
        self._dlp_client = dlp_client

    def _get_dlp_client(self) -> Any:
        if self._dlp_client is None:
            from google.cloud import dlp_v2  # type: ignore[import-untyped]

            self._dlp_client = dlp_v2.DlpServiceClient()
        return self._dlp_client

    def _redact_with_cloud_dlp(self, text: str) -> RedactionResult | None:
        if not (self.use_cloud_dlp and self.gcp_project_id):
            return None
        try:
            client = self._get_dlp_client()
            parent = f"projects/{self.gcp_project_id}/locations/global"
            inspect_config = {
                "info_types": [{"name": info_type} for info_type in _DLP_INFO_TYPES]
            }
            deidentify_config = {
                "info_type_transformations": {
                    "transformations": [
                        {
                            "primitive_transformation": {
                                "replace_with_info_type_config": {}
                            }
                        }
                    ]
                }
            }
            response = client.deidentify_content(
                request={
                    "parent": parent,
                    "deidentify_config": deidentify_config,
                    "inspect_config": inspect_config,
                    "item": {"value": text},
                }
            )
            redacted = response.item.value
            counts: dict[str, int] = {}
            for summary in getattr(response.overview, "transformation_summaries", []):
                info_name = getattr(summary.info_type, "name", "DLP_ENTITY")
                transformed = sum(getattr(r, "count", 0) for r in getattr(summary, "results", []))
                if transformed:
                    counts[info_name] = counts.get(info_name, 0) + transformed
            return RedactionResult(
                redacted_text=redacted,
                redactions_applied=counts,
                engine="cloud_dlp",
            )
        except Exception:
            # Fail safe to local deterministic regex scrubber rather than leaking PII.
            return None

    def redact_text(self, text: str) -> RedactionResult:
        """Scrub PII/credentials from a string using Cloud DLP (if enabled) + regex defense."""
        if not text:
            return RedactionResult(redacted_text=text, redactions_applied={}, engine="regex")

        counts: dict[str, int] = {}
        engine = "regex"
        working = text

        dlp_result = self._redact_with_cloud_dlp(working)
        if dlp_result is not None:
            working = dlp_result.redacted_text
            counts.update(dlp_result.redactions_applied)
            engine = "cloud_dlp+regex"

        # Always run regex second-pass to catch API keys or entities DLP may not cover.
        for label, pattern, replacement in _PII_PATTERNS:
            working, n_subs = pattern.subn(replacement, working)
            if n_subs > 0:
                counts[label] = counts.get(label, 0) + n_subs

        return RedactionResult(
            redacted_text=working,
            redactions_applied=counts,
            engine=engine,
        )

    def redact_value(self, value: Any) -> Any:
        """Recursively scrub strings inside nested dictionaries, lists, and tuples."""
        if isinstance(value, str):
            return self.redact_text(value).redacted_text
        if isinstance(value, dict):
            return {
                k: ("[REDACTED_SECRET_FIELD]" if _is_secret_key(k) else self.redact_value(v))
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [self.redact_value(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.redact_value(item) for item in value)
        return value


def _is_secret_key(key: Any) -> bool:
    lowered = str(key).lower()
    return any(
        token in lowered for token in ("api_key", "secret", "password", "token", "authorization")
    )

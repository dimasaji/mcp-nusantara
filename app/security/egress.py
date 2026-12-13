"""Network egress policy for V1.

Centralizes outbound HTTP access behind an auditable network policy. SOP and
citizen-data paths are local-first; external fallback is disabled by default
and requires separate owner/security approval (Section 10).

The policy is fail-closed: a host is reachable only if explicitly allowed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlsplit


class EgressError(ValueError):
    pass


@dataclass
class EgressPolicy:
    """Allowlist-based egress policy.

    `allowed_hosts` are the only hosts outbound HTTP may contact. Loopback
    (127.0.0.1/::1, localhost) is always permitted for local services
    (Ollama, IndoBERT worker). Everything else is denied unless added to the
    allowlist through an explicit, audited change.
    """

    allowed_hosts: set[str] = field(default_factory=set)
    allow_loopback: bool = True
    external_fallback_enabled: bool = False

    def is_allowed(self, url: str) -> bool:
        """Return True if `url` may be contacted outbound."""
        try:
            parsed = urlsplit(url)
        except ValueError:
            return False
        host = parsed.hostname or ''
        scheme = parsed.scheme.lower()
        if scheme not in ('http', 'https'):
            return False
        if self.allow_loopback and self._is_loopback(host):
            return True
        if host in self.allowed_hosts:
            return True
        # External fallback remains disabled until separately approved.
        return False

    def require_allowed(self, url: str, *, context: str = 'egress') -> None:
        """Raise EgressError if `url` is not allowed."""
        if not self.is_allowed(url):
            raise EgressError(
                f"EGRESS_DENIED: url={url} context={context} "
                f"external_fallback_enabled={self.external_fallback_enabled}"
            )

    @staticmethod
    def _is_loopback(host: str) -> bool:
        return host in ('127.0.0.1', '::1', 'localhost') or host.endswith('.localhost')


# Global process-local policy. External fallback disabled by default.
egress_policy = EgressPolicy()

__all__ = ["EgressError", "EgressPolicy", "egress_policy"]

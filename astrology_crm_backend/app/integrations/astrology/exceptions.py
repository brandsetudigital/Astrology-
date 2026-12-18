"""Domain exceptions for third-party and local astrology provider integrations."""


class AstrologyProviderError(Exception):
    """Base error raised by any astrology provider integration."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable


class ProviderAuthenticationError(AstrologyProviderError):
    """Raised when provider API credentials are missing or rejected."""


class ProviderUnsupportedError(AstrologyProviderError):
    """Raised when a provider does not support the requested capability."""


class ProviderRateLimitError(AstrologyProviderError):
    """Raised when provider rate limit or quota is exceeded."""


class ProviderUnavailableError(AstrologyProviderError):
    """Raised when a provider is disabled, unreachable, or returns 5xx."""

class AIServiceError(Exception):
    """Base exception for AI generation errors."""
    def __init__(self, message: str, status_code: int = 500, setup_needed: bool = False):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.setup_needed = setup_needed


class AIConfigurationError(AIServiceError):
    """Raised when the required API key is missing or invalid."""
    def __init__(self, message: str, provider: str, env_var: str):
        super().__init__(message, status_code=503, setup_needed=True)
        self.provider = provider
        self.env_var = env_var


class AIRateLimitError(AIServiceError):
    """Raised when upstream LLM provider returns a 429 rate limit error."""
    def __init__(self, message: str):
        super().__init__(message, status_code=429)


class AITimeoutError(AIServiceError):
    """Raised when LLM request times out."""
    def __init__(self, message: str):
        super().__init__(message, status_code=504)

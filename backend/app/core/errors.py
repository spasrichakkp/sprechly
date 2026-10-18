"""Domain errors raised by services; ``app.main`` maps them to HTTP responses.

Services stay free of HTTP: they raise one of these, and the handler answers with the
same ``{"detail": message}`` body and status code an ``HTTPException`` would.
"""


class DomainError(Exception):
    status_code = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class InvalidInputError(DomainError):
    status_code = 422


class UnauthorizedError(DomainError):
    status_code = 401


class ForbiddenError(DomainError):
    status_code = 403


class TooManyAttemptsError(DomainError):
    status_code = 429


class ServiceUnavailableError(DomainError):
    status_code = 503

"""One error type for everything the API reports to the user as 422 {code, message}."""
from __future__ import annotations


class AppError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

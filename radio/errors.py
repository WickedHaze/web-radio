"""Application errors that map cleanly to HTTP responses."""
from __future__ import annotations


class RadioError(Exception):
    status_code = 400
    code = "radio_error"

    def __init__(self, message, *, status_code=None, code=None, details=None):
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        self.message = str(message)
        self.details = details or {}

    def to_dict(self):
        return {"error": self.code, "message": self.message, "details": self.details}


class InvalidURL(RadioError):
    status_code = 400
    code = "invalid_url"


class ExtractionFailed(RadioError):
    status_code = 502
    code = "extraction_failed"


class UnsupportedURL(ExtractionFailed):
    code = "unsupported_url"


class PrivateOrUnavailable(ExtractionFailed):
    status_code = 403
    code = "private_or_unavailable"


class TrackNotFound(RadioError):
    status_code = 404
    code = "track_not_found"


class NoStream(RadioError):
    status_code = 502
    code = "no_stream"

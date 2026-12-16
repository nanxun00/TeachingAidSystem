"""Document processing errors shared by parsers and orchestration."""

from typing import Literal

from app.core.exceptions import ValidationError

type ProcessingErrorCode = Literal[
    "EMPTY_DOCUMENT",
    "ENCRYPTED_DOCUMENT",
    "INVALID_ENCODING",
    "LEGACY_FORMAT_REQUIRES_CONVERSION",
    "MIME_EXTENSION_MISMATCH",
    "PARSE_FAILED",
    "UNSUPPORTED_MEDIA_TYPE",
]


class DocumentProcessingError(ValueError):
    """A document cannot be converted into contract-compliant chunks."""

    def __init__(self, code: ProcessingErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code


def public_document_error(
    error: DocumentProcessingError,
) -> ValidationError:
    """Map invalid teaching-document input to the public service error."""

    return ValidationError(str(error))

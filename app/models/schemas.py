from pydantic import BaseModel, Field
from typing import Any, Optional
from datetime import datetime


class ExtractionRequest(BaseModel):
    prompt: str = Field(
        ...,
        description="Instruction for the AI on what information to extract from the PDF",
        example="Extract: invoice number, date, total amount, and vendor name. Return as JSON.",
    )
    save_result: bool = Field(
        default=True,
        description="Whether to persist the result to the storage directory",
    )


class ExtractionResult(BaseModel):
    id: str = Field(..., description="Unique identifier for this extraction")
    filename: str = Field(..., description="Original PDF filename")
    prompt: str = Field(..., description="Prompt used for extraction")
    extracted_data: Any = Field(..., description="Data extracted by the AI")
    pages_processed: int = Field(..., description="Number of PDF pages processed")
    timestamp: datetime = Field(..., description="When the extraction was performed")
    saved_to: Optional[str] = Field(
        default=None, description="Path where the result was saved (if applicable)"
    )


class ErrorResponse(BaseModel):
    detail: str
    error_type: str

from pydantic import BaseModel, Field
from typing import Any, Optional
from datetime import datetime


# ---------------------------------------------------------------------------
# Output Format Templates
# ---------------------------------------------------------------------------

class FormatField(BaseModel):
    description: str = Field(
        ...,
        description="What to extract for this field",
        example="Total amount including taxes, as a number",
    )
    type: str = Field(
        default="string",
        description="Expected data type hint: string | number | boolean | date | array | object",
        example="number",
    )


class OutputFormat(BaseModel):
    name: str = Field(..., description="Unique format identifier (slug)", example="factura_powerautomate")
    description: str = Field(default="", description="Human-readable description of the format")
    fields: dict[str, FormatField] = Field(
        ...,
        description="Map of output-field-name → extraction instructions",
        example={
            "InvoiceNumber": {"description": "Invoice number", "type": "string"},
            "TotalAmount": {"description": "Total amount with taxes", "type": "number"},
        },
    )
    created_at: Optional[datetime] = Field(default=None)
    updated_at: Optional[datetime] = Field(default=None)


class OutputFormatCreate(BaseModel):
    description: str = Field(default="")
    fields: dict[str, FormatField] = Field(...)


class OutputFormatUpdate(BaseModel):
    description: Optional[str] = None
    fields: Optional[dict[str, FormatField]] = None


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

class ExtractionResult(BaseModel):
    id: str = Field(..., description="Unique identifier for this extraction")
    filename: str = Field(..., description="Original PDF filename")
    format_name: Optional[str] = Field(default=None, description="Named format used (if any)")
    prompt_used: str = Field(..., description="Full prompt sent to the AI")
    extracted_data: Any = Field(..., description="Data extracted by the AI")
    pages_processed: int = Field(..., description="Number of PDF pages processed")
    timestamp: datetime = Field(..., description="When the extraction was performed")
    saved_to: Optional[str] = Field(
        default=None, description="Path where the result was saved (if applicable)"
    )


class Base64ExtractionRequest(BaseModel):
    """
    Request body for the Copilot Studio / Power Automate friendly endpoint.
    The PDF is passed as a Base64-encoded string inside a JSON body,
    avoiding multipart/form-data which those platforms handle poorly.
    """

    pdf_base64: str = Field(
        ...,
        description="PDF file content encoded as Base64",
    )
    filename: str = Field(
        default="document.pdf",
        description="Original filename (used for labelling stored results)",
        example="factura_noviembre.pdf",
    )
    format_name: Optional[str] = Field(
        default=None,
        description="Name of a saved output format. Takes precedence over prompt when provided.",
        example="factura_powerautomate",
    )
    prompt: Optional[str] = Field(
        default=None,
        description="Free-form extraction instruction (used when format_name is not provided).",
        example="Extract invoice number, date, and total amount.",
    )
    save_result: bool = Field(
        default=True,
        description="Whether to persist the result to storage",
    )


class ErrorResponse(BaseModel):
    detail: str
    error_type: str

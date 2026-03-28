import base64
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.models.schemas import Base64ExtractionRequest, ExtractionResult
from app.services.ai_service import extract_with_ai
from app.services.format_service import build_prompt_from_format, get_format
from app.services.pdf_service import extract_text_from_pdf
from app.services.storage_service import get_result, list_results, save_result

router = APIRouter(prefix="/extract", tags=["PDF Extraction"])

MAX_PDF_BYTES = int(__import__("os").getenv("MAX_PDF_SIZE_MB", "20")) * 1024 * 1024


@router.post(
    "/",
    response_model=ExtractionResult,
    summary="Extract information from a PDF using AI",
    response_description="Extracted data as a JSON object shaped by the chosen format",
)
async def extract_from_pdf(
    file: UploadFile = File(..., description="PDF file to process"),
    format_name: Optional[str] = Form(
        default=None,
        description=(
            "Name of a saved output format. "
            "When provided the prompt is built automatically from the format's field definitions. "
            "Use POST /api/v1/formats/{name} to create formats."
        ),
        example="factura_powerautomate",
    ),
    prompt: Optional[str] = Form(
        default=None,
        description=(
            "Free-form extraction instruction. "
            "Required when format_name is not supplied. "
            "When format_name IS supplied this acts as additional instructions appended to the auto-generated prompt."
        ),
        example="Also extract the payment terms if present.",
    ),
    save_result_flag: bool = Form(
        default=True,
        alias="save_result",
        description="Set to false to skip persisting the result to disk",
    ),
):
    # -----------------------------------------------------------------------
    # Resolve prompt
    # -----------------------------------------------------------------------
    resolved_format_name: Optional[str] = None
    resolved_prompt: str

    if format_name:
        fmt = get_format(format_name)
        if fmt is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Output format '{format_name}' not found. Create it first at POST /api/v1/formats/{format_name}",
            )
        resolved_format_name = format_name
        resolved_prompt = build_prompt_from_format(fmt, extra_instructions=prompt or "")
    elif prompt:
        resolved_prompt = prompt
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either 'format_name' (a saved output format) or 'prompt' (free-form instruction).",
        )

    # -----------------------------------------------------------------------
    # Validate & read PDF
    # -----------------------------------------------------------------------
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Only PDF files are accepted.",
            )

    content = await file.read()

    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"PDF exceeds the maximum allowed size of {MAX_PDF_BYTES // (1024 * 1024)} MB.",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        )

    # -----------------------------------------------------------------------
    # Extract text from PDF
    # -----------------------------------------------------------------------
    try:
        pdf_text, page_count = extract_text_from_pdf(content)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not read the PDF: {exc}",
        )

    if not pdf_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No readable text found in the PDF. The file may be scanned/image-only.",
        )

    # -----------------------------------------------------------------------
    # Call AI
    # -----------------------------------------------------------------------
    try:
        extracted_data = extract_with_ai(pdf_text, resolved_prompt)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"AI service error: {exc}")

    # -----------------------------------------------------------------------
    # Build & persist result
    # -----------------------------------------------------------------------
    result = ExtractionResult(
        id=str(uuid.uuid4()),
        filename=file.filename or "unknown.pdf",
        format_name=resolved_format_name,
        prompt_used=resolved_prompt,
        extracted_data=extracted_data,
        pages_processed=page_count,
        timestamp=datetime.utcnow(),
        saved_to=None,
    )

    if save_result_flag:
        saved_path = save_result(result)
        result.saved_to = saved_path

    return result


# ---------------------------------------------------------------------------
# Copilot Studio / Power Automate friendly endpoint (JSON + Base64)
# ---------------------------------------------------------------------------

@router.post(
    "/base64",
    response_model=ExtractionResult,
    summary="Extract information from a Base64-encoded PDF (Copilot Studio / Power Automate)",
    response_description="Extracted data as a JSON object",
)
async def extract_from_pdf_base64(body: Base64ExtractionRequest):
    """
    Identical extraction logic as `POST /extract/` but accepts the PDF as a
    **Base64 string inside a JSON body** instead of multipart/form-data.

    This is the recommended entry point for **Copilot Studio**, **Power Automate**,
    and any client that cannot send binary file uploads.

    Power Automate example:
    ```
    {
      "pdf_base64": "@{base64(triggerBody()?['$content'])}",
      "filename":   "@{triggerBody()?['name']}",
      "format_name": "factura_powerautomate"
    }
    ```
    """
    # Resolve prompt
    if body.format_name:
        fmt = get_format(body.format_name)
        if fmt is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Output format '{body.format_name}' not found.",
            )
        resolved_format_name: Optional[str] = body.format_name
        resolved_prompt = build_prompt_from_format(fmt, extra_instructions=body.prompt or "")
    elif body.prompt:
        resolved_format_name = None
        resolved_prompt = body.prompt
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either 'format_name' or 'prompt'.",
        )

    # Decode Base64 → bytes
    try:
        content = base64.b64decode(body.pdf_base64)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="pdf_base64 is not valid Base64.",
        )

    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"PDF exceeds the maximum allowed size of {MAX_PDF_BYTES // (1024 * 1024)} MB.",
        )

    # Extract text
    try:
        pdf_text, page_count = extract_text_from_pdf(content)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not read the PDF: {exc}",
        )

    if not pdf_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No readable text found in the PDF. The file may be scanned/image-only.",
        )

    # Call AI
    try:
        extracted_data = extract_with_ai(pdf_text, resolved_prompt)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"AI service error: {exc}")

    result = ExtractionResult(
        id=str(uuid.uuid4()),
        filename=body.filename,
        format_name=resolved_format_name,
        prompt_used=resolved_prompt,
        extracted_data=extracted_data,
        pages_processed=page_count,
        timestamp=datetime.utcnow(),
        saved_to=None,
    )

    if body.save_result:
        result.saved_to = save_result(result)

    return result


# ---------------------------------------------------------------------------
# Stored results
# ---------------------------------------------------------------------------

@router.get("/results", summary="List stored extraction results")
async def list_stored_results(date: Optional[str] = None):
    """Returns metadata for all stored results, optionally filtered by date (YYYY-MM-DD)."""
    return list_results(date)


@router.get("/results/{result_id}", summary="Retrieve a stored extraction result by ID")
async def get_stored_result(result_id: str):
    result = get_result(result_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Result not found.")
    return result

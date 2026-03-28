import uuid
from datetime import datetime

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.models.schemas import ExtractionResult
from app.services.ai_service import extract_with_ai
from app.services.pdf_service import extract_text_from_pdf
from app.services.storage_service import get_result, list_results, save_result

router = APIRouter(prefix="/extract", tags=["PDF Extraction"])

MAX_PDF_BYTES = int(__import__("os").getenv("MAX_PDF_SIZE_MB", "20")) * 1024 * 1024


@router.post(
    "/",
    response_model=ExtractionResult,
    summary="Extract information from a PDF using AI",
    response_description="Extracted data as a JSON object",
)
async def extract_from_pdf(
    file: UploadFile = File(..., description="PDF file to process"),
    prompt: str = Form(
        ...,
        description="Natural-language instruction telling the AI what to extract",
        example="Extract: invoice number, issue date, due date, total amount, and vendor name.",
    ),
    save_result_flag: bool = Form(
        default=True,
        alias="save_result",
        description="Set to false to skip persisting the result to disk",
    ),
):
    # Validate file type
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
            detail=f"PDF exceeds the maximum allowed size of {MAX_PDF_BYTES // (1024*1024)} MB.",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        )

    # Extract text from PDF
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
        extracted_data = extract_with_ai(pdf_text, prompt)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI service error: {exc}",
        )

    result = ExtractionResult(
        id=str(uuid.uuid4()),
        filename=file.filename or "unknown.pdf",
        prompt=prompt,
        extracted_data=extracted_data,
        pages_processed=page_count,
        timestamp=datetime.utcnow(),
        saved_to=None,
    )

    if save_result_flag:
        saved_path = save_result(result)
        result.saved_to = saved_path

    return result


@router.get(
    "/results",
    summary="List stored extraction results",
)
async def list_stored_results(date: str | None = None):
    """
    Returns metadata for all stored results, optionally filtered by date (YYYY-MM-DD).
    """
    return list_results(date)


@router.get(
    "/results/{result_id}",
    summary="Retrieve a stored extraction result by ID",
)
async def get_stored_result(result_id: str):
    result = get_result(result_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Result not found.")
    return result

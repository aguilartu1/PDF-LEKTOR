from fastapi import APIRouter, HTTPException, status

from app.models.schemas import OutputFormat, OutputFormatCreate, OutputFormatUpdate
from app.services.format_service import (
    create_format,
    delete_format,
    get_format,
    list_formats,
    update_format,
)

router = APIRouter(prefix="/formats", tags=["Output Formats"])


@router.post(
    "/{name}",
    response_model=OutputFormat,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new named output format",
)
async def create(name: str, body: OutputFormatCreate):
    """
    Define a JSON output template identified by **name**.

    Each key in `fields` becomes a key in the extracted JSON.
    The value describes *what* to extract and the expected *type*.

    Example body:
    ```json
    {
      "description": "Invoice fields for Power Automate flow",
      "fields": {
        "InvoiceNumber": {"description": "Invoice number", "type": "string"},
        "IssueDate":     {"description": "Issue date (YYYY-MM-DD)", "type": "date"},
        "TotalAmount":   {"description": "Total amount including taxes", "type": "number"},
        "VendorName":    {"description": "Vendor / supplier full name", "type": "string"}
      }
    }
    ```
    """
    try:
        return create_format(name, body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))


@router.get(
    "/",
    response_model=list[OutputFormat],
    summary="List all output formats",
)
async def index():
    return list_formats()


@router.get(
    "/{name}",
    response_model=OutputFormat,
    summary="Get a single output format",
)
async def read(name: str):
    fmt = get_format(name)
    if fmt is None:
        raise HTTPException(status_code=404, detail=f"Format '{name}' not found.")
    return fmt


@router.put(
    "/{name}",
    response_model=OutputFormat,
    summary="Update an existing output format",
)
async def update(name: str, body: OutputFormatUpdate):
    try:
        return update_format(name, body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete(
    "/{name}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an output format",
)
async def delete(name: str):
    if not delete_format(name):
        raise HTTPException(status_code=404, detail=f"Format '{name}' not found.")

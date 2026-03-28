import pdfplumber
import io
from typing import BinaryIO


def extract_text_from_pdf(file_content: bytes) -> tuple[str, int]:
    """
    Extract all text from a PDF file.

    Returns:
        Tuple of (extracted_text, page_count)
    """
    text_parts: list[str] = []
    page_count = 0

    with pdfplumber.open(io.BytesIO(file_content)) as pdf:
        page_count = len(pdf.pages)
        for i, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text()
            if page_text:
                text_parts.append(f"--- Page {i} ---\n{page_text}")

            # Extract tables as structured text
            tables = page.extract_tables()
            for table in tables:
                rows = ["\t".join(cell or "" for cell in row) for row in table if row]
                if rows:
                    text_parts.append(f"[Table on page {i}]\n" + "\n".join(rows))

    return "\n\n".join(text_parts), page_count

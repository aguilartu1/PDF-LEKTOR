import json
import os
from datetime import datetime
from pathlib import Path

from app.models.schemas import ExtractionResult


def save_result(result: ExtractionResult) -> str:
    """
    Persist the extraction result as a JSON file.

    Returns the file path where the result was saved.
    """
    storage_dir = Path(os.getenv("STORAGE_DIR", "storage"))
    storage_dir.mkdir(parents=True, exist_ok=True)

    # Organise by date: storage/YYYY-MM-DD/<id>.json
    date_dir = storage_dir / datetime.utcnow().strftime("%Y-%m-%d")
    date_dir.mkdir(parents=True, exist_ok=True)

    file_path = date_dir / f"{result.id}.json"
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(result.model_dump(mode="json"), f, ensure_ascii=False, indent=2)

    return str(file_path)


def list_results(date: str | None = None) -> list[dict]:
    """
    List stored extraction results.

    Args:
        date: Optional date filter in YYYY-MM-DD format.
    Returns:
        List of result metadata dicts.
    """
    storage_dir = Path(os.getenv("STORAGE_DIR", "storage"))
    if not storage_dir.exists():
        return []

    results: list[dict] = []
    search_root = storage_dir / date if date else storage_dir

    for json_file in sorted(search_root.rglob("*.json"), reverse=True):
        try:
            with open(json_file, encoding="utf-8") as f:
                data = json.load(f)
            results.append(
                {
                    "id": data.get("id"),
                    "filename": data.get("filename"),
                    "timestamp": data.get("timestamp"),
                    "pages_processed": data.get("pages_processed"),
                    "file_path": str(json_file),
                }
            )
        except (json.JSONDecodeError, KeyError):
            continue

    return results


def get_result(result_id: str) -> dict | None:
    """Retrieve a single stored result by its ID."""
    storage_dir = Path(os.getenv("STORAGE_DIR", "storage"))
    for json_file in storage_dir.rglob(f"{result_id}.json"):
        with open(json_file, encoding="utf-8") as f:
            return json.load(f)
    return None

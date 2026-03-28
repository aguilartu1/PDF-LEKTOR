"""
Storage service — transparently supports two backends:

  Local filesystem (default)
    Set STORAGE_BACKEND=local  (or leave unset)
    Results are saved under STORAGE_DIR/YYYY-MM-DD/<id>.json

  Azure Blob Storage
    Set STORAGE_BACKEND=azure
    Set AZURE_STORAGE_CONNECTION_STRING (or AZURE_STORAGE_ACCOUNT_NAME +
    AZURE_STORAGE_ACCOUNT_KEY)
    Set AZURE_STORAGE_CONTAINER=pdf-lektor-results  (default)
    Blobs are stored as  results/YYYY-MM-DD/<id>.json
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.models.schemas import ExtractionResult

# ---------------------------------------------------------------------------
# Backend detection
# ---------------------------------------------------------------------------

_BACKEND = os.getenv("STORAGE_BACKEND", "local").lower()


def _use_azure() -> bool:
    return _BACKEND == "azure"


# ---------------------------------------------------------------------------
# Azure helpers
# ---------------------------------------------------------------------------

def _blob_client(blob_name: str):
    from azure.storage.blob import BlobServiceClient

    conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if conn_str:
        service = BlobServiceClient.from_connection_string(conn_str)
    else:
        account = os.getenv("AZURE_STORAGE_ACCOUNT_NAME")
        key = os.getenv("AZURE_STORAGE_ACCOUNT_KEY")
        if not account or not key:
            raise ValueError(
                "Azure storage not configured. Set AZURE_STORAGE_CONNECTION_STRING "
                "or AZURE_STORAGE_ACCOUNT_NAME + AZURE_STORAGE_ACCOUNT_KEY."
            )
        service = BlobServiceClient(
            account_url=f"https://{account}.blob.core.windows.net",
            credential=key,
        )
    container = os.getenv("AZURE_STORAGE_CONTAINER", "pdf-lektor-results")
    return service.get_blob_client(container=container, blob=blob_name)


def _container_client():
    from azure.storage.blob import BlobServiceClient

    conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if conn_str:
        service = BlobServiceClient.from_connection_string(conn_str)
    else:
        account = os.getenv("AZURE_STORAGE_ACCOUNT_NAME")
        key = os.getenv("AZURE_STORAGE_ACCOUNT_KEY")
        service = BlobServiceClient(
            account_url=f"https://{account}.blob.core.windows.net",
            credential=key,
        )
    container_name = os.getenv("AZURE_STORAGE_CONTAINER", "pdf-lektor-results")
    container = service.get_container_client(container_name)
    # Create container if it doesn't exist
    try:
        container.create_container()
    except Exception:
        pass  # already exists
    return container


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def save_result(result: ExtractionResult) -> str:
    date_str = datetime.utcnow().strftime("%Y-%m-%d")
    blob_name = f"results/{date_str}/{result.id}.json"
    payload = json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2)

    if _use_azure():
        client = _blob_client(blob_name)
        client.upload_blob(payload.encode(), overwrite=True)
        account = os.getenv("AZURE_STORAGE_ACCOUNT_NAME", "")
        container = os.getenv("AZURE_STORAGE_CONTAINER", "pdf-lektor-results")
        return f"https://{account}.blob.core.windows.net/{container}/{blob_name}"
    else:
        storage_dir = Path(os.getenv("STORAGE_DIR", "storage"))
        file_path = storage_dir / "results" / date_str / f"{result.id}.json"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(payload, encoding="utf-8")
        return str(file_path)


def list_results(date: Optional[str] = None) -> list[dict]:
    prefix = f"results/{date}/" if date else "results/"

    if _use_azure():
        container = _container_client()
        results = []
        for blob in container.list_blobs(name_starts_with=prefix):
            if not blob.name.endswith(".json"):
                continue
            try:
                data = json.loads(
                    container.get_blob_client(blob.name).download_blob().readall()
                )
                results.append({
                    "id": data.get("id"),
                    "filename": data.get("filename"),
                    "timestamp": data.get("timestamp"),
                    "pages_processed": data.get("pages_processed"),
                    "blob": blob.name,
                })
            except Exception:
                continue
        return sorted(results, key=lambda x: x.get("timestamp") or "", reverse=True)
    else:
        storage_dir = Path(os.getenv("STORAGE_DIR", "storage")) / "results"
        if not storage_dir.exists():
            return []
        search_root = storage_dir / date if date else storage_dir
        results = []
        for json_file in sorted(search_root.rglob("*.json"), reverse=True):
            try:
                data = json.loads(json_file.read_text(encoding="utf-8"))
                results.append({
                    "id": data.get("id"),
                    "filename": data.get("filename"),
                    "timestamp": data.get("timestamp"),
                    "pages_processed": data.get("pages_processed"),
                    "file_path": str(json_file),
                })
            except (json.JSONDecodeError, KeyError):
                continue
        return results


def get_result(result_id: str) -> Optional[dict]:
    if _use_azure():
        container = _container_client()
        for blob in container.list_blobs(name_starts_with="results/"):
            if blob.name.endswith(f"{result_id}.json"):
                return json.loads(
                    container.get_blob_client(blob.name).download_blob().readall()
                )
        return None
    else:
        storage_dir = Path(os.getenv("STORAGE_DIR", "storage")) / "results"
        for json_file in storage_dir.rglob(f"{result_id}.json"):
            return json.loads(json_file.read_text(encoding="utf-8"))
        return None

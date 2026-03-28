"""
Format service — stores named output-format templates.

Supports the same two backends as storage_service:
  local  →  STORAGE_DIR/formats/<name>.json
  azure  →  Blob prefix  formats/<name>.json  (same container as results)
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.models.schemas import OutputFormat, OutputFormatCreate, OutputFormatUpdate

_BACKEND = os.getenv("STORAGE_BACKEND", "local").lower()


def _use_azure() -> bool:
    return _BACKEND == "azure"


# ---------------------------------------------------------------------------
# Azure helpers (reuse same container as storage_service)
# ---------------------------------------------------------------------------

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
    try:
        container.create_container()
    except Exception:
        pass
    return container


def _blob_name(name: str) -> str:
    return f"formats/{name}.json"


# ---------------------------------------------------------------------------
# Local helpers
# ---------------------------------------------------------------------------

def _formats_dir() -> Path:
    d = Path(os.getenv("STORAGE_DIR", "storage")) / "formats"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _local_path(name: str) -> Path:
    return _formats_dir() / f"{name}.json"


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def create_format(name: str, data: OutputFormatCreate) -> OutputFormat:
    if get_format(name) is not None:
        raise ValueError(f"A format named '{name}' already exists.")

    fmt = OutputFormat(
        name=name,
        description=data.description,
        fields=data.fields,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    _write(name, fmt)
    return fmt


def update_format(name: str, data: OutputFormatUpdate) -> OutputFormat:
    fmt = get_format(name)
    if fmt is None:
        raise KeyError(f"Format '{name}' not found.")

    if data.description is not None:
        fmt.description = data.description
    if data.fields is not None:
        fmt.fields = data.fields
    fmt.updated_at = datetime.utcnow()

    _write(name, fmt)
    return fmt


def get_format(name: str) -> Optional[OutputFormat]:
    if _use_azure():
        container = _container_client()
        blob = container.get_blob_client(_blob_name(name))
        try:
            return OutputFormat(**json.loads(blob.download_blob().readall()))
        except Exception:
            return None
    else:
        path = _local_path(name)
        if not path.exists():
            return None
        return OutputFormat(**json.loads(path.read_text(encoding="utf-8")))


def list_formats() -> list[OutputFormat]:
    if _use_azure():
        container = _container_client()
        result = []
        for b in container.list_blobs(name_starts_with="formats/"):
            if not b.name.endswith(".json"):
                continue
            try:
                data = json.loads(
                    container.get_blob_client(b.name).download_blob().readall()
                )
                result.append(OutputFormat(**data))
            except Exception:
                continue
        return sorted(result, key=lambda f: f.name)
    else:
        return [
            OutputFormat(**json.loads(p.read_text(encoding="utf-8")))
            for p in sorted(_formats_dir().glob("*.json"))
        ]


def delete_format(name: str) -> bool:
    if _use_azure():
        container = _container_client()
        blob = container.get_blob_client(_blob_name(name))
        try:
            blob.delete_blob()
            return True
        except Exception:
            return False
    else:
        path = _local_path(name)
        if not path.exists():
            return False
        path.unlink()
        return True


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def build_prompt_from_format(fmt: OutputFormat, extra_instructions: str = "") -> str:
    field_lines = [
        f'  "{field_name}": <{field_def.type}> — {field_def.description}'
        for field_name, field_def in fmt.fields.items()
    ]
    prompt = (
        "Extract the following fields from the document and return a JSON object "
        "with EXACTLY these keys (use null if a field is not found):\n\n"
        f"{{\n{chr(10).join(field_lines)}\n}}"
    )
    if extra_instructions.strip():
        prompt += f"\n\nAdditional instructions: {extra_instructions.strip()}"
    return prompt


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write(name: str, fmt: OutputFormat) -> None:
    payload = json.dumps(fmt.model_dump(mode="json"), ensure_ascii=False, indent=2)
    if _use_azure():
        container = _container_client()
        container.get_blob_client(_blob_name(name)).upload_blob(
            payload.encode(), overwrite=True
        )
    else:
        _local_path(name).write_text(payload, encoding="utf-8")

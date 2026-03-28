import json
import os
from datetime import datetime
from pathlib import Path

from app.models.schemas import OutputFormat, OutputFormatCreate, OutputFormatUpdate


def _formats_dir() -> Path:
    d = Path(os.getenv("STORAGE_DIR", "storage")) / "formats"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _format_path(name: str) -> Path:
    return _formats_dir() / f"{name}.json"


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def create_format(name: str, data: OutputFormatCreate) -> OutputFormat:
    path = _format_path(name)
    if path.exists():
        raise ValueError(f"A format named '{name}' already exists.")

    fmt = OutputFormat(
        name=name,
        description=data.description,
        fields=data.fields,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    _write(path, fmt)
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

    _write(_format_path(name), fmt)
    return fmt


def get_format(name: str) -> OutputFormat | None:
    path = _format_path(name)
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return OutputFormat(**json.load(f))


def list_formats() -> list[OutputFormat]:
    return [
        OutputFormat(**json.loads(p.read_text(encoding="utf-8")))
        for p in sorted(_formats_dir().glob("*.json"))
    ]


def delete_format(name: str) -> bool:
    path = _format_path(name)
    if not path.exists():
        return False
    path.unlink()
    return True


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def build_prompt_from_format(fmt: OutputFormat, extra_instructions: str = "") -> str:
    """
    Converts an OutputFormat into a concrete Claude prompt that requests
    a JSON object with exactly the fields defined in the format.
    """
    field_lines = []
    for field_name, field_def in fmt.fields.items():
        field_lines.append(
            f'  "{field_name}": <{field_def.type}> — {field_def.description}'
        )

    fields_block = "\n".join(field_lines)

    prompt = (
        f"Extract the following fields from the document and return a JSON object "
        f"with EXACTLY these keys (use null if a field is not found):\n\n"
        f"{{\n{fields_block}\n}}"
    )

    if extra_instructions.strip():
        prompt += f"\n\nAdditional instructions: {extra_instructions.strip()}"

    return prompt


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write(path: Path, fmt: OutputFormat) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fmt.model_dump(mode="json"), f, ensure_ascii=False, indent=2)

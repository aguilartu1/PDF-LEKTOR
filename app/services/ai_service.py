import os
import json
import re
import anthropic

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is not set")
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def extract_with_ai(pdf_text: str, prompt: str) -> object:
    """
    Send PDF text to Claude and return structured extraction result.

    The AI is instructed to always respond with valid JSON so the result
    can be consumed directly by downstream services (Power Automate, web, etc.).
    """
    model = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")
    client = _get_client()

    system_prompt = (
        "You are a document data-extraction assistant. "
        "The user will provide you with the full text of a PDF and an extraction instruction. "
        "You MUST respond ONLY with a valid JSON object or JSON array — no markdown fences, "
        "no explanations, no extra text. "
        "If a requested field is not found in the document, use null for its value."
    )

    user_message = (
        f"EXTRACTION INSTRUCTION:\n{prompt}\n\n"
        f"PDF CONTENT:\n{pdf_text}"
    )

    message = client.messages.create(
        model=model,
        max_tokens=4096,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )

    raw_response = message.content[0].text.strip()

    # Strip markdown code fences if the model adds them despite instructions
    raw_response = re.sub(r"^```(?:json)?\s*", "", raw_response)
    raw_response = re.sub(r"\s*```$", "", raw_response)

    try:
        return json.loads(raw_response)
    except json.JSONDecodeError:
        # Return the raw text as a plain string value so the response is always JSON-serialisable
        return {"raw_text": raw_response}

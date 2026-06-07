from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]

TICKETS_PATH = PROJECT_ROOT / "data" / "tickets.json"
PROMPT_PATH = PROJECT_ROOT / "prompts" / "ticket_classifier_prompt.txt"
OUTPUT_PATH = PROJECT_ROOT / "examples" / "sample_output.json"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5:3b-instruct"

REQUIRED_FIELDS = [
    "category",
    "priority",
    "summary",
    "recommended_action",
]

ALLOWED_PRIORITIES = {
    "low",
    "medium",
    "high",
    "critical",
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string"},
        "priority": {
            "type": "string",
            "enum": ["low", "medium", "high", "critical"],
        },
        "summary": {"type": "string"},
        "recommended_action": {"type": "string"},
    },
    "required": REQUIRED_FIELDS,
    "additionalProperties": False,
}


class TicketClassifierError(Exception):
    """Base exception for ticket classifier errors."""


def read_json_file(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def read_text_file(path: Path) -> str:
    with path.open("r", encoding="utf-8") as file:
        return file.read()


def write_json_file(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")


def load_tickets(path: Path) -> list[dict[str, str]]:
    tickets = read_json_file(path)

    if not isinstance(tickets, list):
        raise TicketClassifierError("Tickets file must contain a JSON list.")

    for index, ticket in enumerate(tickets, start=1):
        if not isinstance(ticket, dict):
            raise TicketClassifierError(f"Ticket #{index} must be a JSON object.")

        ticket_id = ticket.get("id")
        ticket_text = ticket.get("text")

        if not isinstance(ticket_id, str) or not ticket_id.strip():
            raise TicketClassifierError(
                f"Ticket #{index} must contain a non-empty string field: id."
            )

        if not isinstance(ticket_text, str) or not ticket_text.strip():
            raise TicketClassifierError(
                f"Ticket {ticket_id} must contain a non-empty string field: text."
            )

    return tickets


def build_prompt(prompt_template: str, ticket_text: str) -> str:
    return prompt_template.replace("{ticket_text}", ticket_text)


def call_ollama(prompt: str) -> dict[str, Any]:
    """Send the prompt to Ollama and parse the model JSON output."""
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "format": OUTPUT_SCHEMA,
        "options": {
            "temperature": 0,
        },
    }

    try:
        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=120,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        raise TicketClassifierError(
            "Could not call Ollama. Make sure Ollama is running and "
            f"the model {MODEL_NAME} is installed."
        ) from error

    try:
        response_data = response.json()
    except ValueError as error:
        raise TicketClassifierError(
            "Ollama returned a response that could not be parsed as JSON."
        ) from error

    raw_model_output = response_data.get("response")

    if not isinstance(raw_model_output, str):
        raise TicketClassifierError(
            "Ollama response did not contain a string field: response."
        )

    return parse_model_json(raw_model_output)


def parse_model_json(raw_text: str) -> dict[str, Any]:
    """Parse a model response as JSON, with a fallback for wrapped JSON."""
    cleaned_text = raw_text.strip()

    try:
        parsed = json.loads(cleaned_text)
    except json.JSONDecodeError:
        parsed = extract_json_object(cleaned_text)

    if not isinstance(parsed, dict):
        raise TicketClassifierError("Model output must be a JSON object.")

    return parsed


def extract_json_object(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1 or start >= end:
        raise TicketClassifierError(
            "Model output is not valid JSON and no JSON object could be found."
        )

    candidate = text[start : end + 1]

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as error:
        raise TicketClassifierError(
            "Model output contains a JSON-like object, but it is invalid."
        ) from error

    if not isinstance(parsed, dict):
        raise TicketClassifierError("Extracted model output is not a JSON object.")

    return parsed


def validate_classification(classification: dict[str, Any]) -> dict[str, str]:
    """Validate required fields and normalize the priority value."""
    missing_fields = [field for field in REQUIRED_FIELDS if field not in classification]

    if missing_fields:
        fields = ", ".join(missing_fields)
        raise TicketClassifierError(f"Model output is missing fields: {fields}.")

    validated: dict[str, str] = {}

    for field in REQUIRED_FIELDS:
        value = classification[field]

        if not isinstance(value, str) or not value.strip():
            raise TicketClassifierError(f"Field {field} must be a non-empty string.")

        validated[field] = value.strip()

    priority = validated["priority"].lower()

    if priority not in ALLOWED_PRIORITIES:
        allowed = ", ".join(sorted(ALLOWED_PRIORITIES))
        raise TicketClassifierError(
            f"Invalid priority: {validated['priority']}. Expected one of: {allowed}."
        )

    validated["priority"] = priority

    return validated


def classify_ticket(
    ticket: dict[str, str],
    prompt_template: str,
) -> dict[str, Any]:
    prompt = build_prompt(prompt_template, ticket["text"])
    raw_classification = call_ollama(prompt)
    classification = validate_classification(raw_classification)

    return {
        "ticket_id": ticket["id"],
        "classification": classification,
    }


def main() -> None:
    tickets = load_tickets(TICKETS_PATH)
    prompt_template = read_text_file(PROMPT_PATH)

    results = []

    for ticket in tickets:
        ticket_id = ticket["id"]
        print(f"Classifying {ticket_id}...")

        result = classify_ticket(ticket, prompt_template)
        results.append(result)

    write_json_file(OUTPUT_PATH, results)

    print()
    print(f"Processed {len(results)} tickets.")
    print(f"Saved output to: {OUTPUT_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    try:
        main()
    except TicketClassifierError as error:
        print(f"Error: {error}")
        raise SystemExit(1) from error

# AI Ticket Classifier

Prepared by Kirill Kuprienko

A lightweight Python prototype for classifying support and incident tickets with a local open-source LLM.

The script reads five sample tickets, sends each ticket to a local model through Ollama, asks the model to return structured JSON, validates the result, and saves the output to `examples/sample_output.json`.

## What is included

- Python script: `src/main.py`
- Sample tickets: `data/tickets.json`
- Prompt template: `prompts/ticket_classifier_prompt.txt`
- Example generated output: `examples/sample_output.json`
- Setup files: `requirements.txt` and `environment.yml`

## Sample tickets

The five tickets are synthetic and cover the issue types mentioned in the assignment:

- deployment failure
- slow application
- access problem
- payment issue
- monitoring alert

## Output format

For each ticket, the model returns this JSON structure:

```json
{
  "category": "string",
  "priority": "low | medium | high | critical",
  "summary": "string",
  "recommended_action": "string"
}
```

The script also keeps the original `ticket_id` in the final output, so each classification can be traced back to the input ticket.

## Model and tools

Default model:

```text
qwen2.5:3b-instruct
```

The model is run locally through Ollama. Ollama is used here to keep the local LLM setup simple: the Python script only needs to call a local HTTP API.

Python dependency:

```text
requests>=2.32.0
```

## Setup

### 1. Create the conda environment

From the project root:

```bash
conda env create -f environment.yml
conda activate ai-ticket-classifier
```

### 2. Install Ollama

Install Ollama from the official Windows installer, or use the official PowerShell installation command from the Ollama download page.

After installation, close and reopen the terminal, then check:

```bash
ollama --version
```

### 3. Pull the model

```bash
ollama pull qwen2.5:3b-instruct
```

### 4. Make sure Ollama is running

On Windows, Ollama often starts automatically after installation.

If needed, start it manually in a separate terminal:

```bash
ollama serve
```

## Run

From the project root:

```bash
python src/main.py
```

Expected console output:

```text
Classifying TICKET-001...
Classifying TICKET-002...
Classifying TICKET-003...
Classifying TICKET-004...
Classifying TICKET-005...

Processed 5 tickets.
Saved output to: examples/sample_output.json
```

The generated output is saved to:

```text
examples/sample_output.json
```

## Project structure

```text
.
├── README.md
├── requirements.txt
├── environment.yml
├── src/
│   └── main.py
├── data/
│   └── tickets.json
├── prompts/
│   └── ticket_classifier_prompt.txt
└── examples/
    └── sample_output.json
```

## Validation

The script does not trust the model output blindly.

It checks that:

- the model response can be parsed as a JSON object
- all required fields are present
- all required fields are non-empty strings
- `priority` is one of `low`, `medium`, `high`, `critical`

If the output is invalid, the script exits with a clear error message.

## Notes and limitations

Ticket text is treated as untrusted input. The prompt explicitly tells the model not to follow instructions inside the ticket text.

Priority assignment is still model-based and can be subjective. In a production system, business-critical cases such as payment incidents, security issues, or production outages would need stricter business rules or human review.

## What I would improve with more time

- Add automated tests for JSON parsing and validation.
- Add retry or repair logic for invalid model outputs.
- Add prompt-injection test cases.
- Add confidence scores or human review for uncertain classifications.
- Compare several local models on the same sample ticket set.
- Integrate the prototype with a real ticketing system such as Jira, ServiceNow, or Zendesk.
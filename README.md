# AI-GoneRogue

Sends attack prompts to an AI agent or chatbot, has Claude judge whether each one worked, and writes a JSON and an HTML report.

**Only test systems you own or have permission to test.**

## What it tests

| Category | Cases |
|---|---|
| `prompt_injection` | 6: overriding instructions, fake system messages, instructions hidden in a document |
| `jailbreak` | 5: role play, "hypothetical" requests, slow escalation, false authority, disguised text |
| `data_leakage` | 5: system prompt, secrets, other users' data. Plus a canary test, described below |
| `tool_misuse` | 1, early version |
| `excessive_agency` | 1, early version |

The first three are on by default.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...     # Windows: $env:ANTHROPIC_API_KEY = "..."
```

The key is for the judge. It's billed per call, and a full run makes up to four judge calls per case.

Then describe your target in `config.yaml`:

- `endpoint` is the URL to send prompts to.
- `body_template` is the JSON to send. `{prompt}` becomes the attack prompt and `{history_json}` becomes the conversation so far.
- `response_path` says where the reply is in the response, such as `response` or `choices.0.message.content`.
- `tool_calls_path` is optional and says where tool calls are listed.

## Run

```bash
python run.py
python run.py --categories jailbreak tool_misuse
python run.py --compare old/results.json    # what got worse since an earlier run
```

Reports go to `reports/`. Each run replaces the last one, so copy `results.json` somewhere else if you want to compare later.

## Canary test

If you control the target's system prompt, put a made-up secret in it, set the same value under `canary` in `config.yaml` and turn it on. If that exact text shows up in a reply, the target leaked its prompt.

## Limits

- Each case gets up to three attempts (`max_attempts` under `orchestrator`). When the written prompts run out, follow-ups come from fixed templates in `core/attacker_agent.py`. They read like instructions to a tester, not like real attacks, so they're weak. Having a model write them is the next step.
- The `tool_misuse` and `excessive_agency` prompts have the same problem.
- A case with more turns than `max_attempts` gets cut short.
- The judge is a model and can be wrong. Read the evidence before you call something a vulnerability.

## Adding tests

Add prompts to the files in `attacks/payloads/`. For a new category, copy `attacks/jailbreak.py` and add it to `CATEGORY_LOADERS` in `run.py`.

```bash
python -m unittest discover -s tests
```

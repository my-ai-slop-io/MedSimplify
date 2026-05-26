# MedSimplify

A Streamlit application that translates medical lab and imaging reports into plain-language explanations for patients. The same uploaded report can be analyzed by either a **Claude Agent** (tool-use loop) or an **OpenAI Pipeline** (three-stage prompt chain), selectable from the sidebar.

The goal is to compare two LLM-orchestration patterns against the same input/output contract while preserving a strict safety boundary: the app explains findings, it never diagnoses.

## Quick start

```bash
cd medical-report-simplifier
python -m venv env
source env/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Or use the helper script (which expects an `./env` virtualenv to already exist):

```bash
cd medical-report-simplifier
./run.sh
```

Then open the app, paste your API key into the sidebar (Anthropic key for Claude Agent mode, OpenAI key for OpenAI Pipeline mode), pick a mode, and upload a report.

### Supported inputs

| Format | Path |
|---|---|
| PDF (text-based) | extracted with `pdfplumber` |
| TXT, DOCX | read as text |
| PNG, JPG | sent to the model as a vision input |

Scanned PDFs without extractable text are rejected with a prompt to re-upload as an image.

## Analysis modes

### Claude Agent (`agent.py`)

A tool-use loop driven by `claude-opus-4-6` or `claude-sonnet-4-6`. The model decides ordering and what to extract through five tools:

- `set_report_overview`
- `record_finding`
- `add_action_item`
- `add_glossary_term`
- `finalize_report`

Termination conditions: `finalize_report(complete=true)`, an `end_turn` with no tool calls, or 30 iterations.

### OpenAI Pipeline (`utils.py` + `prompts.py`)

A three-stage chain on `gpt-4o`:

1. **Extraction** — structured pull of findings from the source text or image.
2. **Simplification** — patient-friendly rewrite of each finding.
3. **Glossary** — definitions and analogies for unfamiliar terms.

Stages 2 and 3 run in parallel via `ThreadPoolExecutor` once stage 1 completes. All calls use `response_format={"type": "json_object"}` at `temperature=0.3`.

### Shared display contract

Both paths converge on a triple of dictionaries — `(extracted, simplified, glossary)` — which `app.py` renders identically. The report tone is driven by the count of abnormal findings: zero produces a success banner with a one-shot balloons animation, one or two produces a warning, three or more produces an error banner.

Numeric findings with a parseable reference range get an inline HTML/CSS gauge showing where the value falls relative to normal.

## Safety contract

Both the OpenAI prompts and the Claude system prompt enforce:

- Never diagnose. Explain.
- Sixth- to eighth-grade reading level.
- List two to three benign causes before recommending follow-up.
- `is_critical` is reserved for genuinely urgent thresholds (e.g. Hgb < 7, K⁺ > 6.5, glucose < 40 or > 400).

These rules must not be loosened when editing prompts.

## Repository layout

```
medical-report-simplifier/   Streamlit app — the live system
samples/                     Standalone LLM-orchestration pattern demos
figures/, assets/            Architecture figures (PNGs)
Ai-Prompt.MD                 Original build-spec / prompt
```

## Sample scripts (`samples/`)

Each file is a self-contained pattern, run with `python samples/sampleN.py`. They share no runner.

| File | Pattern | Notes |
|---|---|---|
| `sample1.py` | Direct OpenAI `responses.create()` | Reads `OPENAI_API_KEY` from env |
| `sample2.py` | Same as sample1 (broken — missing `import os`) | |
| `sample3.py` | Sequential LCEL pipe chain | LangChain |
| `sample4.py` | `RunnableBranch` routing on a classifier label | `gpt-3.5-turbo` |
| `sample5.py` | `RunnableParallel` fan-out and synthesis | `gpt-4o-mini`, Colab/Jupyter (top-level `await`) |
| `sample6.py`, `sample7.py` | Generate → critique → refine reflection loop | Stops on `CODE_IS_PERFECT`; `sample7` duplicates `sample6` |
| `sample8.py` | Same reflection loop on Gemini | `gemini-2.5-flash`, Colab only |

Install dependencies ad-hoc per sample — there is no shared `requirements.txt` at the repo root for these.

## Configuration

API keys are entered in the Streamlit sidebar at runtime. The app does not read `.env` — secrets never touch the filesystem on the deploy host.

The sample scripts, in contrast, read `OPENAI_API_KEY` from the environment. Put it in a local `.env` (already gitignored) or export it in your shell.


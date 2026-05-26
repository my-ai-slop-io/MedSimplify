# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Repo Is

A **prompt engineering + reference implementation** repo with three layers that are largely independent:

1. `Ai-Prompt.MD` — Build-spec/prompt for the Medical Report Simplifier. Treat it as historical: it describes a single-provider (OpenAI / `gpt-4o`) 3-stage pipeline. The real code in `medical-report-simplifier/` has diverged from this spec.
2. `medical-report-simplifier/` — Actual Streamlit app. Dual-provider (Anthropic + OpenAI), with two analysis modes selectable from the sidebar.
3. `samples/` — Standalone LLM-orchestration pattern demos. Unrelated to the Streamlit app; each file runs in isolation.

`Technical-Report.md`, the two PDFs, and `sample reports/` are documentation/test inputs — never imported by code.

## Medical Report Simplifier (`medical-report-simplifier/`)

### Running locally

```bash
cd medical-report-simplifier
./run.sh                       # uses ./env virtualenv, runs `streamlit run app.py`
# or manually:
python -m venv env && source env/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The API key is entered in the sidebar UI at runtime — there is no `.env` lookup in the app code. The repo's top-level `.env` is unrelated to this app.

### Two analysis modes (the central architectural fact)

The sidebar toggles between **Claude Agent** and **OpenAI Pipeline**. Both paths must converge on the same display contract:

```
(extracted: dict, simplified: dict, glossary: dict)
```

`app.py` only knows how to render those three dicts. **Anything you add must continue to honor this triple-dict contract** — otherwise you have to touch the renderer too.

The exact keys the renderer reads (in `app.py` lines 318–485):
- `extracted["findings"][i]["status"]` — only used to compute `abnormal_count` (counts everything except `"normal"` and `"unknown"`).
- `simplified["summary"]`, `simplified["explained_findings"][i]` with subkeys `status`, `simple_name`, `original_name`, `value`, `reference_range`, `what_it_means` (rendered as **"What this measures"**), `your_result` (rendered as **"Your result"**).
- `simplified["action_items"]` — list of pre-formatted strings (the agent path inlines its priority emoji here in `_format_action`).
- `simplified["reassurance_note"]`, `simplified["medical_disclaimer"]`.
- `glossary["terms"]` with fallback to `glossary["glossary"]`; each item: `term`, `pronunciation`, `simple_definition`, optional `analogy`.

Overall report tone is driven entirely by `abnormal_count`: `0` → `st.success` + one-shot `st.balloons()` (gated by `balloons_shown` flag); `1–2` → `st.warning`; `3+` → `st.error`. There is **no separate critical-finding banner** — the agent's `is_critical` and `urgency_note` fields are populated by tool calls but never make it into the display dict and are never rendered. If you want them surfaced, both `AgentReport.to_display_dict()` and `app.py`'s finding-card block need changes.

**Claude Agent path** (`agent.py`, models: `claude-opus-4-6` | `claude-sonnet-4-6`):
- A tool-use loop driven by Claude. Tools: `set_report_overview`, `record_finding`, `add_action_item`, `add_glossary_term`, `finalize_report`.
- Claude decides ordering and what to extract. Loop terminates on `finalize_report(complete=true)`, on `end_turn` with no tool calls, or after `_max_iterations = 30`.
- State accumulates in an `AgentReport` dataclass (with `Finding`, `ActionItem`, `GlossaryTerm` children, all in `agent.py`).
- `AgentReport.to_display_dict()` is the adapter that emits the triple-dict. **Field-mapping watch:** `Finding.what_it_measures` → `simplified["what_it_means"]`; `Finding.what_it_means` → `simplified["your_result"]`. The names are intentionally swapped to match the OpenAI prompt's keys — keep this in sync if you rename either side.

**OpenAI Pipeline path** (`utils.py` + `prompts.py`, model: `gpt-4o`):
- Stage 1 (`EXTRACTION_PROMPT`): text or vision call → `extracted` dict.
- Stage 2 (`SIMPLIFICATION_PROMPT`) + Stage 3 (`GLOSSARY_PROMPT`): run **in parallel** via `concurrent.futures.ThreadPoolExecutor(max_workers=2)` after Stage 1 completes.
- All calls use `response_format={"type": "json_object"}` and `temperature=0.3`.

### File inputs

`extract_text_from_upload()` in `utils.py` returns `(text, None)` for PDF/TXT/DOCX, and `(None, (base64, media_type))` for PNG/JPG. Both paths branch on this tuple — text goes to `analyze()` / Stage-1 text call, images go to `analyze_with_image()` / Stage-1 vision call. PDFs use `pdfplumber`; scanned PDFs (no extractable text) raise `ValueError` instructing the user to re-upload as an image.

### Reference-range gauge

`utils.render_gauge()` returns an inline HTML/CSS bar (not Plotly, despite `plotly` being in `requirements.txt`). `parse_numeric()` and `parse_reference_range()` feed it. Supported range syntaxes: `"low-high"`, `"<upper"`, `">lower"` (the last synthesizes an upper bound at `low * 2.5`). The gauge only renders when both `parse_numeric(value)` and `parse_reference_range(reference_range)` succeed — narrative findings (imaging/pathology with no numeric value) simply skip it.

### Error handling

The execution block in `app.py` (lines 273–316) catches both providers' exception types in sequence — `_anthropic.AuthenticationError`/`RateLimitError`/`APIStatusError`/`APIConnectionError`, then the OpenAI equivalents, then `json.JSONDecodeError`, then a generic `Exception` fallback that prints `type(e).__name__: {e}`. When adding a new provider, follow this same shape (provider-specific first, generic last) rather than relying on the catch-all.

### Safety contract (non-negotiable)

Both the OpenAI prompts and `AGENT_SYSTEM_PROMPT` enforce: never diagnose, 6th–8th grade reading level, list 2–3 benign causes before recommending follow-up, `is_critical` reserved for genuinely urgent thresholds (e.g. Hgb<7, K+>6.5, glucose<40 or >400). When editing prompts, do not loosen these.

## Samples (`samples/`)

Each file is run directly: `python samples/sampleN.py`. No shared runner, no tests.

| Sample | Pattern | Stack |
|---|---|---|
| `sample1.py` | Basic OpenAI `responses.create()` | `openai` — **has a hardcoded key, revoke and replace** |
| `sample2.py` | Same, but missing `import os` (broken as-is) | `openai` |
| `sample3.py` | Sequential LCEL pipe chain | `langchain-openai` |
| `sample4.py` | `RunnableBranch` routing on LLM classifier label | `langchain-openai`, `gpt-3.5-turbo` |
| `sample5.py` | `RunnableParallel` fan-out + synthesis | `langchain-openai`, `gpt-4o-mini` — top-level `await`, Colab/Jupyter only |
| `sample6.py`, `sample7.py` | Generate → Critique → Refine reflection loop, stops on `CODE_IS_PERFECT` | `langchain-openai`, `gpt-4o`. `sample7` is a duplicate of `sample6` |
| `sample8.py` | Same reflection loop on Gemini | `langchain-google-genai`, `gemini-2.5-flash` — Colab only (`google.colab.userdata`) |

Install ad-hoc per sample; there is no shared `requirements.txt` at the repo root. Most expect `OPENAI_API_KEY` in env.

## Repo Hygiene Notes

- The root `.env` contains an exposed key and so does `sample1.py`. Any work in this repo should treat both as compromised — never commit them as-is.
- There is no test suite, no linter config, no CI. Don't invent commands; if the user asks for tests, scaffold them rather than claiming any exist.
- `claude.cmd` is a one-line shell convenience (`claude --resume <id>`), not part of the app.

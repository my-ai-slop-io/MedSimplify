# AI Medical Report Simplifier Agent — Build Prompt (Python)

## Mission

Build a fully functional, production-quality **AI Medical Report Simplifier** — a Python web application that takes complex medical/laboratory/diagnostic reports as input and generates clear, patient-friendly explanations while preserving medical accuracy. The tool should feel trustworthy, calm, and accessible — like a knowledgeable doctor sitting beside the patient, explaining their results in plain language.

---

## 1. Core Functionality

### 1.1 Input Methods (implement ALL three)

| Method | Details |
|---|---|
| **Text paste** | A large `st.text_area` where users paste raw report text (lab values, radiology narratives, pathology findings, etc.) |
| **File upload** | `st.file_uploader` accepting `.pdf`, `.txt`, `.docx`, and image files (`.png`, `.jpg`). Extract text from uploaded files before processing. |
| **Sample reports** | Provide 3–4 built-in example reports (CBC, metabolic panel, chest X-ray, lipid panel) as clickable buttons so users can try the tool instantly without their own data. |

### 1.2 AI Processing Pipeline

When the user submits a report, send it to the AI backend (OpenAI Chat Completions API — `gpt-4o`) using the **OpenAI Python SDK** with the following **multi-stage prompt engineering** approach. Each stage is a separate, well-crafted prompt within a single orchestrated flow:

#### Stage 1 — Structured Extraction

```
System prompt (extraction):
You are a medical data extraction specialist. Given a raw medical report, extract and return ONLY a JSON object with:
- "report_type": string (e.g., "Complete Blood Count", "Basic Metabolic Panel", "Chest X-Ray", "Lipid Panel", "Urinalysis", etc.)
- "date": string or null
- "patient_info": { any identifiable metadata found, or empty object }
- "findings": [
    {
      "name": "Test or finding name",
      "value": "Reported value with units",
      "reference_range": "Normal range if provided, else null",
      "status": "normal" | "low" | "high" | "abnormal" | "unknown",
      "category": "hematology" | "metabolic" | "lipid" | "imaging" | "pathology" | "other"
    }
  ]
- "narrative_sections": [ any free-text paragraphs from imaging/pathology reports ]
- "raw_text": the original unmodified text

Return ONLY valid JSON, no markdown, no commentary.
```

#### Stage 2 — Patient-Friendly Explanation

```
System prompt (simplification):
You are a compassionate, board-certified physician explaining medical results to a patient with NO medical background. Your goal is clarity, reassurance where appropriate, and honesty when results need attention.

Given the structured medical data below, produce a JSON response with:

- "summary": A 2–3 sentence plain-language overview of what this report is and what it generally shows. Use warm, calm tone. Avoid medical jargon entirely.

- "explained_findings": [
    {
      "original_name": "The clinical test name",
      "simple_name": "A layperson-friendly name (e.g., 'White Blood Cell Count' → 'Infection-Fighting Cells')",
      "value": "The patient's result",
      "reference_range": "Normal range",
      "status": "normal" | "low" | "high" | "abnormal",
      "what_it_means": "1–2 sentences explaining what this test measures in everyday language.",
      "your_result": "1–2 sentences explaining what the patient's specific result means. If abnormal, explain potential (common, non-alarming) causes and clearly recommend discussing with their doctor. Never diagnose."
    }
  ]

- "action_items": [
    "Plain-language next steps or things to discuss with their doctor. Be specific but non-alarming."
  ]

- "reassurance_note": A brief, warm closing note reminding the patient that lab results are one piece of the puzzle, and their doctor will give the full picture.

- "medical_disclaimer": A clear disclaimer that this is educational only and not a substitute for professional medical advice.

CRITICAL RULES:
1. NEVER diagnose or suggest specific conditions definitively.
2. For abnormal values, say "this is outside the typical range" and list 2–3 common benign causes before suggesting medical follow-up.
3. Use analogies and everyday comparisons (e.g., "Think of hemoglobin as the delivery trucks that carry oxygen through your blood").
4. Reading level: aim for 6th–8th grade. No jargon. Short sentences.
5. Be empathetic. Patients reading their results may be anxious.
6. Preserve medical accuracy — simplify language, never simplify facts.

Return ONLY valid JSON.
```

#### Stage 3 — Glossary Generation

```
System prompt (glossary):
You are a medical terminology translator. Given the following list of medical terms found in a report, produce a JSON array where each item has:
- "term": the medical term
- "pronunciation": phonetic pronunciation guide
- "simple_definition": a one-sentence, jargon-free definition a 12-year-old could understand
- "analogy": a brief real-world analogy or metaphor (optional but preferred)

Return ONLY a valid JSON array.
```

### 1.3 Output Display

Present the AI-generated results in a clean, scannable, multi-section layout using Streamlit's layout components:

1. **Report Summary Card** — The plain-language overview at the top inside a colored `st.container` with a status indicator (green = all normal, yellow = some values flagged, red = several values need attention). Use `st.success`, `st.warning`, or `st.error` styling.

2. **Findings Breakdown** — Each finding displayed as an `st.expander`:
   - Layperson name (bold) with original clinical name (small, muted) in the expander label
   - Patient's value vs. reference range — use a **visual gauge/bar** rendered with `st.markdown()` with inline HTML/CSS, or a Plotly gauge chart, showing where the value falls within the reference range
   - Status badge (Normal ✓ / High ↑ / Low ↓) color-coded green/yellow/red
   - "What this measures" paragraph
   - "Your result" paragraph

3. **Action Items** — A clear checklist-style section using styled markdown.

4. **Glossary** — An `st.expander("📖 Medical Terms Glossary")` with all terms encountered, definitions, and pronunciations.

5. **Reassurance Footer** — The warm closing note + medical disclaimer inside an `st.info` block.

---

## 2. User Interface & Design Requirements

### 2.1 Aesthetic Direction

**Tone:** Trustworthy, clinical-but-warm, modern healthcare. Think: a premium patient portal, not a sterile hospital system.

Apply custom styling via `st.markdown()` with `<style>` tags injected at the top of the app:

- **Color palette:** Soft whites and light grays as base. Calming teal/seafoam (`#0D9488` family) as the primary accent. Soft coral/amber (`#F59E0B`) for warnings. Muted red (`#DC2626`) for critical flags. Green (`#16A34A`) for "normal" reassurance. Override Streamlit's default purple theme using custom CSS.
- **Typography:** Override Streamlit's default fonts with Google Fonts. Use a humanist sans-serif for body (e.g., `"Source Sans 3"` or `"DM Sans"`) and a slightly warmer rounded sans for headings (e.g., `"Nunito"`). Import via `@import url(...)` inside the `<style>` block. Generous line-height (1.6+) and comfortable font sizes.
- **Layout:** Use `st.set_page_config(layout="centered")` for a clean single-column layout. Add custom CSS to cap content width at ~800px and center it. Use `st.columns`, `st.container`, and `st.expander` for card-like structure.
- **Custom components:** Use `st.markdown(unsafe_allow_html=True)` for rich HTML/CSS elements that Streamlit's native widgets don't support (visual gauges, status badges, styled cards).

### 2.2 Key UI States

- **Sidebar — API Key & Settings:** Place the OpenAI API key input in `st.sidebar` as `st.text_input(type="password")`. Include a help link to `https://platform.openai.com/api-keys`. Store the key in `st.session_state` only — never write to disk. Disable the analyze button until a key is entered.
- **Welcome state:** Warm greeting (`st.title` + `st.markdown`), brief explanation of what the tool does, the 3 input options displayed clearly, and sample report buttons.
- **Loading state:** Use `st.status("Analyzing your report...", expanded=True)` with live stage updates: "Reading your report…", "Identifying key findings…", "Writing your explanation…". Update the label as each pipeline stage completes.
- **Results state:** The full output as described in §1.3.
- **Error state:** Friendly `st.error()` messages. If the AI cannot parse the report, suggest re-uploading or trying a different format.

### 2.3 Accessibility

- All color-coded statuses must ALSO have text labels and emoji icons (never color alone).
- Use proper heading hierarchy (`st.title`, `st.header`, `st.subheader`).
- Minimum contrast ratio of 4.5:1 on all custom-styled text.
- All expanders should have descriptive labels.

---

## 3. Technical Architecture

Build this as a **Python Streamlit application** with a main `app.py` and supporting modules.

### 3.1 Project Structure

```
medical-report-simplifier/
├── app.py                  # Main Streamlit application (entry point & UI)
├── requirements.txt        # Python dependencies
├── sample_reports.py       # Sample report data as Python string constants
├── prompts.py              # All 3 system prompts as Python string constants
└── utils.py                # Helper functions (file parsing, gauge rendering, API calls)
```

### 3.2 Dependencies (`requirements.txt`)

```
streamlit>=1.38.0
openai>=1.40.0
pdfplumber>=0.11.0
python-docx>=1.1.0
Pillow>=10.0.0
plotly>=5.22.0
```

### 3.3 API Integration (`utils.py`)

Use the **OpenAI Python SDK** (not raw HTTP requests):

```python
import json
from openai import OpenAI
import concurrent.futures

def call_openai(api_key: str, system_prompt: str, user_content: str) -> dict:
    """Call OpenAI GPT-4o with JSON mode and return parsed response."""
    client = OpenAI(api_key=api_key)
    
    response = client.chat.completions.create(
        model="gpt-4o",
        temperature=0.3,
        max_tokens=4096,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    )
    
    raw = response.choices[0].message.content
    return json.loads(raw)


def call_openai_with_image(api_key: str, system_prompt: str, base64_image: str, media_type: str = "image/png") -> dict:
    """Call GPT-4o vision for OCR on uploaded report images."""
    client = OpenAI(api_key=api_key)
    
    response = client.chat.completions.create(
        model="gpt-4o",
        temperature=0.3,
        max_tokens=4096,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{media_type};base64,{base64_image}"}
                    },
                    {
                        "type": "text",
                        "text": "Extract all medical data from this report image."
                    }
                ],
            },
        ],
    )
    
    raw = response.choices[0].message.content
    return json.loads(raw)


def run_pipeline(api_key: str, report_text: str, extraction_prompt: str,
                 simplification_prompt: str, glossary_prompt: str,
                 status_callback=None) -> tuple:
    """
    Run the full 3-stage pipeline:
      1. Extract structured data
      2. Generate patient-friendly explanation  (parallel with 3)
      3. Generate glossary                      (parallel with 2)
    Returns (extracted_data, simplified_report, glossary)
    """
    # Stage 1 — must complete first
    if status_callback:
        status_callback("🔬 Reading your report and identifying findings...")
    extracted = call_openai(api_key, extraction_prompt, report_text)
    
    # Stage 2 & 3 — run in parallel
    if status_callback:
        status_callback("💬 Writing your plain-language explanation...")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        future_simplify = executor.submit(
            call_openai, api_key, simplification_prompt, json.dumps(extracted)
        )
        
        term_names = [f["name"] for f in extracted.get("findings", [])]
        future_glossary = executor.submit(
            call_openai, api_key, glossary_prompt, json.dumps(term_names)
        )
        
        simplified = future_simplify.result()
        glossary = future_glossary.result()
    
    if status_callback:
        status_callback("✅ Done! Here are your results.")
    
    return extracted, simplified, glossary
```

### 3.4 File Handling (`utils.py`)

```python
import base64
import pdfplumber
from docx import Document
from io import BytesIO

def extract_text_from_upload(uploaded_file) -> tuple:
    """
    Extract text from an uploaded file.
    Returns (text, None) for text-based files.
    Returns (None, (base64_string, media_type)) for images — use vision API.
    """
    name = uploaded_file.name.lower()
    
    if name.endswith(".txt"):
        return uploaded_file.read().decode("utf-8"), None
    
    elif name.endswith(".pdf"):
        text_parts = []
        with pdfplumber.open(BytesIO(uploaded_file.read())) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        return "\n".join(text_parts), None
    
    elif name.endswith(".docx"):
        doc = Document(BytesIO(uploaded_file.read()))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip()), None
    
    elif name.endswith((".png", ".jpg", ".jpeg")):
        b64 = base64.b64encode(uploaded_file.read()).decode("utf-8")
        media = "image/png" if name.endswith(".png") else "image/jpeg"
        return None, (b64, media)
    
    else:
        raise ValueError(f"Unsupported file type: {name}")
```

### 3.5 State Management

Use `st.session_state` for all persistent state across Streamlit reruns:

```python
# Initialize session state defaults at top of app.py
defaults = {
    "api_key": "",
    "input_text": "",
    "processing_stage": "idle",   # idle | extracting | simplifying | done | error
    "extracted_data": None,
    "simplified_report": None,
    "glossary": None,
    "error_message": None,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val
```

### 3.6 Visual Gauge Rendering (`utils.py`)

Create a reusable function that renders an HTML/CSS reference-range gauge for each finding. This is a **key differentiating visual element**:

```python
def render_gauge(value: float, ref_low: float, ref_high: float, status: str) -> str:
    """
    Return an HTML string for an inline gauge bar showing:
    - The reference range as a green zone
    - The patient's value as a marker dot
    - Color-coded: green (normal), amber (borderline), red (abnormal)
    """
    padding = (ref_high - ref_low) * 0.5
    display_min = ref_low - padding
    display_max = ref_high + padding
    position_pct = max(0, min(100, (value - display_min) / (display_max - display_min) * 100))
    ref_low_pct = (ref_low - display_min) / (display_max - display_min) * 100
    ref_high_pct = (ref_high - display_min) / (display_max - display_min) * 100
    
    color_map = {"normal": "#16A34A", "low": "#F59E0B", "high": "#F59E0B", "abnormal": "#DC2626"}
    color = color_map.get(status, "#64748B")
    
    return f"""
    <div style="position:relative; height:28px; background:#f1f5f9; border-radius:14px; margin:8px 0;">
        <div style="position:absolute; left:{ref_low_pct}%; width:{ref_high_pct - ref_low_pct}%;
                     height:100%; background:#d1fae5; border-radius:14px;"></div>
        <div style="position:absolute; left:{position_pct}%; top:50%; transform:translate(-50%,-50%);
                     width:16px; height:16px; background:{color}; border:3px solid white;
                     border-radius:50%; box-shadow:0 1px 4px rgba(0,0,0,0.2); z-index:2;"></div>
    </div>
    <div style="display:flex; justify-content:space-between; font-size:12px; color:#64748b; padding:0 4px;">
        <span>{ref_low}</span><span style="font-style:italic;">Reference Range</span><span>{ref_high}</span>
    </div>
    """
```

Render it with `st.markdown(render_gauge(...), unsafe_allow_html=True)`.

### 3.7 Error Handling & Resilience

```python
from openai import AuthenticationError, RateLimitError, APIStatusError

try:
    extracted, simplified, glossary = run_pipeline(api_key, report_text, ...)
except AuthenticationError:
    st.error("❌ Invalid API key. Please check your OpenAI API key in the sidebar.")
except RateLimitError:
    st.error("⏳ Rate limit reached. Please wait a moment and try again.")
except APIStatusError as e:
    st.error(f"⚠️ OpenAI service error: {e.message}. Please try again shortly.")
except json.JSONDecodeError:
    st.error("🔄 The AI returned an unexpected format. Retrying...")
    # Implement one retry with a "fix this JSON" prompt
except Exception as e:
    st.error(f"Something went wrong: {str(e)}")
```

Additional resilience:
- If JSON parsing fails, retry once by sending the raw output back with a "Return only valid JSON, fix any issues" system prompt.
- Validate that `findings` array exists and has at least one item before rendering.
- If a single pipeline stage fails, show partial results from completed stages with a note about what's missing.

---

## 4. Sample Reports to Include

Embed these in `sample_reports.py` as Python constants:

```python
# sample_reports.py

SAMPLE_CBC = """COMPLETE BLOOD COUNT
Date: 2024-11-15
WBC: 11.2 x10^3/uL (Ref: 4.5-11.0)
RBC: 4.8 x10^6/uL (Ref: 4.7-6.1)
Hemoglobin: 14.2 g/dL (Ref: 13.5-17.5)
Hematocrit: 42.1% (Ref: 38.3-48.6)
MCV: 87.7 fL (Ref: 80-100)
Platelets: 245 x10^3/uL (Ref: 150-400)
Neutrophils: 72% (Ref: 40-70)
Lymphocytes: 20% (Ref: 20-40)"""

SAMPLE_BMP = """BASIC METABOLIC PANEL
Date: 2024-11-15
Glucose: 108 mg/dL (Ref: 70-100) [HIGH]
BUN: 18 mg/dL (Ref: 7-20)
Creatinine: 1.1 mg/dL (Ref: 0.7-1.3)
Sodium: 141 mEq/L (Ref: 136-145)
Potassium: 4.2 mEq/L (Ref: 3.5-5.0)
Chloride: 102 mEq/L (Ref: 98-106)
CO2: 24 mEq/L (Ref: 23-29)
Calcium: 9.4 mg/dL (Ref: 8.5-10.5)"""

SAMPLE_LIPID = """LIPID PANEL
Date: 2024-11-15
Total Cholesterol: 232 mg/dL (Ref: <200) [HIGH]
LDL Cholesterol: 155 mg/dL (Ref: <100) [HIGH]
HDL Cholesterol: 42 mg/dL (Ref: >40)
Triglycerides: 178 mg/dL (Ref: <150) [HIGH]
VLDL: 35 mg/dL (Ref: 5-40)
Total Cholesterol/HDL Ratio: 5.5 (Ref: <5.0) [HIGH]"""

SAMPLE_XRAY = """CHEST X-RAY — PA AND LATERAL
Clinical History: Cough x 2 weeks
Findings: The cardiomediastinal silhouette is within normal limits. Lungs are clear bilaterally without focal consolidation, effusion, or pneumothorax. No acute osseous abnormality. The visualized soft tissues are unremarkable.
Impression: No acute cardiopulmonary process. Normal chest radiograph."""

SAMPLES = {
    "🩸 Complete Blood Count (CBC)": SAMPLE_CBC,
    "🧪 Basic Metabolic Panel": SAMPLE_BMP,
    "❤️ Lipid Panel": SAMPLE_LIPID,
    "🫁 Chest X-Ray": SAMPLE_XRAY,
}
```

---

## 5. Prompt Engineering Best Practices Applied

The system uses these specific techniques — make sure they are clearly present in the implementation:

| Technique | Where Applied |
|---|---|
| **Role prompting** | Each stage prompt assigns a specific expert persona ("medical data extraction specialist", "compassionate board-certified physician", "medical terminology translator") |
| **Structured output formatting** | Every prompt demands JSON-only output with explicit schemas |
| **Chain-of-thought via pipeline** | The three-stage pipeline breaks complex reasoning into focused steps: extract → explain → define |
| **Few-shot by example** | The sample reports serve as implicit few-shot examples of expected input formats |
| **Constraint specification** | Stage 2 includes explicit "CRITICAL RULES" that constrain tone, reading level, and medical safety |
| **Temperature control** | Low temperature (`0.3`) used across all stages via the OpenAI SDK `temperature` parameter for factual, consistent medical output |
| **JSON mode** | OpenAI's `response_format={"type": "json_object"}` enforces valid JSON, reducing parsing failures |
| **Persona consistency** | The "compassionate physician" persona is reinforced throughout Stage 2 |
| **Output scaffolding** | JSON schemas act as scaffolds that guide the AI's output structure |
| **Parallel execution** | `concurrent.futures.ThreadPoolExecutor` runs Stage 2 and Stage 3 in parallel for faster results |

---

## 6. Medical Safety Guardrails

These are NON-NEGOTIABLE and must be enforced in the prompts AND the UI:

1. **No diagnosis.** The tool NEVER tells a patient they have a condition. It says "this value is outside the typical range" and lists common causes.
2. **No treatment advice.** Never suggest medications, dosages, or treatments. Always say "discuss with your doctor."
3. **Prominent disclaimer.** A persistent, visible disclaimer must appear on every results page: *"This tool provides educational explanations only. It is not a substitute for professional medical advice, diagnosis, or treatment. Always consult your healthcare provider about your results."*
4. **Anxiety-aware language.** Avoid alarming words like "dangerous", "critical", "emergency" unless the report itself uses them. Prefer "outside the typical range", "your doctor may want to look at this", "worth discussing at your next visit."
5. **Privacy notice.** Display a note that reports are processed via OpenAI's API and users should not rely on this for medical decisions. Recommend removing personal identifiers before pasting. Note that the API key is stored in `st.session_state` only — never written to disk or transmitted anywhere except to OpenAI.

---

## 7. App Entry Point (`app.py`) — High-Level Flow

```python
import streamlit as st
from utils import run_pipeline, extract_text_from_upload, render_gauge, call_openai_with_image
from prompts import EXTRACTION_PROMPT, SIMPLIFICATION_PROMPT, GLOSSARY_PROMPT
from sample_reports import SAMPLES

# ── Page Config ──────────────────────────────────────────────
st.set_page_config(
    page_title="MedSimplify — Medical Report Simplifier",
    page_icon="🩺",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────
# Inject Google Fonts, override Streamlit theme colors,
# style cards, gauges, badges, and expanders.

# ── Sidebar ──────────────────────────────────────────────────
# API key input (password masked)
# Link to https://platform.openai.com/api-keys
# Privacy notice
# About section

# ── Session State Initialization ─────────────────────────────
# Set defaults for api_key, input_text, processing_stage,
# extracted_data, simplified_report, glossary, error_message

# ── Main Area ────────────────────────────────────────────────
# 1. Title + welcome message + description
# 2. Input section using st.tabs(["📝 Paste Text", "📎 Upload File", "🧪 Try a Sample"])
#    - Tab 1: st.text_area + analyze button
#    - Tab 2: st.file_uploader + analyze button
#    - Tab 3: st.columns with clickable sample buttons
# 3. On analyze click:
#    - Validate API key is present
#    - Extract text from input source
#    - Show st.status() with staged progress messages
#    - Call run_pipeline()
#    - Store results in session_state
# 4. If results exist in session_state, display:
#    a. Summary card (st.success / st.warning / st.error based on findings)
#    b. Findings breakdown (st.expander per finding with gauge + explanations)
#    c. Action items (styled markdown checklist)
#    d. Glossary (st.expander with term table)
#    e. Disclaimer footer (st.info)
# 5. "🔄 Start Over" button → clear session_state → st.rerun()
# 6. "📋 Copy Summary" button → copy plain-text summary to clipboard
```

---

## 8. Polish & Final Touches

- Use `st.status()` for live pipeline progress — update the label at each stage.
- Include a "🔄 Start Over" button (`st.button`) that clears `st.session_state` and triggers `st.rerun()`.
- Add a "📋 Copy Summary" button using `st.code()` with the summary text (which has a built-in copy button) or a clipboard JS snippet via `st.markdown()`.
- The visual gauge for each finding is a critical UX differentiator — use the HTML/CSS gauge function from §3.6 rendered inline for every numeric finding.
- Use `st.divider()` between major sections for visual breathing room.
- Use `st.columns` to lay out status badges and value summaries side by side within each expander.
- Use `st.metric` where appropriate to show values with delta indicators (e.g., delta from the reference midpoint).
- Add a `st.balloons()` or `st.snow()` celebration when all results are "normal".
- Use `st.empty()` placeholders styled to look like content cards during loading.

---

## 9. How to Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app
streamlit run app.py

# 3. Open http://localhost:8501 in your browser
# 4. Enter your OpenAI API key in the sidebar
# 5. Paste a report, upload a file, or click a sample → hit "Analyze"
```

---

## Summary

Build a **Python Streamlit application** (`app.py` + `utils.py` + `prompts.py` + `sample_reports.py`) that implements this complete Medical Report Simplifier. Use the **OpenAI Python SDK** with **GPT-4o** for all AI processing. The app should be polished with custom CSS theming, accessible, medically responsible, and genuinely useful. Prioritize the patient experience above all — every design decision should reduce anxiety and increase understanding.

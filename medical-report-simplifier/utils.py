import json
import re
import base64
from io import BytesIO

from openai import OpenAI
import pdfplumber
from docx import Document


# ---------------------------------------------------------------------------
# OpenAI API helpers
# ---------------------------------------------------------------------------

def call_openai(api_key: str, system_prompt: str, user_content: str) -> dict:
    """Call GPT-4o with JSON mode and return parsed response."""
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
    return json.loads(response.choices[0].message.content)


def call_openai_with_image(
    api_key: str,
    system_prompt: str,
    base64_image: str,
    media_type: str = "image/png",
) -> dict:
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
                        "image_url": {
                            "url": f"data:{media_type};base64,{base64_image}"
                        },
                    },
                    {
                        "type": "text",
                        "text": "Extract all medical data from this report image.",
                    },
                ],
            },
        ],
    )
    return json.loads(response.choices[0].message.content)


# ---------------------------------------------------------------------------
# File handling
# ---------------------------------------------------------------------------

def extract_text_from_upload(uploaded_file) -> tuple:
    """
    Extract text from an uploaded file.

    Returns (text, None) for text-based files.
    Returns (None, (base64_string, media_type)) for images.
    """
    name = uploaded_file.name.lower()

    if name.endswith(".txt"):
        return uploaded_file.read().decode("utf-8"), None

    if name.endswith(".pdf"):
        parts = []
        with pdfplumber.open(BytesIO(uploaded_file.read())) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    parts.append(text)
        full_text = "\n".join(parts)
        if not full_text.strip():
            raise ValueError(
                "Could not extract text from this PDF. "
                "It may be a scanned image — try uploading as PNG/JPG instead."
            )
        return full_text, None

    if name.endswith(".docx"):
        doc = Document(BytesIO(uploaded_file.read()))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip()), None

    if name.endswith((".png", ".jpg", ".jpeg")):
        b64 = base64.b64encode(uploaded_file.read()).decode("utf-8")
        media = "image/png" if name.endswith(".png") else "image/jpeg"
        return None, (b64, media)

    raise ValueError(f"Unsupported file type: {uploaded_file.name}")


# ---------------------------------------------------------------------------
# Numeric parsing for gauge rendering
# ---------------------------------------------------------------------------

def parse_numeric(s: str) -> float | None:
    """Extract the first numeric value from a string like '14.2 g/dL'."""
    if not s:
        return None
    match = re.search(r"[\d.]+", str(s))
    if match:
        try:
            return float(match.group())
        except ValueError:
            return None
    return None


def parse_reference_range(s: str) -> tuple[float, float] | None:
    """
    Parse a reference range string into (low, high).

    Handles: '13.5-17.5', '13.5 - 17.5', '<200', '>40'
    """
    if not s:
        return None
    s = str(s).strip()

    # Range: "13.5-17.5" or "13.5 - 17.5"
    m = re.match(r"([\d.]+)\s*[-\u2013\u2014]\s*([\d.]+)", s)
    if m:
        return float(m.group(1)), float(m.group(2))

    # Upper bound only: "<200"
    m = re.match(r"<\s*([\d.]+)", s)
    if m:
        return 0.0, float(m.group(1))

    # Lower bound only: ">40"
    m = re.match(r">\s*([\d.]+)", s)
    if m:
        low = float(m.group(1))
        return low, low * 2.5

    return None


# ---------------------------------------------------------------------------
# Visual gauge
# ---------------------------------------------------------------------------

def render_gauge(value: float, ref_low: float, ref_high: float, status: str) -> str:
    """Return an HTML string for an inline reference-range gauge bar."""
    span = ref_high - ref_low
    if span <= 0:
        return ""

    padding = span * 0.5
    display_min = ref_low - padding
    display_max = ref_high + padding
    total = display_max - display_min

    position_pct = max(0, min(100, (value - display_min) / total * 100))
    ref_low_pct = (ref_low - display_min) / total * 100
    ref_high_pct = (ref_high - display_min) / total * 100

    color_map = {
        "normal": "#16A34A",
        "low": "#F59E0B",
        "high": "#F59E0B",
        "abnormal": "#DC2626",
    }
    color = color_map.get(status, "#64748B")

    return f"""
    <div style="position:relative;height:28px;background:#f1f5f9;border-radius:14px;
                margin:8px 0;overflow:hidden;">
        <div style="position:absolute;left:{ref_low_pct:.1f}%;
                     width:{ref_high_pct - ref_low_pct:.1f}%;
                     height:100%;background:#d1fae5;border-radius:14px;"></div>
        <div style="position:absolute;left:{position_pct:.1f}%;top:50%;
                     transform:translate(-50%,-50%);width:16px;height:16px;
                     background:{color};border:3px solid white;border-radius:50%;
                     box-shadow:0 1px 4px rgba(0,0,0,0.2);z-index:2;"></div>
    </div>
    <div style="display:flex;justify-content:space-between;font-size:12px;
                color:#64748b;padding:0 4px;">
        <span>{ref_low}</span>
        <span style="font-style:italic">Reference Range</span>
        <span>{ref_high}</span>
    </div>
    """

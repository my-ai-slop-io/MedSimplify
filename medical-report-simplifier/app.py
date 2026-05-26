import json
import concurrent.futures

import anthropic as _anthropic
import streamlit as st
from openai import (
    AuthenticationError,
    RateLimitError,
    APIStatusError,
    APIConnectionError,
    OpenAIError,
)

from agent import MedicalReportAgent

from utils import (
    call_openai,
    call_openai_with_image,
    extract_text_from_upload,
    render_gauge,
    parse_numeric,
    parse_reference_range,
)
from prompts import EXTRACTION_PROMPT, SIMPLIFICATION_PROMPT, GLOSSARY_PROMPT
from sample_reports import SAMPLES

# ── Page Config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="MedSimplify \u2014 Medical Report Simplifier",
    page_icon="\U0001fa7a",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Nunito:wght@600;700;800&family=Source+Sans+3:ital,wght@0,400;0,600;1,400&display=swap');

    html, body, [class*="css"] {
        font-family: 'Source Sans 3', -apple-system, BlinkMacSystemFont, sans-serif;
        line-height: 1.6;
    }
    h1, h2, h3, h4, h5, h6,
    [data-testid="stHeading"] * {
        font-family: 'Nunito', sans-serif !important;
    }
    .block-container {
        max-width: 820px;
        padding-top: 2rem;
    }
    div[data-testid="stAlert"] {
        border-radius: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Session State Defaults ───────────────────────────────────────────────────

for _key, _default in {
    "extracted_data": None,
    "simplified_report": None,
    "glossary": None,
    "balloons_shown": False,
}.items():
    if _key not in st.session_state:
        st.session_state[_key] = _default

# ── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("\u2699\ufe0f Settings")

    mode = st.radio(
        "Analysis Mode",
        ["\U0001f916 Claude Agent", "\u26a1 OpenAI Pipeline"],
        help=(
            "**Claude Agent** uses an agentic tool-use loop with adaptive reasoning "
            "for deeper cross-finding analysis.\n\n"
            "**OpenAI Pipeline** is the classic 3-stage approach."
        ),
    )
    use_agent = mode.startswith("\U0001f916")

    st.divider()

    if use_agent:
        api_key = st.text_input(
            "Anthropic API Key",
            type="password",
            key="anthropic_api_key",
            help="Your key is stored in memory only and never saved to disk.",
        ).strip()
        st.markdown("[Get an API key \u2192](https://console.anthropic.com/)")
        claude_model = st.selectbox(
            "Model",
            ["claude-opus-4-6", "claude-sonnet-4-6"],
            help="Opus is most capable; Sonnet is faster and lower cost.",
        )
    else:
        api_key = st.text_input(
            "OpenAI API Key",
            type="password",
            key="openai_api_key",
            help="Your key is stored in memory only and never saved to disk.",
        ).strip()
        st.markdown("[Get an API key \u2192](https://platform.openai.com/api-keys)")
        claude_model = None

    st.divider()
    st.markdown("**\U0001f512 Privacy**")
    st.caption(
        "Your reports are sent to the AI provider\u2019s API for processing. "
        "We recommend removing personal identifiers before pasting. "
        "Your API key is stored in session memory only \u2014 never written to disk."
    )

# ── Main Content u2500────────────────────────────────────────────────────────

st.title("\U0001fa7a MedSimplify")
st.markdown(
    "Upload or paste your medical report and get a clear, patient-friendly "
    "explanation. No medical jargon \u2014 just plain language you can understand."
)

if not api_key:
    provider = "Anthropic" if use_agent else "OpenAI"
    st.info(f"Enter your {provider} API key in the sidebar to get started.")

# ── Input Section ────────────────────────────────────────────────────────────

_text_to_analyze = None
_image_to_analyze = None

tab_paste, tab_upload, tab_sample = st.tabs(
    ["\U0001f4dd Paste Text", "\U0001f4ce Upload File", "\U0001f9ea Try a Sample"]
)

with tab_paste:
    paste_text = st.text_area(
        "Paste your medical report here",
        height=200,
        placeholder="Paste lab results, radiology reports, pathology findings\u2026",
    )
    if st.button(
        "Analyze Report", key="btn_paste", disabled=not api_key, type="primary"
    ):
        if paste_text.strip():
            _text_to_analyze = paste_text
        else:
            st.warning("Please enter your medical report text.")

with tab_upload:
    uploaded = st.file_uploader(
        "Upload a report file",
        type=["pdf", "txt", "docx", "png", "jpg", "jpeg"],
    )
    if uploaded:
        if st.button(
            "Analyze Report",
            key="btn_upload",
            disabled=not api_key,
            type="primary",
        ):
            try:
                text, img = extract_text_from_upload(uploaded)
                _text_to_analyze = text
                _image_to_analyze = img
            except ValueError as e:
                st.warning(str(e))
    else:
        st.caption("Supported formats: PDF, TXT, DOCX, PNG, JPG")

with tab_sample:
    st.markdown("Try with a sample report:")
    cols = st.columns(2)
    for i, (name, report) in enumerate(SAMPLES.items()):
        with cols[i % 2]:
            if st.button(
                name,
                key=f"sample_{i}",
                disabled=not api_key,
                use_container_width=True,
            ):
                _text_to_analyze = report

# ── Pipeline Execution ───────────────────────────────────────────────────────

if _text_to_analyze or _image_to_analyze:
    # Clear stale results
    st.session_state.extracted_data = None
    st.session_state.simplified_report = None
    st.session_state.glossary = None
    st.session_state.balloons_shown = False

    try:
        with st.status("Analyzing your report\u2026", expanded=True) as status:

            if use_agent:
                # ── Claude Agent path ────────────────────────────────────────
                def _progress(msg: str) -> None:
                    st.write(f"\U0001f52c {msg}")

                agent = MedicalReportAgent(api_key=api_key, model=claude_model)

                if _image_to_analyze:
                    agent_report = agent.analyze_with_image(
                        base64_image=_image_to_analyze[0],
                        media_type=_image_to_analyze[1],
                        progress_callback=_progress,
                    )
                else:
                    agent_report = agent.analyze(
                        report_text=_text_to_analyze,
                        progress_callback=_progress,
                    )

                extracted, simplified, glossary_data = agent_report.to_display_dict()

            else:
                # ── OpenAI Pipeline path (classic) ───────────────────────────
                st.write("\U0001f52c Reading your report and identifying findings\u2026")

                # Stage 1 — extraction
                if _image_to_analyze:
                    extracted = call_openai_with_image(
                        api_key,
                        EXTRACTION_PROMPT,
                        _image_to_analyze[0],
                        _image_to_analyze[1],
                    )
                else:
                    extracted = call_openai(
                        api_key, EXTRACTION_PROMPT, _text_to_analyze
                    )

                st.write("\U0001f4ac Writing your plain-language explanation\u2026")

                # Stage 2 & 3 — parallel
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    future_simplify = pool.submit(
                        call_openai,
                        api_key,
                        SIMPLIFICATION_PROMPT,
                        json.dumps(extracted),
                    )
                    term_names = [
                        f["name"] for f in extracted.get("findings", [])
                    ]
                    future_glossary = pool.submit(
                        call_openai,
                        api_key,
                        GLOSSARY_PROMPT,
                        json.dumps(term_names),
                    )
                    simplified = future_simplify.result()
                    glossary_data = future_glossary.result()

            st.session_state.extracted_data = extracted
            st.session_state.simplified_report = simplified
            st.session_state.glossary = glossary_data

            st.write("\u2705 Done!")
            status.update(
                label="Analysis complete!", state="complete", expanded=False
            )

    except _anthropic.AuthenticationError:
        st.error(
            "\u274c Invalid Anthropic API key. Please check your key in the sidebar."
        )
    except _anthropic.RateLimitError:
        st.error(
            "\u23f3 Anthropic rate limit reached. Please wait a moment and try again."
        )
    except _anthropic.APIStatusError as e:
        st.error(
            f"\u26a0\ufe0f Anthropic API error: {e.message}. Please try again shortly."
        )
    except _anthropic.APIConnectionError:
        st.error(
            "\U0001f310 Could not connect to Anthropic. "
            "Check your internet connection and try again."
        )
    except AuthenticationError:
        st.error(
            "\u274c Invalid OpenAI API key. Please check your key in the sidebar."
        )
    except RateLimitError:
        st.error(
            "\u23f3 OpenAI rate limit reached. Please wait a moment and try again."
        )
    except APIStatusError as e:
        st.error(
            f"\u26a0\ufe0f OpenAI service error: {e.message}. "
            "Please try again shortly."
        )
    except APIConnectionError as e:
        st.error(
            f"\U0001f310 Could not connect to OpenAI: {e.message}. "
            "Check your internet connection or try again shortly."
        )
    except json.JSONDecodeError:
        st.error(
            "\U0001f504 The AI returned an unexpected format. "
            "Please try again."
        )
    except OpenAIError as e:
        st.error(f"\u26a0\ufe0f OpenAI error: {e}")
    except Exception as e:
        st.error(f"Something went wrong ({type(e).__name__}): {e}")

# ── Results Display ──────────────────────────────────────────────────────────

if st.session_state.get("simplified_report"):
    extracted = st.session_state.extracted_data
    simplified = st.session_state.simplified_report
    glossary = st.session_state.glossary

    findings = extracted.get("findings", [])
    abnormal_count = sum(
        1
        for f in findings
        if f.get("status") not in ("normal", "unknown")
    )
    summary_text = simplified.get("summary", "")

    st.divider()

    # ── Summary Card ─────────────────────────────────────────────────────
    if abnormal_count == 0:
        st.success(f"**Report Overview**\n\n{summary_text}")
        if not st.session_state.balloons_shown:
            st.balloons()
            st.session_state.balloons_shown = True
    elif abnormal_count <= 2:
        st.warning(f"**Report Overview**\n\n{summary_text}")
    else:
        st.error(f"**Report Overview**\n\n{summary_text}")

    st.divider()

    # ── Findings Breakdown ───────────────────────────────────────────────
    st.header("Your Results Explained")
    explained = simplified.get("explained_findings", [])

    if explained:
        for finding in explained:
            f_status = finding.get("status", "unknown")
            icon = {
                "normal": "\u2705",
                "high": "\u2b06\ufe0f",
                "low": "\u2b07\ufe0f",
                "abnormal": "\u26a0\ufe0f",
            }.get(f_status, "\u2139\ufe0f")
            simple_name = finding.get(
                "simple_name", finding.get("original_name", "")
            )

            with st.expander(
                f"{icon} {simple_name}", expanded=(f_status != "normal")
            ):
                st.caption(finding.get("original_name", ""))

                # Value + badge
                col_val, col_badge = st.columns([3, 1])
                with col_val:
                    val_str = finding.get("value", "")
                    ref_str = finding.get("reference_range", "")
                    parts = []
                    if val_str:
                        parts.append(f"**Value:** {val_str}")
                    if ref_str:
                        parts.append(f"**Range:** {ref_str}")
                    if parts:
                        st.markdown(" &nbsp;|&nbsp; ".join(parts))

                with col_badge:
                    badge_colors = {
                        "normal": "#16A34A",
                        "high": "#F59E0B",
                        "low": "#F59E0B",
                        "abnormal": "#DC2626",
                    }
                    badge_labels = {
                        "normal": "Normal \u2713",
                        "high": "High \u2191",
                        "low": "Low \u2193",
                        "abnormal": "Abnormal",
                    }
                    bc = badge_colors.get(f_status, "#64748B")
                    bl = badge_labels.get(f_status, f_status.capitalize())
                    st.markdown(
                        f'<span style="background:{bc};color:white;'
                        f"padding:3px 10px;border-radius:12px;"
                        f'font-size:13px;font-weight:600;">{bl}</span>',
                        unsafe_allow_html=True,
                    )

                # Visual gauge
                val_num = parse_numeric(finding.get("value", ""))
                ref = parse_reference_range(finding.get("reference_range", ""))
                if val_num is not None and ref is not None:
                    st.markdown(
                        render_gauge(val_num, ref[0], ref[1], f_status),
                        unsafe_allow_html=True,
                    )

                # Explanations
                if finding.get("what_it_means"):
                    st.markdown(
                        f"**What this measures:** {finding['what_it_means']}"
                    )
                if finding.get("your_result"):
                    st.markdown(
                        f"**Your result:** {finding['your_result']}"
                    )
    else:
        st.info("No individual findings to display for this report type.")

    st.divider()

    # ── Action Items ─────────────────────────────────────────────────────
    actions = simplified.get("action_items", [])
    if actions:
        st.header("Next Steps")
        for item in actions:
            st.markdown(f"- {item}")
        st.divider()

    # ── Glossary ─────────────────────────────────────────────────────────
    glossary_terms = []
    if isinstance(glossary, dict):
        glossary_terms = glossary.get("terms", glossary.get("glossary", []))

    if glossary_terms:
        with st.expander("\U0001f4d6 Medical Terms Glossary"):
            for term in glossary_terms:
                st.markdown(
                    f"**{term.get('term', '')}** "
                    f"*({term.get('pronunciation', '')})*"
                )
                st.markdown(term.get("simple_definition", ""))
                if term.get("analogy"):
                    st.caption(f"\U0001f4a1 {term['analogy']}")
                st.markdown("---")
        st.divider()

    # ── Reassurance + Disclaimer ─────────────────────────────────────────
    reassurance = simplified.get("reassurance_note", "")
    if reassurance:
        st.info(reassurance)

    disclaimer = simplified.get(
        "medical_disclaimer",
        "This tool provides educational explanations only. It is not a "
        "substitute for professional medical advice, diagnosis, or treatment. "
        "Always consult your healthcare provider about your results.",
    )
    st.caption(disclaimer)

    st.divider()

    # ── Actions Row ──────────────────────────────────────────────────────
    col_start, col_copy = st.columns(2)
    with col_start:
        if st.button(
            "\U0001f504 Start Over", use_container_width=True
        ):
            for key in [
                "extracted_data",
                "simplified_report",
                "glossary",
                "balloons_shown",
            ]:
                st.session_state[key] = None
            st.rerun()
    with col_copy:
        with st.expander("\U0001f4cb Copy Summary"):
            st.code(summary_text, language=None)

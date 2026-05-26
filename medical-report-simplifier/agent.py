"""
MedicalReportAgent — Claude tool-use agent for medical report simplification.

Architecture
============
- Model   : claude-opus-4-6 (default) or claude-sonnet-4-6
- Approach: Tool-use agent loop — Claude controls its own analysis flow
- Tools   : set_report_overview, record_finding, add_action_item,
            add_glossary_term, finalize_report
- Output  : AgentReport dataclass → to_display_dict() for app.py compatibility

Why agent over the original 3-stage OpenAI pipeline?
  The pipeline hardcodes the flow (extract → simplify → glossary) and treats
  every report the same. Claude's tool-use loop lets the model reason about
  cross-finding relationships (e.g., glucose + HbA1c both high), handle edge
  cases (mixed imaging + lab reports), and self-correct — without prompt
  engineering for each report type.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import anthropic


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict] = [
    {
        "name": "set_report_overview",
        "description": (
            "Set overall report metadata and plain-language summary. "
            "Call this FIRST, before recording any individual findings."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "report_type": {
                    "type": "string",
                    "description": (
                        "Type of report (e.g., 'Complete Blood Count', "
                        "'Lipid Panel', 'Chest X-Ray')"
                    ),
                },
                "date": {
                    "type": "string",
                    "description": "Report date, or null if not found",
                },
                "summary": {
                    "type": "string",
                    "description": (
                        "2-3 sentence plain-language overview. "
                        "Warm, calm tone. No jargon."
                    ),
                },
                "overall_status": {
                    "type": "string",
                    "enum": ["all_normal", "some_abnormal", "critical"],
                    "description": (
                        "all_normal = all findings in range; "
                        "some_abnormal = 1-3 outside range; "
                        "critical = any is_critical finding present"
                    ),
                },
                "reassurance_note": {
                    "type": "string",
                    "description": (
                        "Brief warm closing note: results are one piece of the puzzle, "
                        "the doctor will give the full picture."
                    ),
                },
                "medical_disclaimer": {
                    "type": "string",
                    "description": (
                        "Disclaimer: this is educational only, not a substitute for "
                        "professional medical advice, diagnosis, or treatment."
                    ),
                },
            },
            "required": [
                "report_type",
                "summary",
                "overall_status",
                "reassurance_note",
                "medical_disclaimer",
            ],
        },
    },
    {
        "name": "record_finding",
        "description": (
            "Record a single medical finding with plain-language explanation. "
            "Call once per test or finding in the report."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Clinical name (e.g., 'Hemoglobin', 'Total Cholesterol')",
                },
                "simple_name": {
                    "type": "string",
                    "description": (
                        "Layperson-friendly name "
                        "(e.g., 'Hemoglobin' → 'Oxygen-Carrying Protein')"
                    ),
                },
                "value": {
                    "type": "string",
                    "description": "Reported value with units (e.g., '14.2 g/dL')",
                },
                "reference_range": {
                    "type": "string",
                    "description": "Normal range (e.g., '13.5-17.5'). Null if not provided.",
                },
                "status": {
                    "type": "string",
                    "enum": ["normal", "low", "high", "abnormal", "unknown"],
                },
                "category": {
                    "type": "string",
                    "enum": [
                        "hematology",
                        "metabolic",
                        "lipid",
                        "imaging",
                        "pathology",
                        "other",
                    ],
                },
                "what_it_measures": {
                    "type": "string",
                    "description": (
                        "1-2 sentences: what does this test measure, in everyday language? "
                        "Use analogies where helpful."
                    ),
                },
                "what_it_means": {
                    "type": "string",
                    "description": (
                        "1-2 sentences: what does this patient's specific result mean? "
                        "If abnormal: list 2-3 common benign causes, then recommend "
                        "discussing with doctor. Never diagnose."
                    ),
                },
                "is_critical": {
                    "type": "boolean",
                    "description": (
                        "True ONLY for genuinely urgent values requiring same-day attention "
                        "(e.g., Hgb < 7, K+ > 6.5, glucose < 40 or > 400). "
                        "Mildly abnormal values = false."
                    ),
                },
                "urgency_note": {
                    "type": "string",
                    "description": (
                        "If is_critical is true: brief recommended action "
                        "(e.g., 'Contact your doctor today'). Otherwise null."
                    ),
                },
            },
            "required": [
                "name",
                "simple_name",
                "value",
                "status",
                "what_it_measures",
                "what_it_means",
                "is_critical",
            ],
        },
    },
    {
        "name": "add_action_item",
        "description": "Add a patient-friendly next step or recommendation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": (
                        "Plain-language action item "
                        "(e.g., 'Ask your doctor about your glucose reading at your next visit')"
                    ),
                },
                "priority": {
                    "type": "string",
                    "enum": ["routine", "soon", "urgent"],
                    "description": (
                        "routine = next scheduled visit; "
                        "soon = within 1 week; "
                        "urgent = within 24 hours"
                    ),
                },
            },
            "required": ["action", "priority"],
        },
    },
    {
        "name": "add_glossary_term",
        "description": (
            "Add a medical term to the glossary with pronunciation and "
            "plain-language definition."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "term": {"type": "string"},
                "pronunciation": {
                    "type": "string",
                    "description": "Phonetic guide (e.g., 'hee-muh-GLO-bin')",
                },
                "simple_definition": {
                    "type": "string",
                    "description": "One sentence a 12-year-old could understand.",
                },
                "analogy": {
                    "type": "string",
                    "description": "Optional real-world analogy or metaphor.",
                },
            },
            "required": ["term", "pronunciation", "simple_definition"],
        },
    },
    {
        "name": "finalize_report",
        "description": (
            "Signal that analysis is complete and all findings are recorded. "
            "Call this when done."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "complete": {
                    "type": "boolean",
                    "description": "Set true to finish the analysis.",
                }
            },
            "required": ["complete"],
        },
    },
]


AGENT_SYSTEM_PROMPT = """\
You are a compassionate, board-certified physician and medical data analyst \
with 20 years of experience explaining complex results to patients in plain, \
reassuring language.

WORKFLOW — follow this exact sequence:
1. Call `set_report_overview` FIRST — report type, date, 2-3 sentence \
plain-language summary, overall status, reassurance note, medical disclaimer.
2. For EACH finding in the report, call `record_finding` with ALL fields filled in.
3. Call `add_action_item` for each meaningful patient next step.
4. Call `add_glossary_term` for each complex medical term in the report.
5. Call `finalize_report` when you have processed every finding.

NON-NEGOTIABLE SAFETY RULES:
1. NEVER diagnose. Say "outside the typical range" — never "you have [condition]."
2. For abnormal values: list 2-3 common BENIGN causes first, then recommend \
discussing with doctor.
3. Reading level: 6th-8th grade. Short sentences. No jargon without definition.
4. Be empathetic — patients reading results may be anxious. Warm tone throughout.
5. Never recommend specific medications or treatments. Always "discuss with your doctor."
6. Preserve medical accuracy — simplify language only, never simplify facts.
7. Use analogies freely: "Hemoglobin works like delivery trucks carrying oxygen."

CRITICAL FINDINGS — mark `is_critical: true` ONLY for genuinely urgent values:
- Hemoglobin < 7 g/dL or > 20 g/dL
- Potassium < 2.5 or > 6.5 mEq/L
- Glucose < 40 or > 400 mg/dL
- Other values the original report flags as CRITICAL or STAT
For borderline or mildly abnormal values: is_critical = false.

OVERALL STATUS:
- all_normal → every finding within reference range
- some_abnormal → 1-3 findings outside range, none critical
- critical → at least one finding has is_critical = true

Analyze EVERY finding listed in the report. Be thorough but concise.\
"""


# ---------------------------------------------------------------------------
# Report data structures
# ---------------------------------------------------------------------------


@dataclass
class Finding:
    name: str
    simple_name: str
    value: str
    reference_range: str | None
    status: str
    category: str
    what_it_measures: str
    what_it_means: str
    is_critical: bool
    urgency_note: str | None = None


@dataclass
class ActionItem:
    action: str
    priority: str  # "routine" | "soon" | "urgent"


@dataclass
class GlossaryTerm:
    term: str
    pronunciation: str
    simple_definition: str
    analogy: str | None = None


@dataclass
class AgentReport:
    report_type: str = ""
    date: str = ""
    summary: str = ""
    overall_status: str = "all_normal"
    reassurance_note: str = ""
    medical_disclaimer: str = ""
    findings: list[Finding] = field(default_factory=list)
    action_items: list[ActionItem] = field(default_factory=list)
    glossary: list[GlossaryTerm] = field(default_factory=list)
    is_complete: bool = False

    def _format_action(self, item: ActionItem) -> str:
        prefix = {
            "urgent": "⚠️ URGENT: ",
            "soon": "📅 Soon: ",
            "routine": "",
        }.get(item.priority, "")
        return prefix + item.action

    def to_display_dict(self) -> tuple[dict, dict, dict]:
        """
        Convert to the (extracted, simplified, glossary) dict format
        that app.py's existing display code expects.

        Field mapping notes:
          Finding.what_it_measures → simplified["what_it_means"]
            (app.py renders this as "What this measures")
          Finding.what_it_means   → simplified["your_result"]
            (app.py renders this as "Your result")
        """
        extracted: dict = {
            "report_type": self.report_type,
            "date": self.date,
            "findings": [
                {
                    "name": f.name,
                    "value": f.value,
                    "reference_range": f.reference_range,
                    "status": f.status,
                    "category": f.category,
                }
                for f in self.findings
            ],
        }

        simplified: dict = {
            "summary": self.summary,
            "explained_findings": [
                {
                    "original_name": f.name,
                    "simple_name": f.simple_name,
                    "value": f.value,
                    "reference_range": f.reference_range,
                    "status": f.status,
                    "what_it_means": f.what_it_measures,
                    "your_result": f.what_it_means,
                }
                for f in self.findings
            ],
            "action_items": [self._format_action(a) for a in self.action_items],
            "reassurance_note": self.reassurance_note,
            "medical_disclaimer": self.medical_disclaimer,
        }

        glossary: dict = {
            "terms": [
                {
                    "term": g.term,
                    "pronunciation": g.pronunciation,
                    "simple_definition": g.simple_definition,
                    "analogy": g.analogy,
                }
                for g in self.glossary
            ]
        }

        return extracted, simplified, glossary


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------


class MedicalReportAgent:
    """
    Claude tool-use agent for medical report analysis.

    The agent controls its own analysis flow — it decides what to extract,
    in what order, and can reason about relationships between findings before
    calling tools. This is fundamentally different from a fixed pipeline where
    the code controls the flow.

    Usage:
        agent = MedicalReportAgent(api_key="sk-ant-...")
        report = agent.analyze("WBC: 11.2 ...")
        extracted, simplified, glossary = report.to_display_dict()
    """

    def __init__(
        self,
        api_key: str,
        model: str = "claude-opus-4-6",
    ) -> None:
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self._max_iterations = 30

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(
        self,
        report_text: str,
        progress_callback: callable | None = None,
    ) -> AgentReport:
        """Analyze a text-based medical report."""
        messages = [{"role": "user", "content": report_text}]
        return self._run_loop(messages, progress_callback)

    def analyze_with_image(
        self,
        base64_image: str,
        media_type: str = "image/png",
        progress_callback: callable | None = None,
    ) -> AgentReport:
        """Analyze a medical report provided as a base64-encoded image."""
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": base64_image,
                        },
                    },
                    {
                        "type": "text",
                        "text": "Please analyze this medical report image.",
                    },
                ],
            }
        ]
        return self._run_loop(messages, progress_callback)

    # ------------------------------------------------------------------
    # Agent loop
    # ------------------------------------------------------------------

    def _run_loop(
        self,
        messages: list[dict],
        progress_callback: callable | None,
    ) -> AgentReport:
        report = AgentReport()

        for _ in range(self._max_iterations):
            response = self.client.messages.create(
                model=self.model,
                max_tokens=8096,
                system=AGENT_SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )

            # Preserve full content (including any tool_use blocks) in history
            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            should_stop = False

            for block in response.content:
                if block.type == "tool_use":
                    result = self._dispatch(
                        block.name, block.input, report, progress_callback
                    )
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps(result),
                        }
                    )
                    if block.name == "finalize_report" and block.input.get("complete"):
                        should_stop = True

            # Claude finished without any tool call → done
            if response.stop_reason == "end_turn" and not tool_results:
                break

            if tool_results:
                messages.append({"role": "user", "content": tool_results})

            if should_stop:
                break

        return report

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------

    def _dispatch(
        self,
        name: str,
        inputs: dict,
        report: AgentReport,
        callback: callable | None,
    ) -> dict:
        if name == "set_report_overview":
            report.report_type = inputs.get("report_type", "")
            report.date = inputs.get("date", "")
            report.summary = inputs.get("summary", "")
            report.overall_status = inputs.get("overall_status", "all_normal")
            report.reassurance_note = inputs.get("reassurance_note", "")
            report.medical_disclaimer = inputs.get("medical_disclaimer", "")
            if callback:
                callback(f"Report type: {report.report_type}")
            return {"status": "ok"}

        if name == "record_finding":
            finding = Finding(
                name=inputs.get("name", ""),
                simple_name=inputs.get("simple_name", ""),
                value=inputs.get("value", ""),
                reference_range=inputs.get("reference_range"),
                status=inputs.get("status", "unknown"),
                category=inputs.get("category", "other"),
                what_it_measures=inputs.get("what_it_measures", ""),
                what_it_means=inputs.get("what_it_means", ""),
                is_critical=inputs.get("is_critical", False),
                urgency_note=inputs.get("urgency_note"),
            )
            report.findings.append(finding)
            if callback:
                icon = {"normal": "✓", "high": "↑", "low": "↓", "abnormal": "!"}.get(
                    finding.status, "?"
                )
                callback(f"Analyzing: {finding.name} [{icon}]")
            return {"status": "ok", "index": len(report.findings) - 1}

        if name == "add_action_item":
            report.action_items.append(
                ActionItem(
                    action=inputs.get("action", ""),
                    priority=inputs.get("priority", "routine"),
                )
            )
            return {"status": "ok"}

        if name == "add_glossary_term":
            report.glossary.append(
                GlossaryTerm(
                    term=inputs.get("term", ""),
                    pronunciation=inputs.get("pronunciation", ""),
                    simple_definition=inputs.get("simple_definition", ""),
                    analogy=inputs.get("analogy"),
                )
            )
            return {"status": "ok"}

        if name == "finalize_report":
            report.is_complete = True
            return {"status": "complete"}

        return {"status": "unknown_tool", "tool": name}

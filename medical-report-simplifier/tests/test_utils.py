"""Unit tests for the pure functions in medical-report-simplifier/utils.py.

Scope: parse_numeric, parse_reference_range, render_gauge.

These three are the pure, deterministic utility functions in the codebase.
They have no I/O, no network, no LLM call — which makes them the natural
starting point for a unit-test suite. The remaining functions (call_openai,
call_openai_with_image, extract_text_from_upload) require either live API
access or fixture file objects and are out of scope for this initial pass.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make the parent package importable without installing the project.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from utils import parse_numeric, parse_reference_range, render_gauge


class TestParseNumeric:
    """parse_numeric must extract the first numeric value from a string."""

    def test_extracts_simple_float(self):
        assert parse_numeric("14.2 g/dL") == 14.2

    def test_extracts_integer(self):
        assert parse_numeric("245 x10^3/uL") == 245.0

    def test_extracts_with_leading_text(self):
        assert parse_numeric("WBC 11.2") == 11.2

    def test_returns_none_for_empty_string(self):
        assert parse_numeric("") is None

    def test_returns_none_for_none(self):
        assert parse_numeric(None) is None

    def test_returns_none_for_narrative_text(self):
        assert parse_numeric("within normal limits") is None

    def test_handles_decimal_only(self):
        assert parse_numeric("0.85") == 0.85


class TestParseReferenceRange:
    """parse_reference_range must handle the three supported patterns."""

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("13.5-17.5", (13.5, 17.5)),
            ("13.5 - 17.5", (13.5, 17.5)),
            ("40-70", (40.0, 70.0)),
        ],
    )
    def test_explicit_range(self, raw, expected):
        assert parse_reference_range(raw) == expected

    def test_upper_bound_only(self):
        assert parse_reference_range("<200") == (0.0, 200.0)

    def test_upper_bound_with_space(self):
        assert parse_reference_range("< 200") == (0.0, 200.0)

    def test_lower_bound_only(self):
        assert parse_reference_range(">40") == (40.0, 100.0)

    def test_returns_none_for_freeform_text(self):
        assert parse_reference_range("see report") is None

    def test_returns_none_for_empty(self):
        assert parse_reference_range("") is None

    def test_handles_en_dash(self):
        assert parse_reference_range("13.5–17.5") == (13.5, 17.5)


class TestRenderGauge:
    """render_gauge must return HTML with the right status colour."""

    def test_normal_status_uses_green(self):
        html = render_gauge(14.2, 13.5, 17.5, "normal")
        assert "#16A34A" in html
        assert "position:relative" in html

    def test_high_status_uses_amber(self):
        html = render_gauge(11.2, 4.5, 11.0, "high")
        assert "#F59E0B" in html

    def test_low_status_uses_amber(self):
        html = render_gauge(3.0, 4.5, 11.0, "low")
        assert "#F59E0B" in html

    def test_abnormal_status_uses_red(self):
        html = render_gauge(232.0, 0.0, 200.0, "abnormal")
        assert "#DC2626" in html

    def test_unknown_status_uses_slate_default(self):
        html = render_gauge(50.0, 0.0, 100.0, "mystery")
        assert "#64748B" in html

    def test_zero_span_returns_empty_string(self):
        assert render_gauge(5.0, 10.0, 10.0, "normal") == ""

    def test_renders_reference_range_labels(self):
        html = render_gauge(14.2, 13.5, 17.5, "normal")
        assert "13.5" in html
        assert "17.5" in html
        assert "Reference Range" in html

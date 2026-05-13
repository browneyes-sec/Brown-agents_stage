"""Management layer: agent suite assessment, orchestration helpers, runbooks.

This package sits above the orchestrator and below the CLI. It owns the
mapping between *operations* (the three recommended workflows) and *agent
suites* (curated chains with tool bindings).

Operations:

  * `osint`       — passive OSINT and enrichment
  * `validation`  — authorized perimeter/web validation planning (dry-run by default)
  * `triage`      — defensive detection, triage, and reporting workflow

Use `SuiteAssessor` to recommend a suite for a given operation, or
`SuiteRunner` to take an assembled DTP packet end-to-end.
"""
from __future__ import annotations

from .assessor import (
    OPERATION_DESCRIPTIONS,
    SuiteAssessment,
    SuiteAssessor,
    SuiteSpec,
    available_operations,
    default_suites,
)
from .runner import SuiteRunner, SuiteRunResult

__all__ = [
    "OPERATION_DESCRIPTIONS",
    "SuiteAssessment",
    "SuiteAssessor",
    "SuiteRunResult",
    "SuiteRunner",
    "SuiteSpec",
    "available_operations",
    "default_suites",
]

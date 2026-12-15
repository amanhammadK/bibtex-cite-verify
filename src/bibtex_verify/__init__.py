"""Offline BibTeX and Markdown/LaTeX citation auditor."""

from __future__ import annotations

__version__ = "0.1.0"

from .auditor import AuditConfig, audit_documents, audit_files, audit_texts
from .citations import (
    extract_latex_citations,
    extract_manuscript_citations,
    extract_markdown_citations,
)
from .formatter import FormatConfig, diff_bibtex_text, format_bibtex_file, format_bibtex_text
from .models import (
    AuditResult,
    BibDocument,
    BibEntry,
    BibField,
    CitationRef,
    Diagnostic,
    ManuscriptCitations,
    Severity,
)
from .parser import parse_bibtex_file, parse_bibtex_text

__all__ = [
    "AuditConfig",
    "AuditResult",
    "BibDocument",
    "BibEntry",
    "BibField",
    "CitationRef",
    "Diagnostic",
    "FormatConfig",
    "ManuscriptCitations",
    "Severity",
    "__version__",
    "audit_documents",
    "audit_files",
    "audit_texts",
    "diff_bibtex_text",
    "extract_latex_citations",
    "extract_manuscript_citations",
    "extract_markdown_citations",
    "format_bibtex_file",
    "format_bibtex_text",
    "parse_bibtex_file",
    "parse_bibtex_text",
]

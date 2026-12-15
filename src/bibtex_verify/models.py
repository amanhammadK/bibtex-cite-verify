"""Core data models for bibtex_verify."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class Severity(str, Enum):
    """Severity level for audit diagnostics."""

    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class SourceLocation:
    """1-based line and column location in a source file."""

    file: str
    line: int
    column: int = 1

    def format(self) -> str:
        return f"{self.file}:{self.line}:{self.column}"


@dataclass(frozen=True)
class BibField:
    """A single field inside a BibTeX entry."""

    name: str
    value: str
    raw_value: str
    line: int
    column: int
    uses_concat: bool = False


@dataclass
class BibEntry:
    """A parsed BibTeX bibliography entry."""

    entry_type: str
    cite_key: str
    fields: dict[str, BibField]
    field_order: list[str]
    file: str
    line: int
    column: int

    def get(self, name: str, default: str = "") -> str:
        """Return resolved value of a field (case-insensitive) or default."""
        fld = self.fields.get(name.lower())
        return fld.value if fld is not None else default

    def has_nonempty(self, name: str) -> bool:
        """Return True if field exists and has non-whitespace content."""
        fld = self.fields.get(name.lower())
        return fld is not None and bool(fld.value.strip())


@dataclass(frozen=True)
class StringDef:
    """A @string macro declaration."""

    name: str
    value: str
    raw_value: str
    line: int
    column: int


@dataclass(frozen=True)
class PreambleDef:
    """A @preamble declaration."""

    value: str
    raw_value: str
    line: int
    column: int


@dataclass
class BibDocument:
    """Parsed contents of a single .bib file."""

    file: str
    entries: list[BibEntry] = field(default_factory=list)
    strings: dict[str, StringDef] = field(default_factory=dict)
    preambles: list[PreambleDef] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)


@dataclass(frozen=True)
class CitationRef:
    """A single citation occurrence extracted from a LaTeX or Markdown manuscript."""

    key: str
    file: str
    line: int
    column: int
    raw: str
    kind: str  # "latex" or "markdown"


@dataclass
class ManuscriptCitations:
    """Aggregated citation references extracted from manuscript files."""

    refs: list[CitationRef] = field(default_factory=list)
    files_scanned: list[str] = field(default_factory=list)
    has_nocite_all: bool = False

    @property
    def cited_keys(self) -> set[str]:
        return {ref.key for ref in self.refs}

    @property
    def cited_keys_lower(self) -> set[str]:
        return {ref.key.lower() for ref in self.refs}


@dataclass(frozen=True)
class Diagnostic:
    """A structured audit finding."""

    code: str
    severity: Severity
    message: str
    file: str
    line: int = 1
    column: int = 1
    cite_key: str | None = None
    field_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
            "file": self.file,
            "line": self.line,
            "column": self.column,
        }
        if self.cite_key is not None:
            data["cite_key"] = self.cite_key
        if self.field_name is not None:
            data["field"] = self.field_name
        return data


@dataclass
class AuditResult:
    """Complete result of auditing one or more .bib files and optional manuscripts."""

    bib_files: list[str]
    manuscript_files: list[str]
    documents: list[BibDocument]
    citations: ManuscriptCitations | None
    diagnostics: list[Diagnostic]

    @property
    def error_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == Severity.WARNING)

    @property
    def total_entries(self) -> int:
        return sum(len(doc.entries) for doc in self.documents)

    def has_failures(self, strict: bool = False) -> bool:
        if strict:
            return len(self.diagnostics) > 0
        return self.error_count > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "bib_files": self.bib_files,
            "manuscript_files": self.manuscript_files,
            "total_entries": self.total_entries,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }


def display_path(path: str | Path) -> str:
    """Return a clean string representation of a path."""
    return str(path)

"""Canonical BibTeX formatter with deterministic field ordering and normalization."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from pathlib import Path

from .models import BibDocument, BibEntry, BibField, Severity
from .parser import STANDARD_MONTH_MACROS, parse_bibtex_file, parse_bibtex_text

CANONICAL_FIELD_ORDER: tuple[str, ...] = (
    "author",
    "editor",
    "title",
    "booktitle",
    "journal",
    "series",
    "volume",
    "number",
    "pages",
    "year",
    "month",
    "publisher",
    "address",
    "organization",
    "school",
    "institution",
    "edition",
    "chapter",
    "doi",
    "eprint",
    "archiveprefix",
    "primaryclass",
    "arxiv",
    "isbn",
    "issn",
    "url",
    "note",
    "howpublished",
    "crossref",
)

_FIELD_RANK: dict[str, int] = {name: idx for idx, name in enumerate(CANONICAL_FIELD_ORDER)}
_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
_SINGLE_HYPHEN_PAGES_RE = re.compile(r"^(\d+)\s*-\s*(\d+)$")
_WS_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class FormatConfig:
    """Configuration options for canonical BibTeX formatting."""

    indent: int = 2
    sort_keys: bool = False
    normalize_doi: bool = True
    normalize_pages: bool = True
    trailing_comma: bool = False


def _collapse_ws(value: str) -> str:
    return _WS_RE.sub(" ", value.strip())


def _format_field_value(fld: BibField, cfg: FormatConfig) -> str:
    if fld.uses_concat:
        return _collapse_ws(fld.raw_value)

    raw_stripped = fld.raw_value.strip()
    if fld.name == "month" and raw_stripped.lower() in STANDARD_MONTH_MACROS:
        return raw_stripped.lower()

    val = _collapse_ws(fld.value)
    if cfg.normalize_doi and fld.name == "doi":
        val = _DOI_PREFIX_RE.sub("", val)
    elif cfg.normalize_pages and fld.name == "pages":
        match = _SINGLE_HYPHEN_PAGES_RE.match(val)
        if match:
            val = f"{match.group(1)}--{match.group(2)}"

    return "{" + val + "}"


def _ordered_fields(entry: BibEntry) -> list[BibField]:
    def sort_key(name: str) -> tuple[int, str]:
        return (_FIELD_RANK.get(name, len(CANONICAL_FIELD_ORDER)), name)

    return [entry.fields[name] for name in sorted(entry.fields.keys(), key=sort_key)]


def format_entry(entry: BibEntry, config: FormatConfig | None = None) -> str:
    """Format a single BibEntry into canonical BibTeX syntax."""
    cfg = config or FormatConfig()
    pad = " " * cfg.indent
    ordered = _ordered_fields(entry)

    if not ordered:
        return f"@{entry.entry_type}{{{entry.cite_key}}}"

    lines = [f"@{entry.entry_type}{{{entry.cite_key},"]
    for idx, fld in enumerate(ordered):
        formatted_val = _format_field_value(fld, cfg)
        comma = "," if (idx < len(ordered) - 1 or cfg.trailing_comma) else ""
        lines.append(f"{pad}{fld.name} = {formatted_val}{comma}")
    lines.append("}")
    return "\n".join(lines)


def format_document(doc: BibDocument, config: FormatConfig | None = None) -> str:
    """Format an entire BibDocument into canonical BibTeX text."""
    cfg = config or FormatConfig()
    blocks: list[str] = []

    for preamble in doc.preambles:
        blocks.append(f"@preamble{{{preamble.raw_value.strip()}}}")

    for sdef in doc.strings.values():
        blocks.append(f"@string{{{sdef.name.lower()} = {sdef.raw_value.strip()}}}")

    entries = list(doc.entries)
    if cfg.sort_keys:
        entries.sort(key=lambda e: e.cite_key.lower())

    for entry in entries:
        blocks.append(format_entry(entry, cfg))

    if not blocks:
        return ""
    return "\n\n".join(blocks) + "\n"


def format_bibtex_text(
    text: str,
    *,
    file: str = "<string>",
    config: FormatConfig | None = None,
) -> tuple[str, BibDocument]:
    """Parse and canonically format BibTeX source text.

    Raises ValueError if syntax errors prevent safe formatting.
    """
    doc = parse_bibtex_text(text, file=file)
    parse_errors = [d for d in doc.diagnostics if d.severity == Severity.ERROR]
    if parse_errors:
        first = parse_errors[0]
        raise ValueError(
            f"Cannot safely format '{file}' due to syntax error at "
            f"line {first.line}: {first.message}"
        )
    return format_document(doc, config=config), doc


def format_bibtex_file(
    path: str | Path,
    *,
    config: FormatConfig | None = None,
) -> tuple[str, str, bool]:
    """Read and format a .bib file. Returns (original_text, formatted_text, changed)."""
    file_path = Path(path)
    original = file_path.read_text(encoding="utf-8", errors="replace")
    doc = parse_bibtex_file(file_path)
    parse_errors = [d for d in doc.diagnostics if d.severity == Severity.ERROR]
    if parse_errors:
        first = parse_errors[0]
        raise ValueError(
            f"Cannot safely format '{file_path}' due to syntax error at "
            f"line {first.line}: {first.message}"
        )
    formatted = format_document(doc, config=config)
    return original, formatted, original != formatted


def diff_bibtex_text(original: str, formatted: str, file: str = "<string>") -> str:
    """Return a unified diff between original and formatted BibTeX text."""
    lines = difflib.unified_diff(
        original.splitlines(keepends=True),
        formatted.splitlines(keepends=True),
        fromfile=f"a/{file}",
        tofile=f"b/{file}",
    )
    return "".join(lines)

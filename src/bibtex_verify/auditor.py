"""Core auditing engine combining BibTeX syntax, schema, format, and manuscript checks."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import get_close_matches
from pathlib import Path

from .citations import extract_manuscript_citations
from .models import (
    AuditResult,
    BibDocument,
    BibEntry,
    Diagnostic,
    ManuscriptCitations,
    Severity,
)
from .parser import parse_bibtex_file, parse_bibtex_text
from .validators import (
    REQUIRED_FIELDS,
    normalize_title,
    title_similarity,
    validate_arxiv_id,
    validate_doi,
    validate_isbn,
    validate_url,
    validate_year,
)

_SINGLE_HYPHEN_PAGES_RE = re.compile(r"^\s*\d+\s*-\s*\d+\s*$")


@dataclass(frozen=True)
class AuditConfig:
    """Configuration options for the BibTeX auditor."""

    title_threshold: float = 0.85
    check_unused: bool = True
    include_narrative_md: bool = False
    ignore_codes: frozenset[str] = field(default_factory=frozenset)
    min_year: int = 1400
    max_year: int = 2100


def _is_arxiv_eprint(entry: BibEntry) -> bool:
    """Return True if an entry's eprint field represents an arXiv identifier."""
    prefix = (entry.get("archiveprefix") or entry.get("eprinttype")).strip().lower()
    if prefix:
        return prefix == "arxiv"
    # No explicit archiveprefix: default to arXiv when eprint is present
    return True


def _effective_has_field(
    entry: BibEntry,
    field_name: str,
    entries_by_key_lower: dict[str, BibEntry],
) -> bool:
    """Check if entry (or its crossref target) has a non-empty value for field_name."""
    if entry.has_nonempty(field_name):
        return True
    crossref = entry.get("crossref").strip().lower()
    if crossref and crossref != entry.cite_key.lower():
        parent = entries_by_key_lower.get(crossref)
        if parent is not None and parent.has_nonempty(field_name):
            return True
    return False


def audit_documents(
    documents: list[BibDocument],
    citations: ManuscriptCitations | None = None,
    config: AuditConfig | None = None,
) -> AuditResult:
    """Run all configured audit checks over parsed BibDocuments and optional citations."""
    cfg = config or AuditConfig()
    ignore = {c.upper() for c in cfg.ignore_codes}
    diagnostics: list[Diagnostic] = []

    all_entries: list[BibEntry] = []
    for doc in documents:
        diagnostics.extend(doc.diagnostics)
        all_entries.extend(doc.entries)

    # 1. Duplicate citation keys (exact and case-insensitive)
    seen_exact: dict[str, BibEntry] = {}
    seen_lower: dict[str, BibEntry] = {}
    entries_by_key_lower: dict[str, BibEntry] = {}

    for entry in all_entries:
        key = entry.cite_key
        key_lower = key.lower()
        if key in seen_exact:
            first = seen_exact[key]
            diagnostics.append(
                Diagnostic(
                    code="E201",
                    severity=Severity.ERROR,
                    message=(
                        f"Duplicate citation key '{key}' "
                        f"(first defined at {first.file}:{first.line})."
                    ),
                    file=entry.file,
                    line=entry.line,
                    column=entry.column,
                    cite_key=key,
                )
            )
        elif key_lower in seen_lower:
            first = seen_lower[key_lower]
            diagnostics.append(
                Diagnostic(
                    code="E202",
                    severity=Severity.ERROR,
                    message=(
                        f"Case-insensitive duplicate citation key '{key}' conflicts with "
                        f"'{first.cite_key}' at {first.file}:{first.line}."
                    ),
                    file=entry.file,
                    line=entry.line,
                    column=entry.column,
                    cite_key=key,
                )
            )
        else:
            seen_exact[key] = entry
            seen_lower[key_lower] = entry
            entries_by_key_lower[key_lower] = entry

    # 2. Near-duplicate titles (catches double-cited preprints vs published versions)
    normalized_titles: list[tuple[BibEntry, str]] = []
    for entry in all_entries:
        raw_title = entry.get("title")
        norm = normalize_title(raw_title)
        if norm:
            normalized_titles.append((entry, norm))

    reported_pairs: set[tuple[int, int]] = set()
    for i in range(len(normalized_titles)):
        entry_a, title_a = normalized_titles[i]
        for j in range(i + 1, len(normalized_titles)):
            entry_b, title_b = normalized_titles[j]
            if entry_a.cite_key.lower() == entry_b.cite_key.lower():
                continue
            if (i, j) in reported_pairs:
                continue
            score = title_similarity(title_a, title_b)
            if score >= cfg.title_threshold:
                reported_pairs.add((i, j))
                pct = int(round(score * 100))
                diagnostics.append(
                    Diagnostic(
                        code="W201",
                        severity=Severity.WARNING,
                        message=(
                            f"Near-duplicate title ({pct}% match) between '{entry_b.cite_key}' "
                            f"and '{entry_a.cite_key}' ({entry_a.file}:{entry_a.line}); "
                            "check for preprint/published duplication."
                        ),
                        file=entry_b.file,
                        line=entry_b.line,
                        column=entry_b.column,
                        cite_key=entry_b.cite_key,
                        field_name="title",
                    )
                )

    # 3. Required fields and field format checks
    for entry in all_entries:
        rules = REQUIRED_FIELDS.get(entry.entry_type)
        if rules:
            for alternatives in rules:
                if not any(
                    _effective_has_field(entry, fld, entries_by_key_lower) for fld in alternatives
                ):
                    req_desc = " or ".join(f"'{f}'" for f in alternatives)
                    diagnostics.append(
                        Diagnostic(
                            code="E301",
                            severity=Severity.ERROR,
                            message=(
                                f"Missing required field {req_desc} for "
                                f"@{entry.entry_type} entry '{entry.cite_key}'."
                            ),
                            file=entry.file,
                            line=entry.line,
                            column=entry.column,
                            cite_key=entry.cite_key,
                            field_name=alternatives[0],
                        )
                    )

        if entry.entry_type == "misc" and not any(
            entry.has_nonempty(f) for f in ("author", "howpublished", "url", "eprint", "note")
        ):
            diagnostics.append(
                Diagnostic(
                    code="W301",
                    severity=Severity.WARNING,
                    message=(
                        f"@misc entry '{entry.cite_key}' has none of "
                        "'author', 'howpublished', 'url', 'eprint', or 'note'."
                    ),
                    file=entry.file,
                    line=entry.line,
                    column=entry.column,
                    cite_key=entry.cite_key,
                )
            )

        # Validate DOI
        doi_fld = entry.fields.get("doi")
        if doi_fld is not None and doi_fld.value.strip():
            ok, reason = validate_doi(doi_fld.value)
            if not ok and reason:
                diagnostics.append(
                    Diagnostic(
                        code="E401",
                        severity=Severity.ERROR,
                        message=f"Entry '{entry.cite_key}': {reason}",
                        file=entry.file,
                        line=doi_fld.line,
                        column=doi_fld.column,
                        cite_key=entry.cite_key,
                        field_name="doi",
                    )
                )

        # Validate arXiv ID in `arxiv` or `eprint`
        for arxiv_field_name in ("arxiv", "eprint"):
            fld = entry.fields.get(arxiv_field_name)
            if fld is None or not fld.value.strip():
                continue
            if arxiv_field_name == "eprint" and not _is_arxiv_eprint(entry):
                continue
            ok, reason = validate_arxiv_id(fld.value)
            if not ok and reason:
                diagnostics.append(
                    Diagnostic(
                        code="E402",
                        severity=Severity.ERROR,
                        message=f"Entry '{entry.cite_key}': {reason}",
                        file=entry.file,
                        line=fld.line,
                        column=fld.column,
                        cite_key=entry.cite_key,
                        field_name=arxiv_field_name,
                    )
                )

        # Validate ISBN
        isbn_fld = entry.fields.get("isbn")
        if isbn_fld is not None and isbn_fld.value.strip():
            ok, reason = validate_isbn(isbn_fld.value)
            if not ok and reason:
                diagnostics.append(
                    Diagnostic(
                        code="E403",
                        severity=Severity.ERROR,
                        message=f"Entry '{entry.cite_key}': {reason}",
                        file=entry.file,
                        line=isbn_fld.line,
                        column=isbn_fld.column,
                        cite_key=entry.cite_key,
                        field_name="isbn",
                    )
                )

        # Validate year
        year_fld = entry.fields.get("year")
        if year_fld is not None and year_fld.value.strip():
            ok, reason = validate_year(
                year_fld.value,
                min_year=cfg.min_year,
                max_year=cfg.max_year,
            )
            if not ok and reason:
                diagnostics.append(
                    Diagnostic(
                        code="E404",
                        severity=Severity.ERROR,
                        message=f"Entry '{entry.cite_key}': {reason}",
                        file=entry.file,
                        line=year_fld.line,
                        column=year_fld.column,
                        cite_key=entry.cite_key,
                        field_name="year",
                    )
                )

        # Validate URL
        url_fld = entry.fields.get("url")
        if url_fld is not None and url_fld.value.strip():
            ok, reason = validate_url(url_fld.value)
            if not ok and reason:
                diagnostics.append(
                    Diagnostic(
                        code="W402",
                        severity=Severity.WARNING,
                        message=f"Entry '{entry.cite_key}': {reason}",
                        file=entry.file,
                        line=url_fld.line,
                        column=url_fld.column,
                        cite_key=entry.cite_key,
                        field_name="url",
                    )
                )

        # Validate pages range dash
        pages_fld = entry.fields.get("pages")
        if pages_fld is not None and _SINGLE_HYPHEN_PAGES_RE.match(pages_fld.value):
            diagnostics.append(
                Diagnostic(
                    code="W403",
                    severity=Severity.WARNING,
                    message=(
                        f"Entry '{entry.cite_key}': page range '{pages_fld.value.strip()}' "
                        "uses a single hyphen '-'; prefer BibTeX en-dash '--'."
                    ),
                    file=entry.file,
                    line=pages_fld.line,
                    column=pages_fld.column,
                    cite_key=entry.cite_key,
                    field_name="pages",
                )
            )

    # 4. Manuscript cross-reference checks (undefined citations and unused entries)
    if citations is not None:
        all_keys_exact = list(seen_exact.keys())
        used_keys_lower: set[str] = set()

        for ref in citations.refs:
            ref_lower = ref.key.lower()
            matched_entry = entries_by_key_lower.get(ref_lower)
            if matched_entry is None:
                suggestions = get_close_matches(ref.key, all_keys_exact, n=3, cutoff=0.6)
                hint = (
                    f" Did you mean {', '.join(repr(s) for s in suggestions)}?"
                    if suggestions
                    else ""
                )
                diagnostics.append(
                    Diagnostic(
                        code="E501",
                        severity=Severity.ERROR,
                        message=f"Undefined citation key '{ref.key}'.{hint}",
                        file=ref.file,
                        line=ref.line,
                        column=ref.column,
                        cite_key=ref.key,
                    )
                )
            else:
                used_keys_lower.add(ref_lower)
                # Mark crossref parent as used too
                xref = matched_entry.get("crossref").strip().lower()
                if xref:
                    used_keys_lower.add(xref)
                if matched_entry.cite_key != ref.key:
                    diagnostics.append(
                        Diagnostic(
                            code="W502",
                            severity=Severity.WARNING,
                            message=(
                                f"Citation key '{ref.key}' differs in case from BibTeX entry "
                                f"'{matched_entry.cite_key}' "
                                f"({matched_entry.file}:{matched_entry.line})."
                            ),
                            file=ref.file,
                            line=ref.line,
                            column=ref.column,
                            cite_key=ref.key,
                        )
                    )

        if cfg.check_unused and not citations.has_nocite_all:
            seen_unused: set[str] = set()
            for entry in all_entries:
                key_lower = entry.cite_key.lower()
                if key_lower not in used_keys_lower and key_lower not in seen_unused:
                    seen_unused.add(key_lower)
                    diagnostics.append(
                        Diagnostic(
                            code="W501",
                            severity=Severity.WARNING,
                            message=(
                                f"Unused BibTeX entry '{entry.cite_key}' is not cited "
                                "in any provided manuscript."
                            ),
                            file=entry.file,
                            line=entry.line,
                            column=entry.column,
                            cite_key=entry.cite_key,
                        )
                    )

    filtered = [d for d in diagnostics if d.code.upper() not in ignore]
    filtered.sort(key=lambda d: (d.file, d.line, d.column, d.code))

    return AuditResult(
        bib_files=[doc.file for doc in documents],
        manuscript_files=list(citations.files_scanned) if citations else [],
        documents=documents,
        citations=citations,
        diagnostics=filtered,
    )


def audit_files(
    bib_paths: list[str | Path],
    manuscript_paths: list[str | Path] | None = None,
    config: AuditConfig | None = None,
) -> AuditResult:
    """Parse and audit .bib files and optional LaTeX/Markdown manuscripts from disk."""
    cfg = config or AuditConfig()
    documents = [parse_bibtex_file(p) for p in bib_paths]
    citations = (
        extract_manuscript_citations(
            manuscript_paths,
            include_narrative_md=cfg.include_narrative_md,
        )
        if manuscript_paths
        else None
    )
    return audit_documents(documents, citations=citations, config=cfg)


def audit_texts(
    bib_text: str,
    *,
    bib_name: str = "<bib>",
    latex_text: str | None = None,
    markdown_text: str | None = None,
    config: AuditConfig | None = None,
) -> AuditResult:
    """Convenience helper to audit in-memory BibTeX and manuscript text."""
    from .citations import extract_latex_citations, extract_markdown_citations

    cfg = config or AuditConfig()
    doc = parse_bibtex_text(bib_text, file=bib_name)
    citations: ManuscriptCitations | None = None

    if latex_text is not None or markdown_text is not None:
        citations = ManuscriptCitations()
        if latex_text is not None:
            sub = extract_latex_citations(latex_text, file="<latex>")
            citations.files_scanned.extend(sub.files_scanned)
            citations.refs.extend(sub.refs)
            citations.has_nocite_all = citations.has_nocite_all or sub.has_nocite_all
        if markdown_text is not None:
            sub = extract_markdown_citations(
                markdown_text,
                file="<markdown>",
                include_narrative=cfg.include_narrative_md,
            )
            citations.files_scanned.extend(sub.files_scanned)
            citations.refs.extend(sub.refs)

    return audit_documents([doc], citations=citations, config=cfg)

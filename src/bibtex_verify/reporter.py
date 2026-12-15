"""Text and JSON reporting utilities for audit results and bibliography statistics."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from .models import AuditResult


def format_audit_text(result: AuditResult) -> str:
    """Render an AuditResult as aligned compiler-style diagnostics."""
    lines: list[str] = []
    for diag in result.diagnostics:
        loc = f"{diag.file}:{diag.line}:{diag.column}"
        lines.append(f"{loc}: {diag.code} [{diag.severity.value}] {diag.message}")

    summary = f"Checked {result.total_entries} entries across {len(result.bib_files)} .bib file(s)"
    if result.manuscript_files:
        summary += f" and {len(result.manuscript_files)} manuscript file(s)"
    summary += f": {result.error_count} error(s), {result.warning_count} warning(s)."

    if lines:
        lines.append("")
    lines.append(summary)
    return "\n".join(lines)


def format_audit_json(result: AuditResult) -> str:
    """Render an AuditResult as formatted JSON."""
    return json.dumps(result.to_dict(), indent=2)


def compute_stats(result: AuditResult) -> dict[str, Any]:
    """Compute bibliography and citation coverage statistics."""
    type_counts: Counter[str] = Counter()
    with_doi = 0
    with_arxiv = 0
    with_url = 0
    entries_by_lower: dict[str, str] = {}

    for doc in result.documents:
        for entry in doc.entries:
            type_counts[entry.entry_type] += 1
            entries_by_lower.setdefault(entry.cite_key.lower(), entry.cite_key)
            if entry.has_nonempty("doi"):
                with_doi += 1
            if entry.has_nonempty("eprint") or entry.has_nonempty("arxiv"):
                with_arxiv += 1
            if entry.has_nonempty("url"):
                with_url += 1

    stats: dict[str, Any] = {
        "bib_files": len(result.bib_files),
        "total_entries": result.total_entries,
        "unique_keys": len(entries_by_lower),
        "entry_types": dict(sorted(type_counts.items())),
        "entries_with_doi": with_doi,
        "entries_with_arxiv": with_arxiv,
        "entries_with_url": with_url,
        "errors": result.error_count,
        "warnings": result.warning_count,
    }

    if result.citations is not None:
        cited_lower = result.citations.cited_keys_lower
        defined_lower = set(entries_by_lower.keys())
        matched = defined_lower & cited_lower
        missing = cited_lower - defined_lower
        unused = set() if result.citations.has_nocite_all else (defined_lower - cited_lower)
        stats["manuscript_files"] = len(result.manuscript_files)
        stats["total_citation_occurrences"] = len(result.citations.refs)
        stats["unique_cited_keys"] = len(cited_lower)
        stats["matched_keys"] = len(matched)
        stats["undefined_keys"] = len(missing)
        stats["unused_entries"] = len(unused)

    return stats


def format_stats_text(stats: dict[str, Any]) -> str:
    """Render bibliography statistics as a compact human-readable report."""
    lines = [
        f"BibTeX files:        {stats['bib_files']}",
        f"Total entries:       {stats['total_entries']}",
        f"Unique keys:         {stats['unique_keys']}",
        f"Entries with DOI:    {stats['entries_with_doi']}",
        f"Entries with arXiv:  {stats['entries_with_arxiv']}",
        f"Entries with URL:    {stats['entries_with_url']}",
        f"Diagnostics:         {stats['errors']} error(s), {stats['warnings']} warning(s)",
    ]

    if stats["entry_types"]:
        lines.append("Entry types:")
        for etype, count in stats["entry_types"].items():
            lines.append(f"  @{etype:<16} {count}")

    if "manuscript_files" in stats:
        lines.extend(
            [
                f"Manuscript files:    {stats['manuscript_files']}",
                f"Citation references: {stats['total_citation_occurrences']}",
                f"Unique cited keys:   {stats['unique_cited_keys']}",
                f"Matched keys:        {stats['matched_keys']}",
                f"Undefined keys:      {stats['undefined_keys']}",
                f"Unused entries:      {stats['unused_entries']}",
            ]
        )

    return "\n".join(lines)


def format_stats_json(stats: dict[str, Any]) -> str:
    """Render bibliography statistics as formatted JSON."""
    return json.dumps(stats, indent=2)

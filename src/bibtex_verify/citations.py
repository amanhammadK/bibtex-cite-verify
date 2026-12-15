"""Extract citation references from LaTeX (.tex) and Markdown (.md) manuscripts."""

from __future__ import annotations

import bisect
import re
from pathlib import Path

from .models import CitationRef, ManuscriptCitations

LATEX_EXTENSIONS = frozenset({".tex", ".ltx"})
MARKDOWN_EXTENSIONS = frozenset({".md", ".markdown", ".qmd", ".rmd", ".rst", ".txt"})
SUPPORTED_MANUSCRIPT_EXTENSIONS = LATEX_EXTENSIONS | MARKDOWN_EXTENSIONS

# Standard BibTeX, natbib, and biblatex citation commands
_SINGLE_CITE_COMMANDS = frozenset(
    {
        "cite",
        "nocite",
        "citep",
        "citet",
        "citealt",
        "citealp",
        "citeauthor",
        "citeyear",
        "citeyearpar",
        "citefullauthor",
        "citetext",
        "citenum",
        "autocite",
        "textcite",
        "parencite",
        "footcite",
        "footcitetext",
        "smartcite",
        "supercite",
        "fullcite",
        "footfullcite",
        "citetitle",
        "citeurl",
        "citedate",
        "volcite",
        "pvolcite",
        "fvolcite",
        "tvolcite",
        "avolcite",
        "svolcite",
        "notecite",
        "pnotecite",
        "fnotecite",
    }
)

_MULTI_CITE_COMMANDS = frozenset(
    {
        "cites",
        "parencites",
        "textcites",
        "autocites",
        "footcites",
        "footcitetexts",
        "smartcites",
        "supercites",
        "volcites",
        "pvolcites",
        "fvolcites",
        "tvolcites",
        "avolcites",
        "svolcites",
    }
)

_LATEX_CMD_RE = re.compile(r"\\([A-Za-z]+)\*?")
_LATEX_VERBATIM_ENV_RE = re.compile(
    r"\\begin\{(verbatim|lstlisting|minted|comment)\*?\}.*?\\end\{\1\*?\}",
    re.DOTALL,
)
_LATEX_VERB_RE = re.compile(r"\\verb\*?([^A-Za-z\s])[^\n]*?\1")

_MD_FENCED_RE = re.compile(
    r"(^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\2[ \t]*$)", re.MULTILINE | re.DOTALL
)
_MD_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_MD_INLINE_CODE_RE = re.compile(r"(`+)(?!`).*?\1", re.DOTALL)

# Pandoc bracketed citations: [see @key1, p. 4; -@key2]
_MD_BRACKET_RE = re.compile(r"\[([^\[\]\n]{1,1000})\]")
_MD_CITE_KEY_RE = re.compile(
    r"(?:^|[\s;(\-])(-?@)(?:\{([^}\s]+)\}|([A-Za-z0-9_][A-Za-z0-9_:.#$%&\-+?<>~/]*))"
)
# Narrative Markdown citations (opt-in): "as @smith2020 showed"
_MD_NARRATIVE_RE = re.compile(r"(?:^|(?<=[\s(\[{]))@([A-Za-z][A-Za-z0-9_:\-]*\d[A-Za-z0-9_:\-]*)")

_TRAILING_PUNCT = ".,;:!?)']}"


def _build_line_offsets(text: str) -> list[int]:
    offsets = [0]
    for idx, ch in enumerate(text):
        if ch == "\n":
            offsets.append(idx + 1)
    return offsets


def _offset_to_line_col(offsets: list[int], pos: int) -> tuple[int, int]:
    line_idx = bisect.bisect_right(offsets, pos) - 1
    return line_idx + 1, (pos - offsets[line_idx]) + 1


def _mask_preserving_newlines(match: re.Match[str]) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def _strip_latex_comments_and_verbatim(text: str) -> str:
    masked = _LATEX_VERBATIM_ENV_RE.sub(_mask_preserving_newlines, text)
    masked = _LATEX_VERB_RE.sub(_mask_preserving_newlines, masked)

    out_lines: list[str] = []
    for line in masked.splitlines(keepends=True):
        newline = "\n" if line.endswith("\n") else ""
        body = line[:-1] if newline else line
        i = 0
        comment_idx = -1
        while i < len(body):
            ch = body[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "%":
                comment_idx = i
                break
            i += 1
        if comment_idx >= 0:
            body = body[:comment_idx] + (" " * (len(body) - comment_idx))
        out_lines.append(body + newline)
    return "".join(out_lines)


def _skip_ws(text: str, pos: int) -> int:
    n = len(text)
    while pos < n and text[pos] in " \t\r\n":
        pos += 1
    return pos


def _consume_balanced(text: str, pos: int, open_ch: str, close_ch: str) -> tuple[str, int] | None:
    if pos >= len(text) or text[pos] != open_ch:
        return None
    depth = 1
    i = pos + 1
    n = len(text)
    while i < n and depth > 0:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
        i += 1
    if depth != 0:
        return None
    return text[pos + 1 : i - 1], i


def extract_latex_citations(text: str, file: str = "<latex>") -> ManuscriptCitations:
    """Extract citation keys from LaTeX text, ignoring comments and verbatim blocks."""
    cleaned = _strip_latex_comments_and_verbatim(text)
    offsets = _build_line_offsets(cleaned)
    result = ManuscriptCitations(files_scanned=[file])

    pos = 0
    n = len(cleaned)
    while pos < n:
        match = _LATEX_CMD_RE.search(cleaned, pos)
        if not match:
            break

        cmd_name = match.group(1)
        cmd_lower = cmd_name.lower()
        is_single = cmd_lower in _SINGLE_CITE_COMMANDS
        is_multi = cmd_lower in _MULTI_CITE_COMMANDS

        if not (is_single or is_multi):
            pos = match.end()
            continue

        cur = _skip_ws(cleaned, match.end())

        # Optional global pre/postnotes (...) for multi-cite commands
        if is_multi:
            for _ in range(2):
                consumed = _consume_balanced(cleaned, cur, "(", ")")
                if consumed is None:
                    break
                cur = _skip_ws(cleaned, consumed[1])

        found_any = False
        while cur < n:
            # Consume up to two optional [...] pre/postnote arguments
            opt_cur = cur
            for _ in range(2):
                consumed = _consume_balanced(cleaned, opt_cur, "[", "]")
                if consumed is None:
                    break
                opt_cur = _skip_ws(cleaned, consumed[1])

            # For \volcite-like commands, skip the volume group when followed by another '{'
            if cmd_lower.endswith("volcite") or cmd_lower.endswith("volcites"):
                vol_consumed = _consume_balanced(cleaned, opt_cur, "{", "}")
                if vol_consumed is not None:
                    next_cur = _skip_ws(cleaned, vol_consumed[1])
                    if next_cur < n and cleaned[next_cur] == "{":
                        opt_cur = next_cur

            group = _consume_balanced(cleaned, opt_cur, "{", "}")
            if group is None:
                break

            key_blob, end_idx = group
            found_any = True
            line, col = _offset_to_line_col(offsets, match.start())
            raw_snippet = cleaned[match.start() : end_idx].strip()

            for raw_key in key_blob.split(","):
                key = raw_key.strip()
                if not key:
                    continue
                if cmd_lower == "nocite" and key == "*":
                    result.has_nocite_all = True
                    continue
                result.refs.append(
                    CitationRef(
                        key=key,
                        file=file,
                        line=line,
                        column=col,
                        raw=raw_snippet,
                        kind="latex",
                    )
                )

            cur = _skip_ws(cleaned, end_idx)
            if not is_multi:
                break

        pos = cur if found_any else match.end()

    return result


def _strip_markdown_code(text: str) -> str:
    masked = _MD_FENCED_RE.sub(_mask_preserving_newlines, text)
    masked = _MD_HTML_COMMENT_RE.sub(_mask_preserving_newlines, masked)
    masked = _MD_INLINE_CODE_RE.sub(_mask_preserving_newlines, masked)
    return masked


def extract_markdown_citations(
    text: str,
    file: str = "<markdown>",
    *,
    include_narrative: bool = False,
) -> ManuscriptCitations:
    """Extract Pandoc-style Markdown citations ([@key], [see @k1; -@k2])."""
    cleaned = _strip_markdown_code(text)
    offsets = _build_line_offsets(cleaned)
    result = ManuscriptCitations(files_scanned=[file])
    bracket_spans: list[tuple[int, int]] = []

    for bracket_match in _MD_BRACKET_RE.finditer(cleaned):
        inner = bracket_match.group(1)
        if "@" not in inner:
            continue
        # Skip Markdown links like [text @something](https://...) followed by '('
        end_pos = bracket_match.end()
        if end_pos < len(cleaned) and cleaned[end_pos] == "(":
            continue

        matched_in_bracket = False
        for key_match in _MD_CITE_KEY_RE.finditer(inner):
            raw_key = key_match.group(2) or key_match.group(3) or ""
            key = raw_key.rstrip(_TRAILING_PUNCT)
            if not key:
                continue
            matched_in_bracket = True
            abs_pos = bracket_match.start(1) + key_match.start(1)
            line, col = _offset_to_line_col(offsets, abs_pos)
            result.refs.append(
                CitationRef(
                    key=key,
                    file=file,
                    line=line,
                    column=col,
                    raw=bracket_match.group(0),
                    kind="markdown",
                )
            )
        if matched_in_bracket:
            bracket_spans.append((bracket_match.start(), bracket_match.end()))

    if include_narrative:
        for nar_match in _MD_NARRATIVE_RE.finditer(cleaned):
            pos = nar_match.start()
            if any(start <= pos < end for start, end in bracket_spans):
                continue
            key = nar_match.group(1).rstrip(_TRAILING_PUNCT)
            if not key:
                continue
            line, col = _offset_to_line_col(offsets, pos)
            result.refs.append(
                CitationRef(
                    key=key,
                    file=file,
                    line=line,
                    column=col,
                    raw=nar_match.group(0),
                    kind="markdown",
                )
            )

    return result


def discover_manuscript_files(paths: list[str | Path]) -> list[Path]:
    """Expand file and directory paths into a sorted list of manuscript files."""
    files: list[Path] = []
    seen: set[Path] = set()
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in SUPPORTED_MANUSCRIPT_EXTENSIONS:
                    resolved = child.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        files.append(child)
        else:
            resolved = p.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(p)
    return files


def extract_manuscript_citations(
    paths: list[str | Path],
    *,
    include_narrative_md: bool = False,
) -> ManuscriptCitations:
    """Extract and aggregate citations across all provided LaTeX/Markdown files or directories."""
    merged = ManuscriptCitations()
    for file_path in discover_manuscript_files(paths):
        text = file_path.read_text(encoding="utf-8", errors="replace")
        ext = file_path.suffix.lower()
        if ext in LATEX_EXTENSIONS:
            sub = extract_latex_citations(text, file=str(file_path))
        else:
            sub = extract_markdown_citations(
                text,
                file=str(file_path),
                include_narrative=include_narrative_md,
            )
        merged.files_scanned.extend(sub.files_scanned)
        merged.refs.extend(sub.refs)
        merged.has_nocite_all = merged.has_nocite_all or sub.has_nocite_all
    return merged

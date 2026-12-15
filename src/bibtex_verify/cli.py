"""Command-line interface for bibtex-verify."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .auditor import AuditConfig, audit_files
from .formatter import FormatConfig, diff_bibtex_text, format_bibtex_file
from .reporter import (
    compute_stats,
    format_audit_json,
    format_audit_text,
    format_stats_json,
    format_stats_text,
)


def _parse_ignore_codes(raw_values: list[str] | None) -> frozenset[str]:
    codes: set[str] = set()
    if not raw_values:
        return frozenset()
    for item in raw_values:
        for part in item.split(","):
            cleaned = part.strip().upper()
            if cleaned:
                codes.add(cleaned)
    return frozenset(codes)


def _validate_paths_exist(paths: list[str], label: str) -> bool:
    for raw in paths:
        if not Path(raw).exists():
            print(f"error: {label} not found: {raw}", file=sys.stderr)
            return False
    return True


def _cmd_check(args: argparse.Namespace) -> int:
    if not _validate_paths_exist(args.bib_files, "BibTeX file"):
        return 2
    if args.manuscript and not _validate_paths_exist(args.manuscript, "manuscript path"):
        return 2
    if not (0.0 <= args.title_threshold <= 1.0):
        print("error: --title-threshold must be between 0.0 and 1.0", file=sys.stderr)
        return 2

    cfg = AuditConfig(
        title_threshold=args.title_threshold,
        check_unused=not args.no_unused,
        include_narrative_md=args.narrative_md_cites,
        ignore_codes=_parse_ignore_codes(args.ignore),
    )
    result = audit_files(
        args.bib_files,
        manuscript_paths=args.manuscript or None,
        config=cfg,
    )

    if args.format == "json":
        print(format_audit_json(result))
    else:
        print(format_audit_text(result))

    return 1 if result.has_failures(strict=args.strict) else 0


def _cmd_fmt(args: argparse.Namespace) -> int:
    if not _validate_paths_exist(args.bib_files, "BibTeX file"):
        return 2
    if args.indent < 0:
        print("error: --indent must be >= 0", file=sys.stderr)
        return 2

    cfg = FormatConfig(
        indent=args.indent,
        sort_keys=args.sort_keys,
        normalize_doi=not args.keep_doi_prefix,
        normalize_pages=not args.keep_page_dashes,
        trailing_comma=args.trailing_comma,
    )

    any_changed = False
    for raw_path in args.bib_files:
        path = Path(raw_path)
        try:
            original, formatted, changed = format_bibtex_file(path, config=cfg)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

        if changed:
            any_changed = True

        if args.diff:
            if changed:
                sys.stdout.write(diff_bibtex_text(original, formatted, file=str(path)))
        elif args.check:
            if changed:
                print(f"would reformat: {path}")
        elif args.write:
            if changed:
                path.write_text(formatted, encoding="utf-8")
                print(f"reformatted: {path}")
        else:
            sys.stdout.write(formatted)

    if args.check and any_changed:
        return 1
    return 0


def _cmd_stats(args: argparse.Namespace) -> int:
    if not _validate_paths_exist(args.bib_files, "BibTeX file"):
        return 2
    if args.manuscript and not _validate_paths_exist(args.manuscript, "manuscript path"):
        return 2

    cfg = AuditConfig(include_narrative_md=args.narrative_md_cites)
    result = audit_files(
        args.bib_files,
        manuscript_paths=args.manuscript or None,
        config=cfg,
    )
    stats = compute_stats(result)
    if args.format == "json":
        print(format_stats_json(stats))
    else:
        print(format_stats_text(stats))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="bibtex-verify",
        description=(
            "Offline BibTeX and Markdown/LaTeX citation auditor checking duplicate keys, "
            "orphan citations, missing required fields, and malformed DOIs/arXiv IDs."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # check subcommand
    check_p = subparsers.add_parser(
        "check",
        help="Audit .bib files and optionally cross-check against .tex/.md manuscripts.",
    )
    check_p.add_argument("bib_files", nargs="+", help="One or more .bib files to audit.")
    check_p.add_argument(
        "-m",
        "--manuscript",
        action="append",
        default=[],
        help="LaTeX/Markdown file or directory to cross-check citations against (repeatable).",
    )
    check_p.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    check_p.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as failures (exit 1 on any warning or error).",
    )
    check_p.add_argument(
        "--ignore",
        action="append",
        default=[],
        help="Comma-separated diagnostic codes to ignore (e.g. W501,W403).",
    )
    check_p.add_argument(
        "--title-threshold",
        type=float,
        default=0.85,
        help="Near-duplicate title similarity threshold in [0.0, 1.0] (default: 0.85).",
    )
    check_p.add_argument(
        "--no-unused",
        action="store_true",
        help="Disable W501 warnings for unused BibTeX entries.",
    )
    check_p.add_argument(
        "--narrative-md-cites",
        action="store_true",
        help="Also detect unbracketed narrative Markdown citations (e.g. @smith2020).",
    )
    check_p.set_defaults(func=_cmd_check)

    # fmt subcommand
    fmt_p = subparsers.add_parser(
        "fmt",
        help="Format .bib files into canonical BibTeX style.",
    )
    fmt_p.add_argument("bib_files", nargs="+", help="One or more .bib files to format.")
    mode_group = fmt_p.add_mutually_exclusive_group()
    mode_group.add_argument(
        "-w",
        "--write",
        action="store_true",
        help="Rewrite files in place.",
    )
    mode_group.add_argument(
        "--check",
        action="store_true",
        help="Check whether files are canonically formatted without modifying them.",
    )
    mode_group.add_argument(
        "--diff",
        action="store_true",
        help="Print a unified diff of formatting changes without modifying files.",
    )
    fmt_p.add_argument(
        "--sort-keys",
        action="store_true",
        help="Sort BibTeX entries alphabetically by citation key.",
    )
    fmt_p.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Number of spaces for field indentation (default: 2).",
    )
    fmt_p.add_argument(
        "--trailing-comma",
        action="store_true",
        help="Include a trailing comma after the last field of each entry.",
    )
    fmt_p.add_argument(
        "--keep-doi-prefix",
        action="store_true",
        help="Do not strip 'https://doi.org/' or 'doi:' prefixes from doi fields.",
    )
    fmt_p.add_argument(
        "--keep-page-dashes",
        action="store_true",
        help="Do not convert single-hyphen page ranges ('10-20') to en-dashes ('10--20').",
    )
    fmt_p.set_defaults(func=_cmd_fmt)

    # stats subcommand
    stats_p = subparsers.add_parser(
        "stats",
        help="Show entry counts, identifier coverage, and manuscript citation statistics.",
    )
    stats_p.add_argument("bib_files", nargs="+", help="One or more .bib files to summarize.")
    stats_p.add_argument(
        "-m",
        "--manuscript",
        action="append",
        default=[],
        help="LaTeX/Markdown file or directory for citation coverage stats (repeatable).",
    )
    stats_p.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    stats_p.add_argument(
        "--narrative-md-cites",
        action="store_true",
        help="Also count unbracketed narrative Markdown citations (e.g. @smith2020).",
    )
    stats_p.set_defaults(func=_cmd_stats)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

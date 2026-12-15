"""End-to-end CLI tests for check, fmt, and stats subcommands."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bibtex_verify.cli import main


def _write_sample_project(tmp_path: Path) -> tuple[Path, Path]:
    bib = tmp_path / "refs.bib"
    bib.write_text(
        """@article{smith2024,
  author = {Alice Smith},
  title = {Deterministic BibTeX Auditing},
  journal = {Journal of Open Source},
  year = {2024},
  doi = {10.1145/3292500.3330701}
}

@misc{unused2023,
  author = {Bob Jones},
  title = {An Uncited Preprint},
  year = {2023},
  eprint = {2303.08774}
}
""",
        encoding="utf-8",
    )
    md = tmp_path / "paper.md"
    md.write_text("See [@smith2024] for details.\n", encoding="utf-8")
    return bib, md


def test_cli_check_exit_codes_and_json_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bib, md = _write_sample_project(tmp_path)

    # Non-strict mode: only W501 warning -> exit 0
    rc = main(["check", str(bib), "-m", str(md), "--format", "json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["error_count"] == 0
    assert payload["warning_count"] == 1
    assert payload["diagnostics"][0]["code"] == "W501"

    # Strict mode: warning causes exit 1
    rc_strict = main(["check", str(bib), "-m", str(md), "--strict"])
    assert rc_strict == 1
    out_strict = capsys.readouterr().out
    assert "W501" in out_strict

    # Suppress unused warning -> strict mode passes
    rc_clean = main(["check", str(bib), "-m", str(md), "--strict", "--no-unused"])
    assert rc_clean == 0
    capsys.readouterr()


def test_cli_check_missing_file_returns_2(capsys: pytest.CaptureFixture[str]) -> None:
    rc = main(["check", "does_not_exist_12345.bib"])
    assert rc == 2
    assert "not found" in capsys.readouterr().err


def test_cli_fmt_check_diff_and_write(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bib = tmp_path / "messy.bib"
    bib.write_text(
        "@ARTICLE{k2024, year=2024, title={Messy}, author={A}, journal={J}, pages={1-5}}\n",
        encoding="utf-8",
    )

    assert main(["fmt", str(bib), "--check"]) == 1
    assert "would reformat" in capsys.readouterr().out

    assert main(["fmt", str(bib), "--diff"]) == 0
    assert "pages = {1--5}" in capsys.readouterr().out

    assert main(["fmt", str(bib), "--write"]) == 0
    capsys.readouterr()

    assert main(["fmt", str(bib), "--check"]) == 0


def test_cli_stats_json_and_text(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bib, md = _write_sample_project(tmp_path)

    assert main(["stats", str(bib), "-m", str(md), "--format", "json"]) == 0
    stats = json.loads(capsys.readouterr().out)
    assert stats["total_entries"] == 2
    assert stats["matched_keys"] == 1
    assert stats["unused_entries"] == 1
    assert stats["entries_with_doi"] == 1
    assert stats["entries_with_arxiv"] == 1

    assert main(["stats", str(bib), "-m", str(md)]) == 0
    text_out = capsys.readouterr().out
    assert "Total entries:" in text_out
    assert "Unused entries:" in text_out

"""Tests for canonical BibTeX formatting."""

from __future__ import annotations

import pytest

from bibtex_verify.formatter import FormatConfig, diff_bibtex_text, format_bibtex_text


def test_format_canonical_ordering_and_normalizations() -> None:
    raw = """
    @ARTICLE{zeta2024,
      year = 2024,
      pages = "12-34",
      doi = {https://doi.org/10.1145/1234567},
      TITLE = {Canonical   Formatting
               Test},
      author = {Zeta Author},
      journal = {Journal of Format},
      month = oct,
      customfield = {extra}
    }
    """
    formatted, _ = format_bibtex_text(raw)
    expected = (
        "@article{zeta2024,\n"
        "  author = {Zeta Author},\n"
        "  title = {Canonical Formatting Test},\n"
        "  journal = {Journal of Format},\n"
        "  pages = {12--34},\n"
        "  year = {2024},\n"
        "  month = oct,\n"
        "  doi = {10.1145/1234567},\n"
        "  customfield = {extra}\n"
        "}\n"
    )
    assert formatted == expected

    # Idempotence check
    formatted_again, _ = format_bibtex_text(formatted)
    assert formatted_again == formatted


def test_format_sort_keys_and_preserve_strings() -> None:
    raw = """
    @string{conf = "ICML"}
    @misc{z_key, title = {Z}, year = {2024}}
    @misc{a_key, title = {A}, year = {2023}}
    """
    formatted, _ = format_bibtex_text(raw, config=FormatConfig(sort_keys=True, trailing_comma=True))
    assert formatted.startswith('@string{conf = "ICML"}\n\n@misc{a_key,')
    assert "year = {2023},\n}" in formatted
    assert formatted.index("a_key") < formatted.index("z_key")


def test_format_refuses_broken_syntax() -> None:
    broken = "@article{broken, title = {unclosed"
    with pytest.raises(ValueError, match="Cannot safely format"):
        format_bibtex_text(broken, file="broken.bib")


def test_diff_bibtex_text() -> None:
    diff = diff_bibtex_text(
        "@ARTICLE{a, year=2024}\n", "@article{a,\n  year = {2024}\n}\n", "x.bib"
    )
    assert "--- a/x.bib" in diff
    assert "+++ b/x.bib" in diff

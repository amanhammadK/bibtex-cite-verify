"""Tests for the pure-Python BibTeX parser."""

from __future__ import annotations

from bibtex_verify.parser import parse_bibtex_text


def test_parse_valid_entries_macros_and_concat() -> None:
    bib = r"""
    % Header comment
    @preamble{"\newcommand{\noop}[1]{}"}
    @string{icml = "Proceedings of ICML"}

    @inproceedings{smith2024fast,
      author = {Alice Smith and Bob Jones},
      title = "Fast {BibTeX} Parsing with {\"Quotes\"} Inside",
      booktitle = icml # " 2024",
      year = 2024,
      month = jul,
    }

    @article(doe2023paren,
      author = {Jane Doe},
      title = {Parenthesis Delimited Entry},
      journal = {Journal of Testing},
      year = {2023}
    )
    """
    doc = parse_bibtex_text(bib, file="refs.bib")
    assert doc.diagnostics == []
    assert len(doc.preambles) == 1
    assert "icml" in doc.strings
    assert len(doc.entries) == 2

    e1 = doc.entries[0]
    assert e1.entry_type == "inproceedings"
    assert e1.cite_key == "smith2024fast"
    assert e1.get("booktitle") == "Proceedings of ICML 2024"
    assert e1.fields["booktitle"].uses_concat is True
    assert e1.get("month") == "July"
    assert e1.get("year") == "2024"

    e2 = doc.entries[1]
    assert e2.entry_type == "article"
    assert e2.cite_key == "doe2023paren"
    assert e2.get("journal") == "Journal of Testing"


def test_parse_nested_braces_and_comment_block() -> None:
    bib = """
    @comment{
      @article{ignored_inside_comment, title = {Should Not Parse}}
    }
    @article{nested2025,
      author = {M{\\"u}ller, Hans},
      title = {{GPU}-Accelerated {A}lgorithms for {\\LaTeX}},
      journal = {Systems},
      year = {2025}
    }
    """
    doc = parse_bibtex_text(bib)
    assert doc.diagnostics == []
    assert len(doc.entries) == 1
    assert doc.entries[0].cite_key == "nested2025"
    assert "{GPU}-Accelerated" in doc.entries[0].get("title")


def test_parse_syntax_errors_and_recovery() -> None:
    bib = """
    @article{broken_missing_eq,
      author {Alice},
      title = {Broken Entry},
      journal = {J},
      year = {2024}
    }

    @article{recovered2024,
      author = {Bob},
      title = {Recovered Successfully},
      journal = {Journal of Recovery},
      year = {2024}
    }
    """
    doc = parse_bibtex_text(bib)
    codes = [d.code for d in doc.diagnostics]
    assert "E103" in codes
    keys = [e.cite_key for e in doc.entries]
    assert "recovered2024" in keys


def test_parse_missing_cite_key_and_unclosed_entry() -> None:
    bib = """
    @article{
      author = {No Key Here},
      year = {2024}
    }
    @misc{unclosed_entry,
      title = {Missing closing brace},
      year = {2024}
    """
    doc = parse_bibtex_text(bib)
    codes = {d.code for d in doc.diagnostics}
    assert "E102" in codes
    assert "E101" in codes


def test_parse_duplicate_field_and_undefined_macro() -> None:
    bib = """
    @article{dupfield2024,
      author = {First Author},
      author = {Second Author},
      title = {Duplicate Field Test},
      journal = unknown_venue_macro,
      year = {2024}
    }
    """
    doc = parse_bibtex_text(bib)
    codes = [d.code for d in doc.diagnostics]
    assert "W101" in codes
    assert "W102" in codes
    assert doc.entries[0].get("author") == "Second Author"


def test_parse_unclosed_braced_and_quoted_values() -> None:
    bib_brace = "@misc{a, title = {unclosed {nested brace}"
    doc_brace = parse_bibtex_text(bib_brace)
    assert any(d.code == "E104" for d in doc_brace.diagnostics)

    bib_quote = '@misc{b, title = "unclosed quote}'
    doc_quote = parse_bibtex_text(bib_quote)
    assert any(d.code == "E104" for d in doc_quote.diagnostics)

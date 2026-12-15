"""Tests for the citation auditor engine."""

from __future__ import annotations

from bibtex_verify.auditor import AuditConfig, audit_texts


def test_audit_detects_duplicates_and_near_duplicate_titles() -> None:
    bib = """
    @article{dup2024,
      author = {Alice},
      title = {Exact Duplicate Key One},
      journal = {J1},
      year = {2024}
    }
    @article{dup2024,
      author = {Alice},
      title = {Exact Duplicate Key Two},
      journal = {J1},
      year = {2024}
    }
    @article{Dup2024,
      author = {Alice},
      title = {Case Collision Entry},
      journal = {J1},
      year = {2024}
    }
    @misc{vaswani2017arxiv,
      author = {Ashish Vaswani},
      title = {Attention Is All You Need},
      year = {2017},
      eprint = {1706.03762}
    }
    @inproceedings{vaswani2017neurips,
      author = {Ashish Vaswani},
      title = {{Attention} is all you need},
      booktitle = {NeurIPS},
      year = {2017}
    }
    """
    result = audit_texts(bib)
    codes = {d.code for d in result.diagnostics}
    assert "E201" in codes
    assert "E202" in codes
    assert "W201" in codes


def test_audit_required_fields_and_crossref_inheritance() -> None:
    bib = """
    @article{missing_journal,
      author = {Alice},
      title = {Missing Journal Paper},
      year = {2024}
    }
    @book{valid_edited_book,
      editor = {Bob Editor},
      title = {Handbook of Citations},
      publisher = {Academic Press},
      year = {2023}
    }
    @misc{incomplete_misc,
      author = {Carol}
    }
    @proceedings{icml2024proc,
      title = {Proceedings of ICML 2024},
      booktitle = {Proceedings of ICML 2024},
      year = {2024}
    }
    @inproceedings{child_paper,
      author = {Dan},
      title = {Inherited Booktitle Paper},
      crossref = {icml2024proc}
    }
    """
    result = audit_texts(bib)
    missing_diags = [d for d in result.diagnostics if d.code == "E301"]
    missing_pairs = {(d.cite_key, d.field_name) for d in missing_diags}
    assert ("missing_journal", "journal") in missing_pairs
    assert ("incomplete_misc", "title") in missing_pairs
    assert ("incomplete_misc", "year") in missing_pairs
    # Valid edited book and crossref-inheriting paper should have no missing-field errors
    assert all(d.cite_key != "valid_edited_book" for d in missing_diags)
    assert all(d.cite_key != "child_paper" for d in missing_diags)


def test_audit_malformed_identifiers() -> None:
    bib = """
    @article{badfields2024,
      author = {Eve},
      title = {Paper With Malformed Metadata},
      journal = {Journal of Errors},
      year = {202a},
      doi = {https://doi.org/10.1000/182},
      eprint = {2413.0001},
      archiveprefix = {arXiv},
      isbn = {978-0-262-03384-9},
      url = {not-a-valid-url},
      pages = {10-25}
    }
    """
    result = audit_texts(bib)
    codes = {d.code for d in result.diagnostics}
    assert {"E401", "E402", "E403", "E404", "W402", "W403"}.issubset(codes)


def test_audit_cross_reference_undefined_unused_and_case_mismatch() -> None:
    bib = """
    @article{Smith2024,
      author = {Alice Smith},
      title = {Cited With Wrong Case},
      journal = {J},
      year = {2024}
    }
    @article{unused2023,
      author = {Bob},
      title = {Never Cited Anywhere},
      journal = {J},
      year = {2023}
    }
    """
    latex = r"We build on \cite{smith2024} and \cite{Smith2025}."
    result = audit_texts(bib, latex_text=latex)
    by_code = {d.code: d for d in result.diagnostics}
    assert "E501" in by_code
    assert "Smith2024" in by_code["E501"].message  # close-match suggestion
    assert "W501" in by_code
    assert by_code["W501"].cite_key == "unused2023"
    assert "W502" in by_code
    assert by_code["W502"].cite_key == "smith2024"


def test_audit_ignore_codes_and_nocite_star() -> None:
    bib = """
    @article{only2024,
      author = {Alice},
      title = {Only Paper},
      journal = {J},
      year = {2024},
      pages = {1-10}
    }
    """
    result_nocite = audit_texts(
        bib,
        latex_text=r"\nocite{*}",
        config=AuditConfig(ignore_codes=frozenset({"W403"})),
    )
    assert result_nocite.diagnostics == []

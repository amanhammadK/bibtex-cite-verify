"""Tests for DOI, arXiv, ISBN, year, URL, and title similarity validators."""

from __future__ import annotations

import pytest

from bibtex_verify.validators import (
    normalize_title,
    title_similarity,
    validate_arxiv_id,
    validate_doi,
    validate_isbn,
    validate_url,
    validate_year,
)


@pytest.mark.parametrize(
    "doi",
    [
        "10.1145/3292500.3330701",
        "10.48550/arXiv.1706.03762",
        "10.1000/182",
        "10.1038/s41586-021-03819-2",
    ],
)
def test_validate_doi_valid(doi: str) -> None:
    ok, msg = validate_doi(doi)
    assert ok is True
    assert msg is None


@pytest.mark.parametrize(
    "doi",
    [
        "https://doi.org/10.1145/3292500.3330701",
        "doi:10.1000/182",
        "11.1000/invalid",
        "10.12/too-short-prefix",
        "10.1000/has space",
        "not-a-doi",
    ],
)
def test_validate_doi_invalid(doi: str) -> None:
    ok, msg = validate_doi(doi)
    assert ok is False
    assert msg is not None


@pytest.mark.parametrize(
    "arxiv_id",
    [
        "1706.03762",
        "2303.08774v6",
        "0704.0001",
        "1412.6980v9",
        "hep-th/9901001",
        "math.GT/0309136v2",
        "cs/0112017",
    ],
)
def test_validate_arxiv_valid(arxiv_id: str) -> None:
    ok, msg = validate_arxiv_id(arxiv_id)
    assert ok is True
    assert msg is None


@pytest.mark.parametrize(
    "arxiv_id",
    [
        "arXiv:1706.03762",
        "https://arxiv.org/abs/1706.03762",
        "2413.00001",  # invalid month 13
        "2401.1234",  # post-2015 needs 5 digits
        "1201.12345",  # pre-2015 needs 4 digits
        "0601.1234",  # before 0704
        "unknown-arch/9901001",
        "1706.03762v0",
    ],
)
def test_validate_arxiv_invalid(arxiv_id: str) -> None:
    ok, msg = validate_arxiv_id(arxiv_id)
    assert ok is False
    assert msg is not None


@pytest.mark.parametrize(
    "isbn",
    [
        "0-306-40615-2",
        "0-201-55802-5",
        "0-8044-2957-X",
        "978-0-262-03384-8",
        "9780131103627",
    ],
)
def test_validate_isbn_valid(isbn: str) -> None:
    ok, msg = validate_isbn(isbn)
    assert ok is True
    assert msg is None


@pytest.mark.parametrize(
    "isbn",
    [
        "0-306-40615-3",  # wrong ISBN-10 checksum
        "978-0-262-03384-9",  # wrong ISBN-13 checksum
        "977-0-262-03384-8",  # invalid ISBN-13 prefix
        "12345",
        "978-0-262-0338A-8",
    ],
)
def test_validate_isbn_invalid(isbn: str) -> None:
    ok, msg = validate_isbn(isbn)
    assert ok is False
    assert msg is not None


def test_validate_year_and_url() -> None:
    assert validate_year("2024")[0] is True
    assert validate_year("1999")[0] is True
    assert validate_year("24")[0] is False
    assert validate_year("20245")[0] is False
    assert validate_year("202a")[0] is False
    assert validate_year("1200")[0] is False

    assert validate_url("https://example.org/paper.pdf")[0] is True
    assert validate_url("example.org/paper.pdf")[0] is False
    assert validate_url("https://example.org/has space")[0] is False


def test_title_normalization_and_similarity() -> None:
    t1 = normalize_title("{Attention} Is All You Need")
    t2 = normalize_title("Attention is all you need!")
    assert t1 == t2
    assert title_similarity(t1, t2) == 1.0

    preprint = normalize_title("Scaling Laws for Neural Language Models (Preprint)")
    published = normalize_title("Scaling Laws for Neural Language Models")
    assert title_similarity(preprint, published) >= 0.85

    unrelated = normalize_title("Compiler Optimizations for Embedded DSP Chips")
    assert title_similarity(preprint, unrelated) < 0.3

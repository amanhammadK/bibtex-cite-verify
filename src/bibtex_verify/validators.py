"""Field format validators, entry schemas, and title similarity scoring."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from urllib.parse import urlparse

# Required field rules per BibTeX entry type.
# Each tuple in the list represents a requirement where ANY field in the tuple satisfies it.
# For example, ("author", "editor") means either `author` or `editor` must be present.
REQUIRED_FIELDS: dict[str, list[tuple[str, ...]]] = {
    "article": [("author",), ("title",), ("journal",), ("year",)],
    "inproceedings": [("author",), ("title",), ("booktitle",), ("year",)],
    "conference": [("author",), ("title",), ("booktitle",), ("year",)],
    "book": [("author", "editor"), ("title",), ("publisher",), ("year",)],
    "incollection": [("author",), ("title",), ("booktitle",), ("publisher",), ("year",)],
    "inbook": [
        ("author", "editor"),
        ("title",),
        ("chapter", "pages"),
        ("publisher",),
        ("year",),
    ],
    "phdthesis": [("author",), ("title",), ("school",), ("year",)],
    "mastersthesis": [("author",), ("title",), ("school",), ("year",)],
    "techreport": [("author",), ("title",), ("institution",), ("year",)],
    "proceedings": [("title",), ("year",)],
    "unpublished": [("author",), ("title",), ("note",)],
    "booklet": [("title",)],
    "manual": [("title",)],
    "misc": [("title",), ("year",)],
}

_DOI_RE = re.compile(r"^10\.\d{4,9}/[^\s]+$")
_DOI_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)

_ARXIV_MODERN_RE = re.compile(r"^(\d{2})(\d{2})\.(\d{4,5})(?:v([1-9]\d*))?$")
_ARXIV_LEGACY_RE = re.compile(r"^([a-z-]+(?:\.[A-Z]{2})?)/(\d{2})(\d{2})(\d{3})(?:v([1-9]\d*))?$")
_ARXIV_PREFIX_RE = re.compile(r"^(?:https?://arxiv\.org/(?:abs|pdf)/|arxiv:\s*)", re.IGNORECASE)

_ARXIV_LEGACY_ARCHIVES = frozenset(
    {
        "acc-phys",
        "adap-org",
        "alg-geom",
        "ao-sci",
        "astro-ph",
        "atom-ph",
        "bayes-an",
        "chao-dyn",
        "chem-ph",
        "cmp-lg",
        "comp-gas",
        "cond-mat",
        "cs",
        "dg-ga",
        "econ",
        "eess",
        "funct-an",
        "gr-qc",
        "hep-ex",
        "hep-lat",
        "hep-ph",
        "hep-th",
        "math",
        "math-ph",
        "mtrl-th",
        "nlin",
        "nucl-ex",
        "nucl-th",
        "patt-sol",
        "physics",
        "plasm-ph",
        "q-alg",
        "q-bio",
        "q-fin",
        "quant-ph",
        "solv-int",
        "stat",
        "supr-con",
    }
)

_YEAR_RE = re.compile(r"^\d{4}$")
_LATEX_CMD_WITH_ARG_RE = re.compile(r"\\[a-zA-Z]+\*?\{([^}]*)\}")
_LATEX_ACCENT_RE = re.compile(r"\\['\"`^~=.uvHcdbtr]\{?([A-Za-z])\}?")
_LATEX_BARE_CMD_RE = re.compile(r"\\[a-zA-Z]+\*?")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def validate_doi(value: str) -> tuple[bool, str | None]:
    """Validate a bare DOI identifier (e.g., 10.1145/3292500.3330701)."""
    s = value.strip()
    if not s:
        return False, "DOI field is empty."
    if _DOI_PREFIX_RE.match(s):
        cleaned = _DOI_PREFIX_RE.sub("", s)
        return (
            False,
            f"DOI '{s}' should not include a URL or 'doi:' prefix (use '{cleaned}').",
        )
    if any(ch.isspace() for ch in s):
        return False, f"DOI '{s}' contains whitespace."
    if not _DOI_RE.match(s):
        return False, f"Malformed DOI '{s}' (expected format '10.<4-9 digits>/<suffix>')."
    return True, None


def validate_arxiv_id(value: str) -> tuple[bool, str | None]:
    """Validate modern (YYMM.NNNNN[vN]) and legacy (archive/YYMMNNN[vN]) arXiv IDs."""
    s = value.strip()
    if not s:
        return False, "arXiv identifier is empty."
    if _ARXIV_PREFIX_RE.match(s):
        cleaned = _ARXIV_PREFIX_RE.sub("", s).removesuffix(".pdf")
        return (
            False,
            f"arXiv ID '{s}' should not include a URL or 'arXiv:' prefix (use '{cleaned}').",
        )

    modern = _ARXIV_MODERN_RE.match(s)
    if modern:
        yy = int(modern.group(1))
        mm = int(modern.group(2))
        seq = modern.group(3)
        if not (1 <= mm <= 12):
            return False, f"Malformed arXiv ID '{s}': invalid month '{mm:02d}'."
        if yy < 7 or (yy == 7 and mm < 4):
            return (
                False,
                f"Malformed arXiv ID '{s}': modern YYMM format began in 0704 (April 2007).",
            )
        if yy >= 15 and len(seq) != 5:
            return (
                False,
                f"Malformed arXiv ID '{s}': IDs from 2015 onward require 5 digits after '.'.",
            )
        if yy < 15 and len(seq) != 4:
            return (
                False,
                f"Malformed arXiv ID '{s}': IDs before 2015 require 4 digits after '.'.",
            )
        return True, None

    legacy = _ARXIV_LEGACY_RE.match(s)
    if legacy:
        archive = legacy.group(1).split(".", 1)[0]
        mm = int(legacy.group(3))
        if archive not in _ARXIV_LEGACY_ARCHIVES:
            return False, f"Malformed legacy arXiv ID '{s}': unknown archive '{archive}'."
        if not (1 <= mm <= 12):
            return False, f"Malformed legacy arXiv ID '{s}': invalid month '{mm:02d}'."
        return True, None

    return (
        False,
        f"Malformed arXiv ID '{s}' (expected 'YYMM.NNNNN[vN]' or 'archive/YYMMNNN[vN]').",
    )


def validate_isbn(value: str) -> tuple[bool, str | None]:
    """Validate ISBN-10 and ISBN-13 strings including check digit verification."""
    s = value.strip()
    if not s:
        return False, "ISBN field is empty."
    compact = s.replace("-", "").replace(" ", "")

    if len(compact) == 10:
        if not (compact[:9].isdigit() and (compact[9].isdigit() or compact[9] in "Xx")):
            return False, f"Malformed ISBN-10 '{s}'."
        total = 0
        for idx, ch in enumerate(compact[:9]):
            total += (10 - idx) * int(ch)
        check = 10 if compact[9] in "Xx" else int(compact[9])
        total += check
        if total % 11 != 0:
            return False, f"Invalid ISBN-10 checksum for '{s}'."
        return True, None

    if len(compact) == 13:
        if not compact.isdigit():
            return False, f"Malformed ISBN-13 '{s}'."
        if not compact.startswith(("978", "979")):
            return False, f"Invalid ISBN-13 prefix for '{s}' (must start with 978 or 979)."
        total = 0
        for idx, ch in enumerate(compact):
            weight = 1 if idx % 2 == 0 else 3
            total += weight * int(ch)
        if total % 10 != 0:
            return False, f"Invalid ISBN-13 checksum for '{s}'."
        return True, None

    return False, f"Malformed ISBN '{s}' (must have 10 or 13 digits)."


def validate_year(
    value: str,
    *,
    min_year: int = 1400,
    max_year: int = 2100,
) -> tuple[bool, str | None]:
    """Validate a 4-digit publication year."""
    s = value.strip()
    if not _YEAR_RE.match(s):
        return False, f"Malformed year '{s}' (expected 4 digits, e.g. '2024')."
    year_num = int(s)
    if not (min_year <= year_num <= max_year):
        return False, f"Year '{s}' is outside valid range {min_year}-{max_year}."
    return True, None


def validate_url(value: str) -> tuple[bool, str | None]:
    """Validate an HTTP(S)/FTP URL."""
    s = value.strip()
    if not s:
        return False, "URL field is empty."
    if any(ch.isspace() for ch in s):
        return False, f"Malformed URL '{s}': contains whitespace."
    parsed = urlparse(s)
    if parsed.scheme.lower() not in {"http", "https", "ftp"} or not parsed.netloc:
        return False, f"Malformed URL '{s}' (expected scheme and host, e.g. 'https://...')."
    return True, None


def normalize_title(title: str) -> str:
    """Normalize a BibTeX title for near-duplicate comparison."""
    s = title
    s = _LATEX_ACCENT_RE.sub(r"\1", s)
    # Iteratively unwrap formatting commands like \emph{...}, \textbf{...}
    for _ in range(3):
        updated = _LATEX_CMD_WITH_ARG_RE.sub(r"\1", s)
        if updated == s:
            break
        s = updated
    s = _LATEX_BARE_CMD_RE.sub(" ", s)
    s = s.replace("{", "").replace("}", "")
    s = s.lower()
    s = _NON_ALNUM_RE.sub(" ", s)
    return " ".join(s.split())


def title_similarity(norm_a: str, norm_b: str) -> float:
    """Compute a [0.0, 1.0] similarity score between two normalized titles."""
    if not norm_a or not norm_b:
        return 0.0
    if norm_a == norm_b:
        return 1.0
    # Guard against short 1-word titles producing noisy partial ratios
    tokens_a = set(norm_a.split())
    tokens_b = set(norm_b.split())
    if min(len(norm_a), len(norm_b)) < 12 or min(len(tokens_a), len(tokens_b)) < 2:
        return 0.0

    seq_ratio = SequenceMatcher(None, norm_a, norm_b).ratio()
    union = tokens_a | tokens_b
    jaccard = len(tokens_a & tokens_b) / len(union) if union else 0.0
    return 0.6 * seq_ratio + 0.4 * jaccard

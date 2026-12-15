# bibtex-cite-verify

Offline BibTeX and Markdown/LaTeX citation auditor checking duplicate keys, orphan citations, missing required fields, and malformed DOIs/arXiv IDs.

`bibtex-cite-verify` ships as a pure-Python 3.10+ package (`bibtex_verify`) and CLI (`bibtex-verify`) with zero runtime third-party dependencies. It parses `.bib` files directly with line/column diagnostics, cross-checks `\cite{...}` and Pandoc `[@key]` citations across `.tex` and `.md` manuscripts, validates publication identifiers offline, and canonically formats `.bib` files.

## Architecture

```
  .bib files                .tex / .md manuscripts (or directories)
      |                                      |
      v                                      v
+--------------+                    +------------------+
| parser.py    |                    | citations.py     |
| - @string    |                    | - LaTeX/natbib/  |
| - # concat   |                    |   biblatex cites |
| - recovery   |                    | - Pandoc [@key]  |
+--------------+                    +------------------+
      |                                      |
      +------------------+-------------------+
                         |
                         v
                +------------------+       +------------------+
                | auditor.py       | ----> | reporter.py      |
                | - validators.py  |       | - text / JSON    |
                | - dup/title sim  |       | - stats summary  |
                | - crossref check |       +------------------+
                +------------------+
                         |
                         v
                +------------------+
                | formatter.py     |
                | - canonical fmt  |
                | - --check/--diff |
                +------------------+
```

## Installation

Install directly from GitHub:

```bash
pip install git+https://github.com/amanhammadK/bibtex-cite-verify.git
```

For local development with lint and test tools:

```bash
git clone https://github.com/amanhammadK/bibtex-cite-verify.git
cd bibtex-cite-verify
pip install -e ".[dev]"
```

## Usage

### Audit a bibliography against a manuscript

```bash
bibtex-verify check references.bib -m paper.tex
```

Sample output:

```text
paper.tex:42:18: E501 [error] Undefined citation key 'vaswani2018'. Did you mean 'vaswani2017'?
references.bib:19:1: E401 [error] Entry 'smith2024': DOI 'https://doi.org/10.1145/3292500.3330701' should not include a URL or 'doi:' prefix (use '10.1145/3292500.3330701').
references.bib:34:1: W201 [warning] Near-duplicate title (100% match) between 'vaswani2017neurips' and 'vaswani2017arxiv' (references.bib:1); check for preprint/published duplication.
references.bib:51:1: W501 [warning] Unused BibTeX entry 'unused2022' is not cited in any provided manuscript.

Checked 4 entries across 1 .bib file(s) and 1 manuscript file(s): 2 error(s), 2 warning(s).
```

### Emit JSON diagnostics for CI pipelines

```bash
bibtex-verify check references.bib -m docs/ --strict --format json
```

### Format a `.bib` file canonically

```bash
# Preview unified diff without modifying files
bibtex-verify fmt references.bib --diff

# Check formatting in CI (exits 1 if changes are needed)
bibtex-verify fmt references.bib --check

# Format in place and sort entries alphabetically by cite key
bibtex-verify fmt references.bib --write --sort-keys
```

### Inspect bibliography and citation coverage statistics

```bash
bibtex-verify stats references.bib -m paper.md
```

Sample output:

```text
BibTeX files:        1
Total entries:       12
Unique keys:         12
Entries with DOI:    8
Entries with arXiv:  4
Entries with URL:    5
Diagnostics:         0 error(s), 1 warning(s)
Entry types:
  @article          6
  @inproceedings    4
  @misc             2
Manuscript files:    1
Citation references: 19
Unique cited keys:   11
Matched keys:        11
Undefined keys:      0
Unused entries:      1
```

## CLI Reference

| Subcommand | Flag / Argument | Description |
| --- | --- | --- |
| `check` | `bib_files...` | One or more `.bib` files to audit. |
| `check` | `-m`, `--manuscript PATH` | LaTeX/Markdown file or directory to scan for citations (repeatable). |
| `check` | `--format {text,json}` | Output format (default: `text`). |
| `check` | `--strict` | Exit `1` on any warning in addition to errors. |
| `check` | `--ignore CODES` | Comma-separated diagnostic codes to suppress (e.g. `W501,W403`). |
| `check` | `--title-threshold FLOAT` | Near-duplicate title similarity threshold in `[0.0, 1.0]` (default: `0.85`). |
| `check` | `--no-unused` | Disable `W501` unused entry warnings. |
| `check` | `--narrative-md-cites` | Also detect unbracketed narrative Markdown citations (e.g. `@smith2020`). |
| `fmt` | `-w`, `--write` | Rewrite formatted `.bib` files in place. |
| `fmt` | `--check` | Exit `1` if any file is not canonically formatted. |
| `fmt` | `--diff` | Print unified diff of formatting changes. |
| `fmt` | `--sort-keys` | Sort entries alphabetically by citation key. |
| `fmt` | `--indent INT` | Indentation width in spaces (default: `2`). |
| `fmt` | `--trailing-comma` | Keep a trailing comma after the last field of each entry. |
| `fmt` | `--keep-doi-prefix` | Do not strip `https://doi.org/` or `doi:` prefixes from `doi`. |
| `fmt` | `--keep-page-dashes` | Do not convert single-hyphen page ranges (`10-20`) to `10--20`. |
| `stats` | `-m`, `--manuscript PATH` | Include manuscript citation coverage counts (repeatable). |
| `stats` | `--format {text,json}` | Output format (default: `text`). |

### Exit Codes

- `0`: Audit passed (or files already formatted under `fmt --check`).
- `1`: One or more errors found (or warnings under `--strict`, or formatting diff under `fmt --check`).
- `2`: Invalid CLI arguments or missing input path.

## Diagnostic Codes

| Code | Severity | Meaning |
| --- | --- | --- |
| `E101` | error | Unclosed entry, missing delimiter, or unexpected `@` structure. |
| `E102` | error | Missing or malformed citation key. |
| `E103` | error | Malformed field assignment (missing `=`, missing value, or missing `,`). |
| `E104` | error | Unclosed `{...}` braced or `"..."` quoted field value. |
| `W101` | warning | Duplicate field name within the same entry. |
| `W102` | warning | Undefined `@string` macro reference. |
| `E201` | error | Exact duplicate citation key. |
| `E202` | error | Case-insensitive citation key collision. |
| `W201` | warning | Near-duplicate title across distinct entries (preprint vs published check). |
| `E301` | error | Missing required field for entry type (with `crossref` inheritance). |
| `W301` | warning | `@misc` entry lacks `author`, `howpublished`, `url`, `eprint`, and `note`. |
| `E401` | error | Malformed DOI or DOI containing URL/`doi:` prefix. |
| `E402` | error | Malformed modern (`YYMM.NNNNN`) or legacy (`archive/YYMMNNN`) arXiv ID. |
| `E403` | error | Malformed ISBN-10/ISBN-13 or failed check digit verification. |
| `E404` | error | Malformed or out-of-range publication year. |
| `W402` | warning | Malformed URL in `url` field. |
| `W403` | warning | Page range uses single hyphen (`-`) instead of BibTeX en-dash (`--`). |
| `E501` | error | Undefined citation key in LaTeX or Markdown manuscript. |
| `W501` | warning | Unused BibTeX entry not cited in any manuscript (skipped if `\nocite{*}`). |
| `W502` | warning | Citation key case mismatch between manuscript and `.bib` entry. |

## Development

```bash
ruff format --check src tests
ruff check src tests
pytest -v
```

## License

MIT. See [LICENSE](LICENSE).

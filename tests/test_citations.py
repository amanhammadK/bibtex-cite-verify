"""Tests for LaTeX and Markdown manuscript citation extraction."""

from __future__ import annotations

from bibtex_verify.citations import extract_latex_citations, extract_markdown_citations


def test_extract_latex_citations_commands_and_comments() -> None:
    tex = r"""
    \section{Introduction}
    Prior work \cite{vaswani2017, devlin2019} introduced transformers.
    As shown by \citet[Section 3]{brown2020} and \citep[see][p.~4]{radford2019}.
    Multi-cite example: \parencites[see][]{alpha2021}[and][p. 2]{beta2022, gamma2023}.
    % Commented citation should be ignored: \cite{commented_out}
    Escaped percent 50\% followed by \textcite{real_after_percent}.
    \begin{verbatim}
    \cite{inside_verbatim}
    \end{verbatim}
    Inline verb \verb|\cite{inside_verb}| should also be ignored.
    """
    res = extract_latex_citations(tex, file="paper.tex")
    keys = [r.key for r in res.refs]
    assert keys == [
        "vaswani2017",
        "devlin2019",
        "brown2020",
        "radford2019",
        "alpha2021",
        "beta2022",
        "gamma2023",
        "real_after_percent",
    ]
    assert res.has_nocite_all is False


def test_extract_latex_nocite_star() -> None:
    tex = r"\nocite{*} \cite{onlyone}"
    res = extract_latex_citations(tex, file="paper.tex")
    assert res.has_nocite_all is True
    assert res.cited_keys == {"onlyone"}


def test_extract_markdown_citations_and_ignore_code_and_emails() -> None:
    md = """
    # Related Work

    Transformers [@vaswani2017] and follow-ups [see @devlin2019, p. 12; -@brown2020, ch. 2].
    Contact us at [support@example.org] or see [link text @handle](https://example.org).

    ```markdown
    Do not extract [@inside_fenced_code].
    ```

    Inline code `[@inside_inline_code]` and <!-- [@inside_html_comment] --> are ignored.
    Narrative mention by @radford2019 in prose.
    """
    res_default = extract_markdown_citations(md, file="draft.md", include_narrative=False)
    assert [r.key for r in res_default.refs] == ["vaswani2017", "devlin2019", "brown2020"]

    res_narrative = extract_markdown_citations(md, file="draft.md", include_narrative=True)
    assert [r.key for r in res_narrative.refs] == [
        "vaswani2017",
        "devlin2019",
        "brown2020",
        "radford2019",
    ]

"""Pure-Python BibTeX parser with line/column tracking and error recovery."""

from __future__ import annotations

from pathlib import Path

from .models import (
    BibDocument,
    BibEntry,
    BibField,
    Diagnostic,
    PreambleDef,
    Severity,
    StringDef,
)

STANDARD_MONTH_MACROS: dict[str, str] = {
    "jan": "January",
    "feb": "February",
    "mar": "March",
    "apr": "April",
    "may": "May",
    "jun": "June",
    "jul": "July",
    "aug": "August",
    "sep": "September",
    "oct": "October",
    "nov": "November",
    "dec": "December",
}

_IDENT_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_:-./+")
_FIELD_NAME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_:-")


class _BibTeXParser:
    """Recursive-descent BibTeX parser tracking exact source positions."""

    def __init__(self, text: str, file: str) -> None:
        self.text = text
        self.length = len(text)
        self.file = file
        self.pos = 0
        self.line = 1
        self.col = 1
        self.doc = BibDocument(file=file)
        self.macros: dict[str, str] = dict(STANDARD_MONTH_MACROS)

    def _eof(self) -> bool:
        return self.pos >= self.length

    def _peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        return self.text[idx] if idx < self.length else ""

    def _advance(self) -> str:
        ch = self.text[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _skip_ws(self) -> None:
        while not self._eof() and self.text[self.pos] in " \t\r\n":
            self._advance()

    def _skip_ws_and_comments(self) -> None:
        while not self._eof():
            ch = self.text[self.pos]
            if ch in " \t\r\n":
                self._advance()
            elif ch == "%":
                while not self._eof() and self.text[self.pos] != "\n":
                    self._advance()
            else:
                break

    def _add_diag(
        self,
        code: str,
        severity: Severity,
        message: str,
        line: int,
        col: int,
        cite_key: str | None = None,
        field_name: str | None = None,
    ) -> None:
        self.doc.diagnostics.append(
            Diagnostic(
                code=code,
                severity=severity,
                message=message,
                file=self.file,
                line=line,
                column=col,
                cite_key=cite_key,
                field_name=field_name,
            )
        )

    def parse(self) -> BibDocument:
        """Parse the full BibTeX document."""
        while not self._eof():
            ch = self._peek()
            if ch == "%":
                while not self._eof() and self._peek() != "\n":
                    self._advance()
                continue
            if ch != "@":
                self._advance()
                continue
            self._parse_at_construct()
        return self.doc

    def _parse_at_construct(self) -> None:
        start_line, start_col = self.line, self.col
        self._advance()  # consume '@'
        self._skip_ws()

        type_start = self.pos
        while not self._eof() and (self._peek().isalnum() or self._peek() in "_-"):
            self._advance()
        raw_type = self.text[type_start : self.pos]
        entry_type = raw_type.lower()

        if not entry_type:
            self._add_diag(
                "E101",
                Severity.ERROR,
                "Expected entry type after '@'.",
                start_line,
                start_col,
            )
            return

        self._skip_ws()

        if entry_type == "comment":
            if self._peek() in "{(":
                self._skip_balanced_group()
            return

        open_ch = self._peek()
        if open_ch not in "{(":
            self._add_diag(
                "E101",
                Severity.ERROR,
                f"Expected '{{' or '(' after '@{raw_type}'.",
                self.line,
                self.col,
            )
            return
        close_ch = "}" if open_ch == "{" else ")"
        self._advance()  # consume open delimiter

        if entry_type == "string":
            self._parse_string_def(close_ch, start_line, start_col)
        elif entry_type == "preamble":
            self._parse_preamble_def(close_ch, start_line, start_col)
        else:
            self._parse_entry(entry_type, close_ch, start_line, start_col)

    def _skip_balanced_group(self) -> None:
        open_ch = self._advance()
        close_ch = "}" if open_ch == "{" else ")"
        depth = 1
        while not self._eof() and depth > 0:
            ch = self._advance()
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1

    def _parse_string_def(self, close_ch: str, start_line: int, start_col: int) -> None:
        self._skip_ws_and_comments()
        name_line, name_col = self.line, self.col
        name = self._read_identifier(_FIELD_NAME_CHARS)
        if not name:
            self._add_diag(
                "E103",
                Severity.ERROR,
                "Missing macro name in @string declaration.",
                name_line,
                name_col,
            )
            self._recover_to_entry_end(close_ch)
            return
        self._skip_ws_and_comments()
        if self._peek() != "=":
            self._add_diag(
                "E103",
                Severity.ERROR,
                f"Expected '=' after @string macro name '{name}'.",
                self.line,
                self.col,
            )
            self._recover_to_entry_end(close_ch)
            return
        self._advance()  # consume '='
        val, raw_val, _ = self._parse_value_expr(close_ch, cite_key=None, field_name=name)
        self._skip_ws_and_comments()
        if self._peek() != close_ch:
            self._add_diag(
                "E101",
                Severity.ERROR,
                f"Unclosed @string declaration (expected '{close_ch}').",
                start_line,
                start_col,
            )
            self._recover_to_entry_end(close_ch)
            return
        self._advance()
        key_lower = name.lower()
        self.macros[key_lower] = val
        self.doc.strings[key_lower] = StringDef(
            name=name,
            value=val,
            raw_value=raw_val,
            line=start_line,
            column=start_col,
        )

    def _parse_preamble_def(self, close_ch: str, start_line: int, start_col: int) -> None:
        self._skip_ws_and_comments()
        val, raw_val, _ = self._parse_value_expr(close_ch, cite_key=None, field_name="@preamble")
        self._skip_ws_and_comments()
        if self._peek() != close_ch:
            self._add_diag(
                "E101",
                Severity.ERROR,
                f"Unclosed @preamble declaration (expected '{close_ch}').",
                start_line,
                start_col,
            )
            self._recover_to_entry_end(close_ch)
            return
        self._advance()
        self.doc.preambles.append(
            PreambleDef(value=val, raw_value=raw_val, line=start_line, column=start_col)
        )

    def _parse_entry(
        self,
        entry_type: str,
        close_ch: str,
        start_line: int,
        start_col: int,
    ) -> None:
        self._skip_ws_and_comments()
        key_line, key_col = self.line, self.col

        # Read cite key up to comma, whitespace, '=', or closing delimiter
        key_start = self.pos
        while not self._eof() and self._peek() not in f",={close_ch} \t\r\n\"'":
            self._advance()
        cite_key = self.text[key_start : self.pos].strip()

        self._skip_ws_and_comments()

        if not cite_key:
            self._add_diag(
                "E102",
                Severity.ERROR,
                f"Missing citation key in @{entry_type} entry.",
                key_line,
                key_col,
            )
            self._recover_to_entry_end(close_ch)
            return

        if self._peek() == "=":
            # Missing cite key: first token was actually a field assignment
            self._add_diag(
                "E102",
                Severity.ERROR,
                (
                    f"Missing citation key in @{entry_type} entry "
                    f"(found field '{cite_key} =' instead)."
                ),
                key_line,
                key_col,
            )
            self._recover_to_entry_end(close_ch)
            return

        if self._peek() == ",":
            self._advance()
        elif self._peek() == close_ch:
            # Empty entry like @misc{key}
            self._advance()
            self.doc.entries.append(
                BibEntry(
                    entry_type=entry_type,
                    cite_key=cite_key,
                    fields={},
                    field_order=[],
                    file=self.file,
                    line=start_line,
                    column=start_col,
                )
            )
            return
        else:
            self._add_diag(
                "E102",
                Severity.ERROR,
                f"Expected ',' after citation key '{cite_key}'.",
                self.line,
                self.col,
                cite_key=cite_key,
            )
            self._recover_to_entry_end(close_ch)
            return

        fields: dict[str, BibField] = {}
        field_order: list[str] = []

        while not self._eof():
            self._skip_ws_and_comments()
            if self._eof():
                self._add_diag(
                    "E101",
                    Severity.ERROR,
                    f"Unclosed @{entry_type} entry '{cite_key}' (expected '{close_ch}').",
                    start_line,
                    start_col,
                    cite_key=cite_key,
                )
                break

            if self._peek() == close_ch:
                self._advance()
                break

            # Detect accidental start of next entry without closing current one
            if self._peek() == "@":
                self._add_diag(
                    "E101",
                    Severity.ERROR,
                    f"Unclosed @{entry_type} entry '{cite_key}' before next '@' entry.",
                    start_line,
                    start_col,
                    cite_key=cite_key,
                )
                break

            # Allow stray comma recovery
            if self._peek() == ",":
                self._add_diag(
                    "E103",
                    Severity.ERROR,
                    f"Unexpected empty field (extra ',') in entry '{cite_key}'.",
                    self.line,
                    self.col,
                    cite_key=cite_key,
                )
                self._advance()
                continue

            fld_line, fld_col = self.line, self.col
            field_name = self._read_identifier(_FIELD_NAME_CHARS)
            if not field_name:
                self._add_diag(
                    "E103",
                    Severity.ERROR,
                    f"Expected field name in entry '{cite_key}', found '{self._peek()}'.",
                    fld_line,
                    fld_col,
                    cite_key=cite_key,
                )
                self._skip_to_next_field(close_ch)
                continue

            self._skip_ws_and_comments()
            if self._peek() != "=":
                self._add_diag(
                    "E103",
                    Severity.ERROR,
                    f"Expected '=' after field '{field_name}' in entry '{cite_key}'.",
                    self.line,
                    self.col,
                    cite_key=cite_key,
                    field_name=field_name.lower(),
                )
                self._skip_to_next_field(close_ch)
                continue
            self._advance()  # consume '='

            val, raw_val, uses_concat = self._parse_value_expr(
                close_ch,
                cite_key=cite_key,
                field_name=field_name.lower(),
            )

            norm_name = field_name.lower()
            if norm_name in fields:
                self._add_diag(
                    "W101",
                    Severity.WARNING,
                    (
                        f"Duplicate field '{norm_name}' in entry '{cite_key}' "
                        "(overrides earlier definition)."
                    ),
                    fld_line,
                    fld_col,
                    cite_key=cite_key,
                    field_name=norm_name,
                )
            else:
                field_order.append(norm_name)

            fields[norm_name] = BibField(
                name=norm_name,
                value=val,
                raw_value=raw_val,
                line=fld_line,
                column=fld_col,
                uses_concat=uses_concat,
            )

            self._skip_ws_and_comments()
            if self._peek() == ",":
                self._advance()
            elif self._peek() == close_ch:
                self._advance()
                break
            elif self._eof():
                self._add_diag(
                    "E101",
                    Severity.ERROR,
                    f"Unclosed @{entry_type} entry '{cite_key}' (expected '{close_ch}').",
                    start_line,
                    start_col,
                    cite_key=cite_key,
                )
                break
            else:
                self._add_diag(
                    "E103",
                    Severity.ERROR,
                    (
                        f"Expected ',' or '{close_ch}' after field '{norm_name}' "
                        f"in entry '{cite_key}'."
                    ),
                    self.line,
                    self.col,
                    cite_key=cite_key,
                    field_name=norm_name,
                )
                # Continue parsing next field without losing the entry

        self.doc.entries.append(
            BibEntry(
                entry_type=entry_type,
                cite_key=cite_key,
                fields=fields,
                field_order=field_order,
                file=self.file,
                line=start_line,
                column=start_col,
            )
        )

    def _parse_value_expr(
        self,
        close_ch: str,
        cite_key: str | None,
        field_name: str,
    ) -> tuple[str, str, bool]:
        """Parse one or more '#' concatenated BibTeX value parts."""
        self._skip_ws_and_comments()
        raw_start = self.pos
        parts: list[str] = []
        uses_concat = False

        while True:
            self._skip_ws_and_comments()
            part = self._parse_value_atom(close_ch, cite_key, field_name)
            parts.append(part)
            self._skip_ws_and_comments()
            if self._peek() == "#":
                uses_concat = True
                self._advance()
                continue
            break

        raw_value = self.text[raw_start : self.pos].strip()
        return "".join(parts), raw_value, uses_concat

    def _parse_value_atom(
        self,
        close_ch: str,
        cite_key: str | None,
        field_name: str,
    ) -> str:
        ch = self._peek()
        if ch == "{":
            return self._parse_braced_string(cite_key, field_name)
        if ch == '"':
            return self._parse_quoted_string(cite_key, field_name)
        if ch and ch in _IDENT_CHARS and ch not in f",={close_ch}":
            atom_line, atom_col = self.line, self.col
            token = self._read_identifier(_IDENT_CHARS)
            if token.isdigit():
                return token
            macro_val = self.macros.get(token.lower())
            if macro_val is not None:
                return macro_val
            self._add_diag(
                "W102",
                Severity.WARNING,
                f"Undefined @string macro '{token}' in field '{field_name}'.",
                atom_line,
                atom_col,
                cite_key=cite_key,
                field_name=field_name,
            )
            return token

        self._add_diag(
            "E103",
            Severity.ERROR,
            f"Missing or malformed value for field '{field_name}'.",
            self.line,
            self.col,
            cite_key=cite_key,
            field_name=field_name,
        )
        return ""

    def _parse_braced_string(self, cite_key: str | None, field_name: str) -> str:
        start_line, start_col = self.line, self.col
        self._advance()  # consume '{'
        content_start = self.pos
        depth = 1
        while not self._eof() and depth > 0:
            ch = self._advance()
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1

        if depth != 0:
            self._add_diag(
                "E104",
                Severity.ERROR,
                f"Unclosed braced value for field '{field_name}'.",
                start_line,
                start_col,
                cite_key=cite_key,
                field_name=field_name,
            )
            return self.text[content_start : self.pos]

        return self.text[content_start : self.pos - 1]

    def _parse_quoted_string(self, cite_key: str | None, field_name: str) -> str:
        start_line, start_col = self.line, self.col
        self._advance()  # consume '"'
        content_start = self.pos
        brace_depth = 0
        while not self._eof():
            ch = self._advance()
            if ch == "\\" and not self._eof():
                self._advance()
                continue
            if ch == "{":
                brace_depth += 1
            elif ch == "}":
                if brace_depth > 0:
                    brace_depth -= 1
            elif ch == '"' and brace_depth == 0:
                return self.text[content_start : self.pos - 1]

        self._add_diag(
            "E104",
            Severity.ERROR,
            f"Unclosed quoted value for field '{field_name}'.",
            start_line,
            start_col,
            cite_key=cite_key,
            field_name=field_name,
        )
        return self.text[content_start : self.pos]

    def _read_identifier(self, charset: frozenset[str]) -> str:
        start = self.pos
        while not self._eof() and self._peek() in charset:
            self._advance()
        return self.text[start : self.pos]

    def _skip_to_next_field(self, close_ch: str) -> None:
        depth = 0
        while not self._eof():
            ch = self._peek()
            if ch == "{":
                depth += 1
                self._advance()
            elif ch == "}":
                if depth == 0 and close_ch == "}":
                    return
                if depth > 0:
                    depth -= 1
                self._advance()
            elif ch == close_ch and depth == 0:
                return
            elif ch == "," and depth == 0:
                self._advance()
                return
            elif ch == "@" and depth == 0:
                return
            else:
                self._advance()

    def _recover_to_entry_end(self, close_ch: str) -> None:
        open_ch = "{" if close_ch == "}" else "("
        depth = 1
        while not self._eof() and depth > 0:
            ch = self._peek()
            if ch == "@" and depth == 1:
                return
            self._advance()
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1


def parse_bibtex_text(text: str, file: str = "<string>") -> BibDocument:
    """Parse BibTeX source text into a BibDocument."""
    return _BibTeXParser(text, file).parse()


def parse_bibtex_file(path: str | Path) -> BibDocument:
    """Read and parse a .bib file from disk."""
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8", errors="replace")
    return parse_bibtex_text(text, file=str(file_path))

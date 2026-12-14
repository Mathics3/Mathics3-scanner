"""
Mathics3 Scanner or Tokenizer module.

This module reads input lines and breaks the lines into tokens.
See classes `Token` and `Tokeniser`.
"""

import re
from typing import Final, Self

from mathics_scanner.characters import OPERATOR_DATA, OPERATORS_TABLE_PATH
from mathics_scanner.errors import (
    EscapeSyntaxError,
    IncompleteSyntaxError,
    InvalidSyntaxError,
    NamedCharacterSyntaxError,
    SyntaxError,
)
from mathics_scanner.escape_sequences import parse_escape_sequence
from mathics_scanner.token_tables import (
    BOXING_CONSTRUCT_SUFFIXES,
    CHARACTER_TO_OPERATOR,
    FILENAME_PATTERN,
    FILENAME_TOKENS,
    FULL_SYMBOL_PATTERN_RE,
    FULL_SYMBOL_PATTERN_STR,
    FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_RE,
    FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_STR,
    LITERAL_TOKENS,
    MATHICS3_TAG_TO_CODETOKENIZE,
    NAME_PATTERN_TOKENS,
    NAMES_WILDCARDS,
    NUMBER_PATTERN,
    OPERATOR_NAMES,
    OPERATOR_PRECEDENCES,
    TOKEN_INDICES,
    TOKENS,
    compile_pattern,
    compile_tokens,
    find_indices,
    full_names_pattern,
    init_module,
    is_symbol_name,
)
from mathics_scanner.token_tags import TokenTag

__all__ = [
    "BOXING_CONSTRUCT_SUFFIXES",
    "CHARACTER_TO_OPERATOR",
    "FILENAME_PATTERN",
    "FILENAME_TOKENS",
    "FULL_SYMBOL_PATTERN_RE",
    "FULL_SYMBOL_PATTERN_STR",
    "FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_RE",
    "FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_STR",
    "LITERAL_TOKENS",
    "MATHICS3_TAG_TO_CODETOKENIZE",
    "NAME_PATTERN_TOKENS",
    "NAMES_WILDCARDS",
    "NUMBER_PATTERN",
    "OPERATOR_DATA",
    "OPERATOR_NAMES",
    "OPERATOR_PRECEDENCES",
    "TOKEN_INDICES",
    "TOKENS",
    "Token",
    "TokenTag",
    "Tokeniser",
    "compile_pattern",
    "compile_tokens",
    "find_indices",
    "full_names_pattern",
    "init_module",
    "is_symbol_name",
]

# Characters that terminate any single non-string expression token once at least
# one normalized character has been collected.
_WINDOW_STOP_DELIMITERS: Final[frozenset[str]] = frozenset('()[]{},"')


class Token:
    """A representation of a Wolfram-Language token.

    A Token is the next level of parsing abstraction above a raw
    Mathics3 input string. A sequence of tokens is the input for the
    Mathics3 parser.
    """

    def __init__(self, tag: str | TokenTag, text: str, pos: int):
        self.tag = tag
        self.text = text
        self.pos = pos

    def __eq__(self, other):
        if not isinstance(other, Token):
            raise TypeError()
        return (
            self.tag == other.tag and self.text == other.text and self.pos == other.pos
        )

    def __repr__(self) -> str:
        return f"Token({str(self.tag)!r}, {self.text!r}, {self.pos})"

    @property
    def code_tokenize_format(self) -> str:
        """Format token more like the way CodeTokenize of CodeParser does."""
        token_name = MATHICS3_TAG_TO_CODETOKENIZE.get(self.tag, self.tag)
        if token_name not in ("String", "Symbol"):
            token_name = f"Token`{token_name}"
        return f"LeafNode[{token_name}, {self.text!r}, {self.pos}]"


class Tokeniser:
    """Converts input strings from a feeder into Wolfram Language tokens."""

    modes: Final[dict[str, tuple]] = {
        "expr": (TOKENS, TOKEN_INDICES),
        "filename": (FILENAME_TOKENS, {}),
        "name-pattern": (NAME_PATTERN_TOKENS, {}),
    }

    def __init__(self, feeder):
        """
        feeder: An instance of ``LineFeeder`` providing source lines.
        """
        assert len(TOKENS) > 0, (
            "Tokenizer was not initialized. "
            f"Check if {OPERATORS_TABLE_PATH} "
            "is available"
        )
        self.pos: int = 0
        self.feeder = feeder
        self.source_text = self.feeder.feed()
        self._norm_text: str = self.source_text
        self._norm_to_src: list[int] | None = None

        self.mode: str = "invalid"
        self.is_inside_box: bool = False
        self.change_token_scanning_mode("expr")

    def change_token_scanning_mode(self, mode: str):
        """Set the token-scanning mode (expr | filename | name-pattern)."""
        self.mode = mode
        self.tokens, self.token_indices = self.modes[mode]

    def get_more_input(self):
        """Get another source-text line from input and append it to source_text."""
        line: str = self.feeder.feed()
        if not line:
            text = self.source_text[self.pos :].rstrip()
            self.feeder.message("Syntax", "sntxi", text)
            raise IncompleteSyntaxError("Syntax", "sntxi", text)
        self.source_text += line

    @property
    def is_inside_box(self) -> bool:
        r"""Return True iff we are parsing inside a RowBox, i.e., RowBox[...] or \( ... \)."""
        return self._is_inside_box

    @is_inside_box.setter
    def is_inside_box(self, value: bool) -> None:
        self._is_inside_box = value

    def sntx_message(self, start_pos: int | None = None) -> tuple[str, int, int]:
        """Send a "sntx{b,f}" error message to the input-reading feeder."""
        if start_pos is None:
            start_pos = self.pos
        trailing_fragment = self.source_text[start_pos:].strip()
        end_pos = start_pos + len(trailing_fragment)
        if start_pos == 0:
            self.feeder.message("Syntax", "sntxb", trailing_fragment)
            tag = "sntxb"
        else:
            self.feeder.message(
                "Syntax",
                "sntxf",
                self.source_text[:start_pos].strip(),
                trailing_fragment,
            )
            tag = "syntx"
        return tag, start_pos, end_pos

    def __iter__(self) -> Self:
        return self

    def __next__(self) -> Token:
        token = self.next()
        if token.tag == TokenTag.END:
            raise StopIteration
        return token

    def _map_pos(self, idx: int) -> int:
        if self._norm_to_src is None:
            return idx
        return self._norm_to_src[idx]

    def _parse_escape_at(self, backslash_pos: int) -> tuple[str, int]:
        """Parse an escape sequence at backslash_pos, pulling more lines if split at EOF."""
        while True:
            if backslash_pos + 1 >= len(self.source_text):
                self.get_more_input()
            try:
                return parse_escape_sequence(
                    self.source_text, backslash_pos + 1, is_in_string=False
                )
            except (NamedCharacterSyntaxError, EscapeSyntaxError, SyntaxError):
                if not self.feeder.empty():
                    self.get_more_input()
                    continue
                raise

    def _read_normalized_window(self, start_src: int) -> tuple[str, list[int]]:
        """
        Lazily normalize character escapes starting at `start_src` across a single
        token horizon, returning `(normalized_text, norm_to_source_offsets)`.
        """
        norm_chars: list[str] = []
        norm_to_src: list[int] = []
        src = start_src

        while src < len(self.source_text):
            raw_c = self.source_text[src]

            if raw_c in " \r\n\t":
                # Preserve horizontal spaces only right after leading '=' for Unset ('= .').
                if (
                    norm_chars
                    and all(c in ("=", " ", "\t") for c in norm_chars)
                    and raw_c in " \t"
                ):
                    norm_chars.append(raw_c)
                    norm_to_src.append(src)
                    src += 1
                    continue
                break

            if self.source_text.startswith("(*", src):
                break

            if raw_c == "\\":
                if src + 1 < len(self.source_text):
                    next_c = self.source_text[src + 1]
                    if next_c in BOXING_CONSTRUCT_SUFFIXES or next_c == "\n":
                        break
                try:
                    escape_str, next_src = self._parse_escape_at(src)
                except (EscapeSyntaxError, NamedCharacterSyntaxError) as escape_error:
                    if norm_chars and self.is_inside_box:
                        break
                    self.feeder.message(
                        escape_error.name, escape_error.tag, *escape_error.args
                    )
                    raise
                for ec in escape_str:
                    norm_chars.append(ec)
                    norm_to_src.append(src)
                src = next_src
                continue

            if norm_chars and raw_c in _WINDOW_STOP_DELIMITERS:
                if not (self.mode == "name-pattern" and raw_c == '"'):
                    break

            norm_chars.append(raw_c)
            norm_to_src.append(src)
            src += 1

            # Single-character structural delimiters are complete on their own.
            if len(norm_chars) == 1 and norm_chars[0] in _WINDOW_STOP_DELIMITERS:
                if not (self.mode == "name-pattern" and norm_chars[0] == '"'):
                    break

        norm_to_src.append(src)
        return "".join(norm_chars), norm_to_src

    def next(self) -> Token:
        """Returns the next token from self.source_text."""
        self._skip_blank()
        source_text = self.source_text

        if self.pos >= len(source_text):
            return Token(TokenTag.END, "", len(source_text))

        ch = source_text[self.pos]

        # Raw '"' opens a String literal; escaped quotes (\.22, \[RawDoubleQuote]) never do.
        if ch == '"' and self.mode == "expr":
            self._norm_text = source_text
            self._norm_to_src = None
            return self.t_String(None)

        # Filename mode and linear-syntax box operators operate directly on raw source_text.
        is_box_escape = (
            ch == "\\"
            and self.pos + 1 < len(source_text)
            and source_text[self.pos + 1] in BOXING_CONSTRUCT_SUFFIXES
        )
        if self.mode == "filename" or is_box_escape:
            scan_text = source_text
            scan_pos = self.pos
            self._norm_text = source_text
            self._norm_to_src = None
        else:
            scan_text, norm_to_src = self._read_normalized_window(self.pos)
            if not scan_text:
                return Token(TokenTag.END, "", len(self.source_text))
            scan_pos = 0
            self._norm_text = scan_text
            self._norm_to_src = norm_to_src

        indices = self.token_indices.get(scan_text[scan_pos], ())
        pattern_match: re.Match | None = None
        tag: str = TokenTag.INVALID
        if indices:
            for index in indices:
                tag, pattern = self.tokens[index]
                pattern_match = pattern.match(scan_text, scan_pos)
                if pattern_match is not None:
                    break
        else:
            for tag, pattern in self.tokens:
                pattern_match = pattern.match(scan_text, scan_pos)
                if pattern_match is not None:
                    break

        if pattern_match is None:
            err_tag, pre_str, post_str = self.sntx_message(self._map_pos(scan_pos))
            raise SyntaxError(err_tag, pre_str, post_str)

        # Escaped quote at token start must not dispatch to t_String.
        if tag == TokenTag.STRING and self._norm_to_src is not None:
            text = pattern_match.group(0)
            self.feeder.message("Syntax", "sntxi", text)
            raise InvalidSyntaxError("Syntax", "sntxi", text)

        override = getattr(self, "t_" + tag, None)
        if override is not None:
            return override(pattern_match)

        text = pattern_match.group(0)
        token_pos = self._map_pos(pattern_match.start(0))
        self.pos = self._map_pos(pattern_match.end(0))
        return Token(tag, text, token_pos)

    def _skip_blank(self):
        """Skip whitespace, comments (* ... *), and \\\n line continuations."""
        comment: list[int] = []  # offset of comment start positions
        while True:
            if self.pos >= len(self.source_text):
                if comment:
                    self.get_more_input()
                else:
                    break
            if comment:
                if self.source_text.startswith("(*", self.pos):
                    comment.append(self.pos)
                    self.pos += 2
                elif self.source_text.startswith("*)", self.pos):
                    comment.pop()
                    self.pos += 2
                else:
                    self.pos += 1
            elif self.source_text.startswith("(*", self.pos):
                comment.append(self.pos)
                self.pos += 2
            elif self.source_text[self.pos] in " \r\n\t":
                self.pos += 1
            elif self.source_text.startswith("\\\n", self.pos):
                self.pos += 2
            else:
                break

    def _token_mode(self, pattern_match: re.Match, tag: str, mode: str) -> Token:
        """Create a Token from pattern_match and switch token-scanning mode."""
        text = pattern_match.group(0)
        token_pos = self._map_pos(pattern_match.start(0))
        self.pos = self._map_pos(pattern_match.end(0))
        self.change_token_scanning_mode(mode)
        return Token(tag, text, token_pos)

    def t_Filename(self, pattern_match: re.Match) -> Token:
        """Scan for ``Filename`` token and restore "expr" mode."""
        return self._token_mode(pattern_match, TokenTag.FILENAME, "expr")

    def t_Get(self, pattern_match: re.Match) -> Token:
        """Scan for a ``Get`` token and enter "filename" mode."""
        return self._token_mode(pattern_match, TokenTag.GET, "filename")

    def t_Number(self, pattern_match: re.Match) -> Token:
        """Scan a ``Number`` token, keeping trailing '..' for Repeated."""
        text = pattern_match.group(0)
        end_norm = pattern_match.end(0)
        if self._norm_text[end_norm - 1 : end_norm + 1] == "..":
            # Trailing .. should be ignored. That is, `1..` is `Repeated[1]`.
            text = text[:-1]
            self.pos = self._map_pos(end_norm - 1)
        else:
            self.pos = self._map_pos(end_norm)
        return Token(TokenTag.NUMBER, text, self._map_pos(pattern_match.start(0)))

    def t_Put(self, pattern_match: re.Match) -> Token:
        """Scan for a ``Put`` token and enter "filename" mode."""
        return self._token_mode(pattern_match, TokenTag.PUT, "filename")

    def t_PutAppend(self, pattern_match: re.Match) -> Token:
        """Scan for a ``PutAppend`` token and enter "filename" mode."""
        return self._token_mode(pattern_match, TokenTag.PUT_APPEND, "filename")

    # THINK ABOUT:
    # The routine below is not strictly needed since the *parser* now sets the token mode.
    # However, in standalone token reading, that is, without the parser,
    # having this will give more correct answers. In particular,
    # it makes mathics3-tokens give more correct answers, and
    # test_tokeniser has a test that ??X identifies X as a NamePattern.
    # If this is removed, test_information() of test_tokeniser should be changed.
    def t_QuestionQuestion(self, pattern_match: re.Match) -> Token:
        """Scan for ``QuestionQuestion`` token and enter "name-pattern" mode."""
        return self._token_mode(
            pattern_match, TokenTag.QUESTION_QUESTION, "name-pattern"
        )

    def t_String(self, _: re.Match | None) -> Token:
        """Scan a quoted String literal starting at self.pos."""
        end = None
        start_pos = self.pos
        self.pos += 1  # skip opening '"'
        newlines = []
        result = ""

        while True:
            if self.pos >= len(self.source_text):
                if end is None:
                    self.get_more_input()
                    newlines.append(self.pos)
                else:
                    break
            char = self.source_text[self.pos]
            if char == '"':
                self.pos += 1
                end = self.pos
                break

            if char == "\\":
                if self.pos + 1 == len(self.source_text):
                    self.get_more_input()
                self.pos += 1
                try:
                    escape_str, self.pos = parse_escape_sequence(
                        self.source_text, self.pos, is_in_string=True
                    )
                except NamedCharacterSyntaxError as escape_error:
                    self.feeder.message(
                        escape_error.name, escape_error.tag, *escape_error.args
                    )
                    raise
                except EscapeSyntaxError as escape_error:
                    escaped_char = self.source_text[self.pos]
                    if escaped_char in BOXING_CONSTRUCT_SUFFIXES or escaped_char in (
                        "{",
                        "}",
                    ):
                        result += "\\" + escaped_char
                        self.pos += 1
                    else:
                        self.feeder.message(
                            escape_error.name, escape_error.tag, *escape_error.args
                        )
                        raise
                else:
                    result += escape_str
            else:
                result += self.source_text[self.pos]
                self.pos += 1

        return Token(TokenTag.STRING, f'"{result}"', start_pos)

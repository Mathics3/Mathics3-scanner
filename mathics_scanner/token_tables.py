"""
Lexical patterns, token dispatch tables, and module initialization for Tokeniser.
"""

import itertools
import re
import string
from typing import Final, Sequence

from mathics_scanner.characters import (
    LETTERLIKES,
    LETTERS,
    NAME_TO_WL_UNICODE,
    NAMED_CHARACTERS,
    OPERATOR_DATA,
)
from mathics_scanner.token_tags import TokenTag

CHARACTER_TO_OPERATOR: Final[dict[str, str]] = OPERATOR_DATA["character-to-operator"]
OPERATOR_PRECEDENCES: Final[dict[str, int]] = OPERATOR_DATA["operator-precedences"]
OPERATOR_NAMES: Final[set[str]] = set(OPERATOR_PRECEDENCES.keys())

# String of the final character of a "box-operators" value,
# used in t_String and box-operator dispatch.
BOXING_CONSTRUCT_SUFFIXES: set[str] = {
    "%",
    "/",
    "@",
    "+",
    "_",
    "&",
    "!",
    "^",
    "`",
    "*",
    "(",
    ")",
}

# Populated by init_module()
FILENAME_TOKENS: list[tuple[str, re.Pattern]] = []
NAME_PATTERN_TOKENS: list[tuple[str, re.Pattern]] = []
TOKENS: list[tuple[str, re.Pattern]] = []
TOKEN_INDICES: dict[str, tuple[int, ...]] = {}

NUMBER_PATTERN = r"""
( (?# Two possible forms depending on whether base is specified)
    (\d+\^\^([a-zA-Z0-9]+\.?[a-zA-Z0-9]*|[a-zA-Z0-9]*\.?[a-zA-Z0-9]+))
    | (\d+\.?\d*|\d*\.?\d+)
)
(``?(\+|-)?(\d+\.?\d*|\d*\.?\d+)|`)?        (?# Precision / Accuracy)
(\*\^(\+|-)?\d+)?                           (?# Exponent)
"""

# Metacharacters allowed in Information (?? and ?) operands.
NAMES_WILDCARDS: Final[str] = "@*"

symbol_first_letter: Final[str] = f"{LETTERS}{LETTERLIKES}"
symbol_first_letter_with_names_wildcard: Final[str] = (
    symbol_first_letter + NAMES_WILDCARDS
)

base_symbol_pattern: Final[str] = rf"((?![0-9])([0-9${symbol_first_letter}])+)"
base_symbol_pattern_with_names_wildcard: Final[str] = (
    rf"((?![0-9])([0-9${symbol_first_letter_with_names_wildcard}])+)"
)

FULL_SYMBOL_PATTERN_STR: Final[str] = (
    rf"(`?{base_symbol_pattern}(`{base_symbol_pattern})*)"
)

FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_STR: Final[
    str
] = rf"""
(?P<quote>\"?)                              (?# Opening quotation mark)
    (`?{base_symbol_pattern_with_names_wildcard}
    (`{base_symbol_pattern_with_names_wildcard})*)
(?P=quote)                                  (?# Closing quotation mark)
"""

pattern_pattern = rf"{FULL_SYMBOL_PATTERN_STR}?_(\.|(__?)?{FULL_SYMBOL_PATTERN_STR}?)?"
slot_pattern = rf"\#(\d+|{base_symbol_pattern})?"
FILENAME_PATTERN = r"""
(?P<quote>\"?)                              (?# Opening quotation mark)
    [a-zA-Z0-9\`/\.\\\!\-\:\_\$\*\~\?]+     (?# Literal characters)
(?P=quote)                                  (?# Closing quotation mark)
"""

base_names_pattern = rf"((?![0-9])([0-9${LETTERS}{LETTERLIKES}{NAMES_WILDCARDS}])+)"
full_names_pattern = rf"(`?{base_names_pattern}(`{base_names_pattern})*)"

# FIXME: eventually, we will migrate token names to the CodeTokenize name and then this table will be superfluous.
MATHICS3_TAG_TO_CODETOKENIZE: Final[dict[str, str]] = {
    TokenTag.ADD_TO: "PlusEqual",
    TokenTag.ALTERNATIVES: "Bar",
    TokenTag.AND: "AmpAmp",
    TokenTag.APPLY: "AtAt",
    TokenTag.CAP: "LongName`Cap",
    TokenTag.CUP: "LongName`Cup",
    TokenTag.DECREMENT: "MinusMinus",
    TokenTag.DIVIDE: "Slash",
    TokenTag.DIVIDE_BY: "SlashEqual",
    TokenTag.EQUAL: "EqualEqual",
    TokenTag.FACTORIAL: "Bang",
    TokenTag.FACTORIAL2: "BangBang",
    TokenTag.FUNCTION: "Amp",
    TokenTag.GET: "LessLess",
    TokenTag.INCREMENT: "PlusPlus",
    TokenTag.INFIX: "Tilde",
    TokenTag.INTERPRETED_BOX: "LinearSequence`Bang",
    TokenTag.MAP_APPLY: "AtAtAt",
    TokenTag.MESSAGE_NAME: "ColonColon",
    TokenTag.OR: "BarBar",
    TokenTag.PATTERN: "Under",
    TokenTag.PATTERN_TEST: "Question",
    TokenTag.POSTFIX: "SlashSlash",
    TokenTag.PREFIX: "At",
    TokenTag.PUT: "GreaterGreater",
    TokenTag.RAW_COMMA: "Comma",
    TokenTag.RULE: "MinusGreater",
    TokenTag.RULE_DELAYED: "ColonGreater",
    TokenTag.REPLACE_ALL: "SlashDot",
    TokenTag.REPLACE_REPEATED: "SlashSlashDot",
    TokenTag.SAME_Q: "EqualEqualEqual",
    TokenTag.SET: "Equal",
    TokenTag.SET_DELAYED: "ColonEqual",
    TokenTag.SLOT: "Hash",
    TokenTag.SLOT_SEQUENCE: "HashHash",
    TokenTag.SUBTRACT_FROM: "MinusEqual",
    TokenTag.TIMES: "Star",
    TokenTag.TIMES_BY: "StarEqual",
    TokenTag.UNEQUAL: "BangEqual",
}

# Leading-character dispatch buckets for ASCII tokens.
# TODO: generate operator buckets from operators.json via generate/operators.py
# (`plain-operator-tokens` is already emitted), leaving only non-operator lexical
# rules (String, Slot, Out, Number, etc.) in code.
LITERAL_TOKENS: dict[str, tuple[str, ...]] = {
    "!": (TokenTag.UNEQUAL, TokenTag.FACTORIAL2, TokenTag.FACTORIAL),
    '"': (TokenTag.STRING,),
    "#": (TokenTag.SLOT_SEQUENCE, TokenTag.SLOT),
    "%": (TokenTag.OUT,),
    "&": (TokenTag.AND, TokenTag.FUNCTION),
    "'": (TokenTag.DERIVATIVE,),
    "(": (TokenTag.OPEN_PAREN,),
    ")": (TokenTag.CLOSE_PAREN,),
    "*": (TokenTag.NON_COMMUTATIVE_MULTIPLY, TokenTag.TIMES_BY, TokenTag.TIMES),
    "+": (TokenTag.INCREMENT, TokenTag.ADD_TO, TokenTag.PLUS),
    ",": (TokenTag.RAW_COMMA,),
    "-": (TokenTag.DECREMENT, TokenTag.SUBTRACT_FROM, TokenTag.RULE, TokenTag.MINUS),
    ".": (TokenTag.NUMBER, TokenTag.REPEATED_NULL, TokenTag.REPEATED, TokenTag.DOT),
    "/": (
        TokenTag.MAP_ALL,
        TokenTag.REPLACE_REPEATED,
        TokenTag.MAP,
        TokenTag.DIVIDE_BY,
        TokenTag.REPLACE_ALL,
        TokenTag.RIGHT_COMPOSITION,
        TokenTag.POSTFIX,
        TokenTag.TAG_SET,
        TokenTag.CONDITION,
        TokenTag.DIVIDE,
    ),
    ":": (
        TokenTag.MESSAGE_NAME,
        TokenTag.RULE_DELAYED,
        TokenTag.SET_DELAYED,
        TokenTag.RAW_COLON,
    ),
    ";": (TokenTag.SPAN, TokenTag.SEMICOLON),
    "<": (
        TokenTag.LESS_BAR,
        TokenTag.UNDIRECTED_EDGE,
        TokenTag.GET,
        TokenTag.STRING_JOIN,
        TokenTag.LESS_EQUAL,
        TokenTag.LESS,
    ),
    "=": (
        TokenTag.SAME_Q,
        TokenTag.UNSAME_Q,
        TokenTag.EQUAL,
        TokenTag.UNSET,
        TokenTag.SET,
    ),
    ">": (
        TokenTag.PUT_APPEND,
        TokenTag.PUT,
        TokenTag.GREATER_EQUAL,
        TokenTag.GREATER,
    ),
    "?": (TokenTag.QUESTION_QUESTION, TokenTag.PATTERN_TEST),
    "@": (
        TokenTag.MAP_APPLY,
        TokenTag.APPLY,
        TokenTag.COMPOSITION,
        TokenTag.PREFIX,
    ),
    "[": (TokenTag.OPEN_SQUARE,),
    "\\": (
        TokenTag.LINEAR_SYNTAX_STAR,
        TokenTag.LEFT_ROW_BOX,
        TokenTag.RIGHT_ROW_BOX,
        TokenTag.INTERPRETED_BOX,
        TokenTag.SUPERSCRIPT_BOX,
        TokenTag.SUBSCRIPT_BOX,
        TokenTag.OVERSCRIPT_BOX,
        TokenTag.UNDERSCRIPT_BOX,
        TokenTag.OTHERSCRIPT_BOX,
        TokenTag.FRACTION_BOX,
        TokenTag.SQRT_BOX,
        TokenTag.RADICAL_BOX,
        TokenTag.FORM_BOX,
        TokenTag.RAW_BACKSLASH,
    ),
    "]": (TokenTag.CLOSE_SQUARE,),
    "^": (TokenTag.UP_SET_DELAYED, TokenTag.UP_SET, TokenTag.POWER),
    "_": (TokenTag.PATTERN,),
    "`": (TokenTag.PATTERN, TokenTag.SYMBOL),
    "|": (
        TokenTag.BAR_GREATER,
        TokenTag.OR,
        TokenTag.FUNCTION,
        TokenTag.ALTERNATIVES,
    ),
    "{": (TokenTag.OPEN_CURLY,),
    "}": (TokenTag.CLOSE_CURLY,),
    "~": (TokenTag.STRING_EXPRESSION, TokenTag.INFIX),
}


def compile_pattern(pattern: str) -> re.Pattern:
    """Compile a pattern from a regular expression in verbose mode."""
    return re.compile(pattern, re.VERBOSE)


FULL_SYMBOL_PATTERN_RE: re.Pattern = compile_pattern(FULL_SYMBOL_PATTERN_STR)
FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_RE: Final[re.Pattern] = compile_pattern(
    FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_STR
)


def is_symbol_name(text: str) -> bool:
    """Return True if text is a valid Wolfram Language Symbol identifier."""
    return FULL_SYMBOL_PATTERN_RE.sub("", text) == ""


def compile_tokens(
    token_list: Sequence[tuple[str, str]],
) -> list[tuple[str, re.Pattern]]:
    """Compile a list of (tag, regex_pattern) pairs into (tag, re.Pattern)."""
    return [(tag, compile_pattern(pattern)) for tag, pattern in token_list]


def find_indices(
    literals: dict[str, tuple[str, ...]], *, all_occurrences: bool = False
) -> dict[str, tuple[int, ...]]:
    """Map each leading character to matching indices inside TOKENS."""
    tag_to_indices: dict[str, list[int]] = {}
    for i, (tag, _) in enumerate(TOKENS):
        if all_occurrences or tag not in tag_to_indices:
            tag_to_indices.setdefault(tag, []).append(i)

    literal_indices: dict[str, tuple[int, ...]] = {}
    for key, tags in literals.items():
        indices: list[int] = []
        for tag in tags:
            tag_indices = tag_to_indices.get(tag)
            assert (
                tag_indices is not None
            ), f"problem matching tokens for symbol {key} having tags {tags}"
            indices.extend(tag_indices)
        literal_indices[key] = tuple(indices)
    return literal_indices


# FIXME: token names here may migrate to CodeTokenize glyph-based names
# (see MATHICS3_TAG_TO_CODETOKENIZE) in coordination with mathics-core's parser.
def _explicit_expression_tokens() -> list[tuple[str, str]]:
    return [
        (TokenTag.LINEAR_SYNTAX_STAR, r" \\[*]"),
        (TokenTag.DEFINITION, r"\? "),
        (TokenTag.GET, r"\<\<"),
        (TokenTag.QUESTION_QUESTION, r"\?\? "),
        (TokenTag.MESSAGE_NAME, r" \:\: "),
        (TokenTag.NUMBER, NUMBER_PATTERN),
        (TokenTag.OUT, r"\%(\%+|\d+)?"),
        (TokenTag.PATTERN, pattern_pattern),
        (TokenTag.PUT, r"\>\>"),
        (TokenTag.PUT_APPEND, r"\>\>\>"),
        (TokenTag.RAW_COMMA, r" \, "),
        (TokenTag.LESS_BAR, r" \<\| "),
        (TokenTag.OPEN_CURLY, r" \{ "),
        (TokenTag.OPEN_PAREN, r" \( "),
        (TokenTag.OPEN_SQUARE, r" \[ "),
        (TokenTag.BAR_GREATER, r" \|\> "),
        (TokenTag.CLOSE_CURLY, r" \} "),
        (TokenTag.CLOSE_SQUARE, r" \] "),
        (TokenTag.CLOSE_PAREN, r" \) "),
        (TokenTag.SLOT, slot_pattern),
        (TokenTag.SLOT_SEQUENCE, r"\#\#\d*"),
        (TokenTag.SPAN, r" \;\; "),
        (TokenTag.STRING, r'"'),
        (TokenTag.SYMBOL, FULL_SYMBOL_PATTERN_STR),
        # Enclosing Box delimiters & linear syntax box operators
        (TokenTag.LEFT_ROW_BOX, r" \\\( "),
        (TokenTag.RIGHT_ROW_BOX, r" \\\) "),
        (TokenTag.FORM_BOX, r" \\\` "),
        (TokenTag.FRACTION_BOX, r" \\\/ "),
        (TokenTag.INTERPRETED_BOX, r" \\\! "),
        (TokenTag.OTHERSCRIPT_BOX, r" \\\% "),
        (TokenTag.OVERSCRIPT_BOX, r" \\\& "),
        (TokenTag.RADICAL_BOX, r" \\\@ "),
        (TokenTag.SQRT_BOX, r" \\\@ "),
        (TokenTag.SUBSCRIPT_BOX, r" \\\_ "),
        (TokenTag.SUPERSCRIPT_BOX, r" \\\^ "),
        (TokenTag.UNDERSCRIPT_BOX, r" \\\+ "),
        # Explicit core ASCII & WL-Unicode operator rules
        (TokenTag.ADD_TO, r" \+\= "),
        (TokenTag.ALTERNATIVES, r" \| "),
        (TokenTag.AND, rf" (\&\&) | {NAMED_CHARACTERS['And']} "),
        (TokenTag.APPLY, r" \@\@ "),
        (TokenTag.COMPOSITION, r" \@\* "),
        (TokenTag.CONDITION, r" \/\; "),
        (TokenTag.CONJUGATE, f" {NAMED_CHARACTERS['Conjugate']} "),
        (
            TokenTag.CONJUGATE_TRANSPOSE,
            f" {NAME_TO_WL_UNICODE['ConjugateTranspose']} ",
        ),
        (
            TokenTag.CROSS,
            f" {NAME_TO_WL_UNICODE['Cross']} | {NAMED_CHARACTERS['Cross']} ",
        ),
        (TokenTag.DECREMENT, r" \-\- "),
        (TokenTag.DEL, rf" {NAMED_CHARACTERS['Del']} "),
        (
            TokenTag.DIRECTED_EDGE,
            f" -> | {NAME_TO_WL_UNICODE['DirectedEdge']} | {NAMED_CHARACTERS['DirectedEdge']} ",
        ),
        (
            TokenTag.DIFFERENTIAL_D,
            f" {NAME_TO_WL_UNICODE['DifferentialD']} | {NAMED_CHARACTERS['DifferentialD']} ",
        ),
        (TokenTag.DIVIDE, rf" \/| {NAMED_CHARACTERS['Divide']} "),
        (TokenTag.DIVIDE_BY, r" \/\=  "),
        (
            TokenTag.EQUAL,
            rf" (\=\=) | {NAME_TO_WL_UNICODE['Equal']} | {NAMED_CHARACTERS['Equal']} | \uf7d9 ",
        ),
        (TokenTag.FACTORIAL, r" \! "),
        (TokenTag.FACTORIAL2, r" \!\! "),
        (TokenTag.FOR_ALL, rf" {NAMED_CHARACTERS['ForAll']} "),
        (
            TokenTag.FUNCTION,
            rf" \& | {NAME_TO_WL_UNICODE['Function']} | {NAMED_CHARACTERS['Function']} | \|-> ",
        ),
        (TokenTag.GREATER, r" \> "),
        (TokenTag.GREATER_EQUAL, rf" (\>\=) | {NAMED_CHARACTERS['GreaterEqual']} "),
        (
            TokenTag.HERMITIAN_CONJUGATE,
            rf" {NAME_TO_WL_UNICODE['HermitianConjugate']} ",
        ),
        (TokenTag.IMPLIES, rf" {NAME_TO_WL_UNICODE['Implies']} "),
        (TokenTag.INCREMENT, r" \+\+ "),
        (TokenTag.INTEGRAL, f" {NAME_TO_WL_UNICODE['Integral']} "),
        (TokenTag.INTERSECTION, rf" {NAMED_CHARACTERS['Intersection']} "),
        (TokenTag.LESS, r" \< "),
        (TokenTag.LESS_EQUAL, rf" (\<\=) | {NAMED_CHARACTERS['LessEqual']} "),
        (TokenTag.MAP, r" \/\@ "),
        (TokenTag.MAP_ALL, r" \/\/\@ "),
        (TokenTag.MAP_APPLY, r" \@\@\@ "),
        (TokenTag.MINUS, r" \- "),
        (TokenTag.NAND, rf" {NAMED_CHARACTERS['Nand']} "),
        (TokenTag.NON_COMMUTATIVE_MULTIPLY, r" \*\* "),
        (TokenTag.NOR, rf" {NAMED_CHARACTERS['Nor']} "),
        (TokenTag.NOT, rf" {NAMED_CHARACTERS['Not']} "),
        (TokenTag.NOT_ELEMENT, rf" {NAMED_CHARACTERS['NotElement']} "),
        (TokenTag.NOT_EXISTS, rf" {NAMED_CHARACTERS['NotExists']} "),
        (TokenTag.OR, rf" (\|\|) | {NAMED_CHARACTERS['Or']} "),
        (TokenTag.PATTERN_TEST, r" \? "),
        (TokenTag.PLUS, r" \+ "),
        (TokenTag.POSTFIX, r" \/\/ "),
        (TokenTag.POWER, r" \^ "),
        (TokenTag.PREFIX, r" \@ "),
        (TokenTag.RAW_BACKSLASH, r" \\ "),
        (TokenTag.RAW_COLON, r" \: "),
        (TokenTag.REPEATED, r" \.\. "),
        (TokenTag.REPEATED_NULL, r" \.\.\. "),
        (TokenTag.REPLACE_ALL, r" \/\. "),
        (TokenTag.REPLACE_REPEATED, r" \/\/\. "),
        (TokenTag.RIGHT_COMPOSITION, r" \/\* "),
        (
            TokenTag.RULE,
            rf" (\-\>)| {NAME_TO_WL_UNICODE['Rule']} | {NAMED_CHARACTERS['Rule']} ",
        ),
        (
            TokenTag.RULE_DELAYED,
            rf" (\:\>)| {NAME_TO_WL_UNICODE['RuleDelayed']} | {NAMED_CHARACTERS['RuleDelayed']} ",
        ),
        (TokenTag.SAME_Q, r" \=\=\= "),
        (TokenTag.SEMICOLON, r" \; "),
        (TokenTag.SET, r" \= "),
        (TokenTag.SET_DELAYED, r" \:\= "),
        (
            TokenTag.SQUARE,
            rf" {NAME_TO_WL_UNICODE['Square']} | {NAMED_CHARACTERS['Square']}",
        ),
        (TokenTag.STRING_EXPRESSION, r" \~\~ "),
        (TokenTag.STRING_JOIN, r" \<\> "),
        (TokenTag.SUBTRACT_FROM, r" \-\=  "),
        (TokenTag.TAG_SET, r" \/\: "),
        (TokenTag.TIMES, rf" \*|{NAMED_CHARACTERS['Times']} "),
        (TokenTag.TIMES_BY, r" \*\= "),
        (
            TokenTag.TRANSPOSE,
            rf" {NAME_TO_WL_UNICODE['Transpose']} | {NAMED_CHARACTERS['Transpose']} ",
        ),
        (TokenTag.UNEQUAL, rf" (\!\= ) | {NAMED_CHARACTERS['NotEqual']} "),
        (TokenTag.UNION, rf" {NAMED_CHARACTERS['Union']} "),
        (TokenTag.UNSAME_Q, r" \=\!\= "),
        (TokenTag.XNOR, rf" {NAME_TO_WL_UNICODE['Xnor']} "),
        (TokenTag.XOR, rf" {NAMED_CHARACTERS['Xor']} "),
        (
            TokenTag.UNDIRECTED_EDGE,
            rf" (\<\-\>)|{NAME_TO_WL_UNICODE['UndirectedEdge']} | {NAMED_CHARACTERS['UndirectedEdge']} ",
        ),
        # Allow whitespace between '=' and '.', but avoid e.g. x=.01
        (TokenTag.UNSET, r" \=\s*\.(?!\d|\.) "),
        (TokenTag.UP_SET, r" \^\= "),
        (TokenTag.UP_SET_DELAYED, r" \^\:\= "),
        (
            TokenTag.VERTICAL_SEPARATOR,
            rf" {NAME_TO_WL_UNICODE['VerticalSeparator']} ",
        ),
    ]


def init_module() -> None:
    """Initialize compiled token tables and dispatch indices from operators.json."""
    BOXING_CONSTRUCT_SUFFIXES.clear()
    BOXING_CONSTRUCT_SUFFIXES.update(
        {
            op_str[-1]
            for op_str in itertools.chain.from_iterable(
                OPERATOR_DATA["box-operators"].values()
            )
        }
        | {"*", ")", "("}
    )

    tokens: list[tuple[str, str]] = _explicit_expression_tokens()

    # Pre-sorted longest-spelling-first at JSON table generation time.
    tokens.extend(
        (operator_name, rf" {re.escape(spelling)} ")
        for operator_name, spelling in OPERATOR_DATA["plain-operator-tokens"]
    )

    for table_name in (
        "box-operators",
        "no-meaning-infix-operators",
        "no-meaning-prefix-operators",
        "no-meaning-postfix-operators",
    ):
        for operator_name, unicode_val in OPERATOR_DATA[table_name].items():
            if isinstance(unicode_val, list):
                unicode_val = unicode_val[0]
            if unicode_val:
                tokens.append((operator_name, rf" {re.escape(unicode_val)} "))

    for c in string.ascii_letters:
        LITERAL_TOKENS[c] = (TokenTag.PATTERN, TokenTag.SYMBOL)
    LITERAL_TOKENS["$"] = (TokenTag.PATTERN, TokenTag.SYMBOL)

    for c in string.digits:
        LITERAL_TOKENS[c] = (TokenTag.NUMBER,)

    filename_tokens: list[tuple[str, str]] = [(TokenTag.FILENAME, FILENAME_PATTERN)]
    name_pattern_tokens: list[tuple[str, str]] = [
        (TokenTag.NAME_PATTERN, FULL_SYMBOL_PATTERN_WITH_NAMES_WILDCARD_STR)
    ]

    TOKENS.clear()
    TOKEN_INDICES.clear()
    FILENAME_TOKENS.clear()
    NAME_PATTERN_TOKENS.clear()

    TOKENS.extend(compile_tokens(tokens))
    TOKEN_INDICES.update(find_indices(LITERAL_TOKENS))
    unicode_buckets = {
        ch: tuple(tags)
        for ch, tags in OPERATOR_DATA.get("unicode-operator-buckets", {}).items()
        if ch not in LITERAL_TOKENS and tags
    }
    TOKEN_INDICES.update(find_indices(unicode_buckets, all_occurrences=True))
    FILENAME_TOKENS.extend(compile_tokens(filename_tokens))
    NAME_PATTERN_TOKENS.extend(compile_tokens(name_pattern_tokens))


init_module()

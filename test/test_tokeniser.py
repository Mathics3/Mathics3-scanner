"""
Tests translation from strings to sequences of tokens.
"""

import random
import sys
from typing import Final

import pytest

from mathics_scanner.characters import OPERATOR_DATA
from mathics_scanner.errors import (
    EscapeSyntaxError,
    IncompleteSyntaxError,
    InvalidSyntaxError,
    SyntaxError,
)
from mathics_scanner.feed import MultiLineFeeder, SingleLineFeeder
from mathics_scanner.location import ContainerKind
from mathics_scanner.tokeniser import LITERAL_TOKENS, Token, Tokeniser, is_symbol_name

OPERATOR_TO_STRING: Final[dict[str, tuple[str, ...]]] = OPERATOR_DATA[
    "operator-to-string"
]


def check_number(source_code: str):
    token = single_token(source_code)
    assert token, Token("Number", source_code, 0)


def check_symbol(source_code: str):
    token = single_token(source_code)
    assert token, Token("Symbol", source_code, 0)


def escape_syntax_error(error_message: str):
    with pytest.raises(EscapeSyntaxError):
        tokens(error_message)


def incomplete_error(error_message: str):
    with pytest.raises(IncompleteSyntaxError):
        tokens(error_message)


def invalid_error(error_message: str):
    with pytest.raises(InvalidSyntaxError):
        tokens(error_message)


def multiline_tokens(tokenizer) -> list[Token]:
    tokens = []
    while True:
        token = tokenizer.next()
        if token.tag == "END":
            break
        else:
            tokens.append(token)
    return tokens


def scanner_error(error_message):
    with pytest.raises(SyntaxError):
        tokens(error_message)


def single_token(source_code) -> Token:
    toks = tokens(source_code)
    assert len(toks) == 1
    token = toks[0]
    return token


def syntax_error(error_message: str, failure_message: str):
    with pytest.raises(SyntaxError):
        tokens(error_message)
        # If this point is reached,
        # report an assert-failure message given to us.
        pytest.fail(failure_message)


def tags(source_code):
    return [token.tag for token in tokens(source_code)]


def tokens(source_code) -> list[Token]:
    tokeniser = Tokeniser(
        SingleLineFeeder(source_code, "<tokens>", ContainerKind.STRING)
    )
    tokens = []
    while True:
        token = tokeniser.next()
        if token.tag == "END":
            break
        else:
            tokens.append(token)
    return tokens


def test_LITERAL_TOKENS_dict():
    for start_character, token_names in LITERAL_TOKENS.items():
        if len(token_names) < 2:
            continue
        last_token_name = token_names[0]

        if last_token_name in (
            "BarGreater",
            "LessBar",
            "LinearSyntaxStar",
            "Number",
            "Pattern",
            "Symbol",
            "RawColon",
            "Unequal",  # FIXME reinstate this
            "SlotSequence",  # FIXME reinstate this after ToString is fixes
        ):
            continue
        # In the case of Function, there are several strings representations
        # We need to use the one that has start charcter in it.
        OPERATOR_TO_STRING[last_token_name]
        for last_operator in reversed(OPERATOR_TO_STRING[last_token_name]):
            if start_character == last_operator[0]:
                break
        else:
            assert False, f"I did not find an operator for {start_character}"

        last_length = len(last_operator)
        for token_name in token_names[1:]:
            # Function should not be in the list below.
            # But right now it is has different symbols & and |->
            # with the same name "Function"
            if token_name in (
                "Number",
                "RawColon",
                "Semicolon",
                "Greater",  # FIXME reinstate this
                "Function",  # FIXME reinstate this
                "Slot",  # FIXME reinstate this after ToString is corrected.
            ):
                continue
            for operator in reversed(OPERATOR_TO_STRING[token_name]):
                if start_character == operator[0]:
                    break
            else:
                assert (
                    False
                ), f"Did not find an in {start_character} an operator named {token_name}"
            operator = OPERATOR_TO_STRING[token_name][-1]
            n = len(operator)
            assert last_length >= n, (
                f"Out of order tuple in {start_character}: "
                f"{last_operator} ({last_token_name}) is shorter than {operator} ({token_name})"
            )
            last_length = n
            last_token_name = token_name
            last_operator = operator


def test_accuracy():
    scanner_error("1.5``")
    check_number("1.0``20")
    check_number("1.0``0")
    check_number("1.4``-20")


def test_apply():
    assert tokens("f // x") == [
        Token("Symbol", "f", 0),
        Token("Postfix", "//", 2),
        Token("Symbol", "x", 5),
    ]
    assert tokens("f @ x") == [
        Token("Symbol", "f", 0),
        Token("Prefix", "@", 2),
        Token("Symbol", "x", 4),
    ]
    assert tokens("f ~ x") == [
        Token("Symbol", "f", 0),
        Token("Infix", "~", 2),
        Token("Symbol", "x", 4),
    ]


def test_association():
    assert tokens("<|x -> m|>") == [
        Token("LessBar", "<|", 0),
        Token("Symbol", "x", 2),
        Token("Rule", "->", 4),
        Token("Symbol", "m", 7),
        Token("BarGreater", "|>", 8),
    ]


def test_backslash_named_character():
    r"""Tests \[Backslash] named character"""
    assert tokens(r"\[Backslash]") == [Token("Backslash", "\u2216", 0)]
    incomplete_error("\\")
    assert tokens(r"\[Alpha]") == [
        Token("Symbol", "α", 0),
    ], r"Position in a named character accounts for leading \[ and is not negative"
    assert tokens(r"a + \[Alpha]") == [
        Token("Symbol", "a", 0),
        Token("Plus", "+", 2),
        Token("Symbol", "α", 4),
    ], "Position in a named character should be relative to source position (4) instead of position in named character"
    assert tokens(r"a + \:03b1") == [
        Token("Symbol", "a", 0),
        Token("Plus", "+", 2),
        Token("Symbol", "α", 4),
    ], "Position in a hex-encoded character should be relative to source position (4) instead of position in hex-encoded character"
    assert tokens(r"a \[Integral] b") == [
        Token("Symbol", "a", 0),
        Token("Integral", "∫", 2),
        Token("Symbol", "b", 14),
    ], "Test position of a named character as an operator"


@pytest.mark.parametrize(
    "name",
    [
        "EmptyCircle",
        "EmptyDiamond",
        "EmptyDownTriangle",
        "EmptyRectangle",
        "EmptySet",
        "EmptySmallCircle",
        "EmptySmallSquare",
        "EmptySquare",
        "EmptyUpTriangle",
        "FilledDiamond",
    ],
)
def test_letterlike_geometric_shapes(name):
    r"""WMA documents these as "Letter-like form", so they can stand alone
    as a symbol, e.g. Infix[t, \[EmptySmallCircle]]."""
    assert tags(rf"\[{name}]") == ["Symbol"]
    assert tags(rf"f[x, \[{name}]]") == tags("f[x, y]")


def test_boxes():
    assert tokens("\\(1\\)") == [
        Token("LeftRowBox", "\\(", 0),
        Token("Number", "1", 2),
        Token("RightRowBox", "\\)", 3),
    ]
    assert tokens("\\(\\*RowBox[a]\\)") == [
        Token("LeftRowBox", "\\(", 0),
        Token("LinearSyntaxStar", "\\*", 2),
        Token("Symbol", "RowBox", 4),
        Token("OpenSquare", "[", 10),
        Token("Symbol", "a", 11),
        Token("CloseSquare", "]", 12),
        Token("RightRowBox", "\\)", 13),
    ]


def test_comments():
    assert tokens("(**)") == [], "empty comment"
    assert tokens("(**)1") == [
        Token("Number", "1", 4)
    ], "empty comment with trailing text"
    assert tokens("1(*2*)") == [
        Token("Number", "1", 0)
    ], "empty comment with leading text"
    assert tokens("1 (*2*)") == [
        Token("Number", "1", 0)
    ], "empty comment with leading text and space"
    assert tokens("(* A (* nested comment *) *)") == [], "A nested comment"
    assert tokens(r"(* A \[theta] *)") == [], "Comment with valid escape sequence"
    assert tokens(r"(* A \[unknown] *)") == [], "Comment with invalid escape sequence"


def test_function():
    assert tokens("x&") == [Token("Symbol", "x", 0), Token("Function", "&", 1)]
    assert tokens("x\uf4a1") == [
        Token("Symbol", "x", 0),
        Token("Function", "\uf4a1", 1),
    ]


def test_information():
    assert tokens("??Sin") == [
        Token("QuestionQuestion", "??", 0),
        Token("NamePattern", "Sin", 2),
    ]

    assert tokens("? ?Sin") == [
        Token("PatternTest", "?", 0),
        Token("PatternTest", "?", 2),
        Token("Symbol", "Sin", 3),
    ]


def test_int_repeated():
    assert tokens("1..") == [Token("Number", "1", 0), Token("Repeated", "..", 1)]
    assert tokens("1. .") == [Token("Number", "1.", 0), Token("Dot", ".", 3)]


def test_integeral():
    assert tokens("\u222b x \uf74c y") == [
        Token("Integral", "\u222b", 0),
        Token("Symbol", "x", 2),
        Token("DifferentialD", "\uf74c", 4),
        Token("Symbol", "y", 6),
    ]


def test_is_symbol():
    assert is_symbol_name("Derivative")
    assert not is_symbol_name("98")  # symbols can't start with numbers


def test_multiline_backslash():
    source_code = "a = \\\n5"
    tokenizer = Tokeniser(
        MultiLineFeeder(source_code, "<mltokens>", ContainerKind.STRING)
    )

    assert multiline_tokens(tokenizer) == [
        Token("Symbol", "a", 0),
        Token("Set", "=", 2),
    ]
    tokenizer.source_text = tokenizer.feeder.feed()
    tokenizer.pos = 0
    assert multiline_tokens(tokenizer) == [
        Token("Number", "5", 0),
    ]
    assert tokenizer.feeder.empty(), "Feeder should note two two lines have been read"


def test_number():
    assert tags("1.5") == ["Number"]
    assert tags("1.5*^10") == ["Number"]
    check_number("0")


def test_number_base():
    check_number("8^^23")
    check_number("10*^3")
    check_number("10*^-3")
    check_number("8^^23*^2")


def test_number_big():
    for _ in range(10):
        check_number(str(random.randint(0, sys.maxsize)))
        check_number(str(random.randint(sys.maxsize, sys.maxsize * sys.maxsize)))


def test_number_real():
    check_number("1.5")
    check_number("1.5`")
    check_number("0.0")


def test_pre():
    assert tokens("++x++") == [
        Token("Increment", "++", 0),
        Token("Symbol", "x", 2),
        Token("Increment", "++", 3),
    ]


def test_operators():
    assert tokens(r"1 ∈ Integers") == [
        Token("Number", "1", 0),
        Token("Element", "∈", 2),
        Token("Symbol", "Integers", 4),
    ]
    assert tokens(r"1 \[Element] Integers") == [
        Token("Number", "1", 0),
        Token("Element", "∈", 2),
        Token("Symbol", "Integers", 13),
    ]
    assert tokens(r"1 ∉ Integers") == [
        Token("Number", "1", 0),
        Token("NotElement", "∉", 2),
        Token("Symbol", "Integers", 4),
    ]
    assert tokens(r"1 \[NotElement] Integers") == [
        Token("Number", "1", 0),
        Token("NotElement", "∉", 2),
        Token("Symbol", "Integers", 16),
    ]


def test_precision():
    check_number("1.5`-5")
    check_number("1.5`0")
    check_number("1.5`10")


# String tests (with many more than those
# below are now in test_string_token.py
#
# def test_string():
#     check_string(r'"abc"')
#     incomplete_error(r'"abc')
#     check_string(r'"abc(*def*)"')
#     check_string(r'"a\"b\\c"')
#     incomplete_error(r'"\"')


def test_set():
    assert tokens("x = y") == [
        Token("Symbol", "x", 0),
        Token("Set", "=", 2),
        Token("Symbol", "y", 4),
    ]
    assert tokens("x /: y = z") == [
        Token("Symbol", "x", 0),
        Token("TagSet", "/:", 2),
        Token("Symbol", "y", 5),
        Token("Set", "=", 7),
        Token("Symbol", "z", 9),
    ]


def test_symbol():
    check_symbol("xX")
    check_symbol("context`name")
    check_symbol("`name")
    check_symbol("`context`name")
    syntax_error(
        r"a \[RawBackquote] b", r"\[RawBackquote] should not be treated as an operator"
    )


def test_symbol_ending_after_escaped_letterlike():
    r"""A Symbol that continues with plain letters after an escaped
    letterlike character, up to the end of the input, used to raise
    IndexError."""
    assert tokens(r"x\[Alpha]y") == [Token("Symbol", "x\u03b1y", 0)]
    assert tokens(r"\[Alpha]y") == [Token("Symbol", "\u03b1y", 0)]
    assert tokens(r"x\[Alpha]\[Beta]1") == [Token("Symbol", "x\u03b1\u03b21", 0)]
    assert tokens(r"f[x\[Alpha]y]") == [
        Token("Symbol", "f", 0),
        Token("OpenSquare", "[", 1),
        Token("Symbol", "x\u03b1y", 2),
        Token("CloseSquare", "]", 12),
    ]


def test_string_position():
    """A String token's position is where its opening quote is."""
    assert tokens('"abc"') == [Token("String", '"abc"', 0)]
    assert tokens('f["abc", x]') == [
        Token("Symbol", "f", 0),
        Token("OpenSquare", "[", 1),
        Token("String", '"abc"', 2),
        Token("RawComma", ",", 7),
        Token("Symbol", "x", 9),
        Token("CloseSquare", "]", 10),
    ]
    assert tokens(r'x <> "a\[Alpha]b"') == [
        Token("Symbol", "x", 0),
        Token("StringJoin", "<>", 2),
        Token("String", '"a\u03b1b"', 5),
    ]


def test_unset():
    assert tokens("=.") == [Token("Unset", "=.", 0)]

    assert tokens("= .") == [Token("Unset", "= .", 0)]
    assert tokens("=.5") == [Token("Set", "=", 0), Token("Number", ".5", 1)]
    assert tokens("= ..") == [Token("Set", "=", 0), Token("Repeated", "..", 2)]


def test_token_tag_str_enum_and_completeness():
    """Verify static TokenTag(StrEnum) compatibility and complete coverage."""
    from mathics_scanner.token_tables import (
        FILENAME_TOKENS,
        NAME_PATTERN_TOKENS,
        TOKENS,
    )
    from mathics_scanner.token_tags import TokenTag

    assert isinstance(TokenTag.SYMBOL, str)
    assert TokenTag.SYMBOL == "Symbol"
    assert TokenTag.END == "END"
    assert TokenTag.INVALID == "??invalid"

    known_values = {member.value for member in TokenTag}
    expected_tags = (
        {"END", "??invalid"}
        | {tag for tag, _ in TOKENS}
        | {tag for tag, _ in FILENAME_TOKENS}
        | {tag for tag, _ in NAME_PATTERN_TOKENS}
        | set(OPERATOR_DATA["box-operators"])
        | set(OPERATOR_DATA["no-meaning-infix-operators"])
        | set(OPERATOR_DATA["no-meaning-prefix-operators"])
        | set(OPERATOR_DATA["no-meaning-postfix-operators"])
    )
    missing = expected_tags - known_values
    assert not missing, f"Tags missing from TokenTag: {sorted(missing)}"


def test_token_tag_freshness():
    """Verify committed mathics_scanner/token_tags.py matches operators.yml."""
    from pathlib import Path

    import yaml

    from mathics_scanner.generate.operators import (
        DEFAULT_DATA_DIR,
        DEFAULT_TOKEN_TAGS_PATH,
        compile_tables,
        render_token_tags_module,
    )

    with (
        open(DEFAULT_DATA_DIR / "operators.yml", "r", encoding="utf8") as op_f,
        open(DEFAULT_DATA_DIR / "named-characters.yml", "r", encoding="utf8") as ch_f,
    ):
        op_data = yaml.load(op_f, Loader=yaml.FullLoader)
        ch_data = yaml.load(ch_f, Loader=yaml.FullLoader)

    rendered = render_token_tags_module(compile_tables(op_data, ch_data))
    committed = Path(DEFAULT_TOKEN_TAGS_PATH).read_text(encoding="utf8")
    assert committed == rendered


def test_iterable_tokeniser_protocol():
    """Verify __iter__ / __next__ parity with .next() and EOF StopIteration."""
    from mathics_scanner.token_tags import TokenTag

    src = "f[x + 1] // g"
    it_tok = Tokeniser(SingleLineFeeder(src, "<iter>", ContainerKind.STRING))
    iterated = list(it_tok)
    assert iterated == tokens(src)
    with pytest.raises(StopIteration):
        next(it_tok)
    eof = it_tok.next()
    assert eof.tag == TokenTag.END

    ml = Tokeniser(
        MultiLineFeeder('"hello \nworld" + (* c\n*) x', "<ml>", ContainerKind.STRING)
    )
    assert [(t.tag, t.text) for t in ml] == [
        ("String", '"hello \nworld"'),
        ("Plus", "+"),
        ("Symbol", "x"),
    ]


def test_lazy_escape_normalization_and_carve_out():
    """Verify unified lazy escape normalization, WMA opener carve-out, and offsets."""
    assert not hasattr(Tokeniser, "t_RawBackslash")

    # Multi-form operator & escape equivalence
    assert tokens(r"\.3d\.3d") == [Token("Equal", "==", 0)]
    assert tokens(r"\.2d>") == [Token("Rule", "->", 0)]
    assert tokens(r"100\[RawBackquote]6") == [Token("Number", "100`6", 0)]
    assert tokens(r"100`\[RawBackquote]6") == [Token("Number", "100``6", 0)]
    assert tokens(r"a12\[RawBackquote]b") == [Token("Symbol", "a12`b", 0)]
    assert tokens(r"1\[Element]Integers") == [
        Token("Number", "1", 0),
        Token("Element", "\u2208", 1),
        Token("Symbol", "Integers", 11),
    ]
    assert tokens(r"1\.2e\.2e") == [
        Token("Number", "1", 0),
        Token("Repeated", "..", 1),
    ]
    assert tokens("$Failed") == [Token("Symbol", "$Failed", 0)]
    assert repr(tokens("$Failed")[0]) == "Token('Symbol', '$Failed', 0)"

    # WMA opener carve-out: escaped quotes never open String; escaped '(' never opens (* comment
    invalid_error(r"\.22abc\.22")
    invalid_error(r"\042abc\042")
    assert tokens(r"\.28* c *)") == [
        Token("OpenParen", "(", 0),
        Token("Times", "*", 4),
        Token("Symbol", "c", 6),
        Token("Times", "*", 8),
        Token("CloseParen", ")", 9),
    ]

    # Split escapes across get_more_input() report exact combined source offsets
    split_tok = Tokeniser(
        MultiLineFeeder(
            ["a + \\", "[Alpha] + \\", ".2d> b"], "<ml>", ContainerKind.STRING
        )
    )
    assert list(split_tok) == [
        Token("Symbol", "a", 0),
        Token("Plus", "+", 2),
        Token("Symbol", "\u03b1", 4),
        Token("Plus", "+", 13),
        Token("Rule", "->", 15),
        Token("Symbol", "b", 21),
    ]


def test_precedence_and_lookahead_ordering():
    """Verify concrete prefix/lookahead ordering invariants in dispatch tables."""
    assert tokens(".5") == [Token("Number", ".5", 0)]
    assert tokens("=.5") == [Token("Set", "=", 0), Token("Number", ".5", 1)]
    assert tokens("=.") == [Token("Unset", "=.", 0)]
    assert tokens("!!") == [Token("Factorial2", "!!", 0)]
    assert tokens("|->") == [Token("Function", "|->", 0)]
    assert tokens("===") == [Token("SameQ", "===", 0)]
    assert tokens("==") == [Token("Equal", "==", 0)]
    assert tokens("=") == [Token("Set", "=", 0)]
    assert tokens("nu_/;(nu>0)") == [
        Token("Pattern", "nu_", 0),
        Token("Condition", "/;", 3),
        Token("OpenParen", "(", 5),
        Token("Symbol", "nu", 6),
        Token("Greater", ">", 8),
        Token("Number", "0", 9),
        Token("CloseParen", ")", 10),
    ]
    assert tokens("a;;b") == [
        Token("Symbol", "a", 0),
        Token("Span", ";;", 1),
        Token("Symbol", "b", 3),
    ]
    assert [tuple(item) for item in OPERATOR_DATA["plain-operator-tokens"]] == sorted(
        [tuple(item) for item in OPERATOR_DATA["plain-operator-tokens"]],
        key=lambda item: (-len(item[1]), item[1], item[0]),
    )

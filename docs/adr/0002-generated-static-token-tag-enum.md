# ADR-0002: Generated Static `TokenTag(StrEnum)`

- **Status:** Proposed (Step 1 of [`Mathics3/mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152))
- **Date:** 2026-12-10
- **Related Issues / PRs:** [`Mathics3-scanner#186`](https://github.com/Mathics3/Mathics3-scanner/pull/186), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152)

---

## 1. Context

`Token.tag` in `mathics_scanner/tokeniser.py` is currently an untyped `str`. Typos in tag names (both inside `Mathics3-scanner` and in downstream consumers such as `mathics-core`'s parser) pass `mypy` silently and only fail at runtime.

An enum built dynamically from `operators.json` at import time is invisible to `mypy` and static analysis tools. To gain static type checking while remaining 100% backward-compatible with existing `str` comparisons, the `TokenTag` definition must exist as static Python source code.

---

## 2. Decision

1. **Generated, committed Python module (`StrEnum`):**
   - `mathics_scanner/generate/operators.py` (alongside `operators.json` generation) generates a committed Python module `mathics_scanner/token_tags.py` defining `class TokenTag(StrEnum): ...`.
   - Because `TokenTag` subclasses `enum.StrEnum`, `Token.tag` remains a `str` at runtime (`Token.tag == "Symbol"` continues to pass everywhere) while `mypy` and IDEs validate `TokenTag` members statically.
2. **Complete tag coverage:** The generator emits members for all tags that `Tokeniser` can produce:
   - **Structural & lexical leaf tags:** `END`, `NUMBER`, `SYMBOL`, `STRING`, `FILENAME`, `NAME_PATTERN`, `PATTERN`, `OUT`, `SLOT`, `SLOT_SEQUENCE`, `QUESTION_QUESTION`, `DEFINITION`, `RAW_BACKSLASH`, `LINEAR_SYNTAX_STAR`, `RAW_COLON`, `RAW_COMMA`, `OPEN_CURLY`, `CLOSE_CURLY`, `OPEN_PAREN`, `CLOSE_PAREN`, `OPEN_SQUARE`, `CLOSE_SQUARE`, etc.
   - **Operator tags** from `operators.json` (`operator-to-string` and `operator-precedences`).
   - **Box operator tags** from `operators.json["box-operators"]` (`LeftRowBox`, `RightRowBox`, `FractionBox`, `SqrtBox`, `RadicalBox`, `SubscriptBox`, `SuperscriptBox`, `OverscriptBox`, `UnderscriptBox`, `OtherscriptBox`, `InterpretedBox`, `FormBox`).
   - **No-meaning operator tags** from `operators.json` (`no-meaning-infix-operators`, `no-meaning-prefix-operators`, `no-meaning-postfix-operators`).
   - **Error / sentinel tag:** `INVALID = "??invalid"`, matching the unrecognized-token sentinel initialized in `Tokeniser.next()` (`tokeniser.py:778`).

---

## 3. Consequences

### Positive
- Static type checkers (`mypy`) verify `TokenTag` usage across `Mathics3-scanner` and `mathics-core` without runtime overhead or breaking existing string comparisons.
- Regenerating tables via `mathics_scanner/generate/operators.py` keeps `operators.json` and `token_tags.py` in lockstep.

### Trade-offs / Care Required
- Modifying `operators.yml` requires re-running the table generator and committing the updated `token_tags.py` (enforced by a freshness test in `test/`).

---

## 4. Verification

Automated tests in `test/` enforce:
1. **Freshness / completeness:** Every tag in `TOKENS`, `FILENAME_TOKENS`, `NAME_PATTERN_TOKENS`, `box-operators`, `no-meaning-*-operators`, `"END"`, and `"??invalid"` has a matching member in `TokenTag`.
2. **`StrEnum` compatibility & `mypy`:** `isinstance(TokenTag.SYMBOL, str)` holds, `TokenTag.SYMBOL == "Symbol"`, and `mypy` passes cleanly.

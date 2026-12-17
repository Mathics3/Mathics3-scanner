# Generated Static `TokenTag(StrEnum)`

- **Address:** `scanner/tokens/static-token-tag-enum`
- **Status:** Proposed (Step 1 of [`Mathics3/mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152))
- **Date:** 2026-12-10
- **Related:** [`Mathics3-scanner#186`](https://github.com/Mathics3/Mathics3-scanner/pull/186), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152)

---

## 1. Boundaries

### Why
`Token.tag` in `mathics_scanner/tokeniser.py` is currently an untyped `str`. Typos in tag names—both inside `Mathics3-scanner` and in downstream consumers such as `mathics-core`'s parser—pass `mypy` silently and only fail at runtime.

### When
Applies to all token tag definitions emitted by `Tokeniser` and consumed by `Mathics3-scanner` tests or downstream parsers (`mathics-core`). Currently Python `>=3.12`, so `enum.StrEnum` is available across all supported versions in `pyproject.toml`.

### Where
- Include: `mathics_scanner/token_tags.py` (generated, committed), `mathics_scanner/generate/operators.py`, `mathics_scanner/tokeniser.py`
- Exclude: runtime string comparisons in downstream parsers (kept compatible via `StrEnum`)

---

## 2. Decision

### What
1. **Generated, committed Python module (`StrEnum`):** `mathics_scanner/generate/operators.py` generates a committed module `mathics_scanner/token_tags.py` defining `class TokenTag(StrEnum): ...` alongside `operators.json`.
2. **Complete tag coverage:** The generated enum includes every tag `Tokeniser` can emit:
   - Structural and lexical leaf tags (`END`, `NUMBER`, `SYMBOL`, `STRING`, `FILENAME`, `NAME_PATTERN`, `PATTERN`, `OUT`, `SLOT`, `SLOT_SEQUENCE`, `QUESTION_QUESTION`, `DEFINITION`, `RAW_BACKSLASH`, `LINEAR_SYNTAX_STAR`, `RAW_COLON`, `RAW_COMMA`, `OPEN_CURLY`, `CLOSE_CURLY`, `OPEN_PAREN`, `CLOSE_PAREN`, `OPEN_SQUARE`, `CLOSE_SQUARE`, etc.).
   - Operator tags from `operators.json` (`operator-to-string` and `operator-precedences`).
   - Box operator tags from `operators.json["box-operators"]` (`LeftRowBox`, `RightRowBox`, `FractionBox`, `SqrtBox`, `RadicalBox`, `SubscriptBox`, `SuperscriptBox`, `OverscriptBox`, `UnderscriptBox`, `OtherscriptBox`, `InterpretedBox`, `FormBox`).
   - No-meaning operator tags from `operators.json` (`no-meaning-infix-operators`, `no-meaning-prefix-operators`, `no-meaning-postfix-operators`).
   - The unrecognized-token sentinel `INVALID = "??invalid"` (`tokeniser.py:778`).

### Trade-off
Any edit to `operators.yml` that adds or renames an operator requires re-running `mathics_scanner/generate/operators.py` and committing the updated `mathics_scanner/token_tags.py`.

---

## 3. Alternatives

- **`runtime-dynamic-str-enum`:** Construct `StrEnum("TokenTag", ...)` dynamically at import time from `operators.json`.
  - *Rejected because:* Dynamic enum construction is opaque to `mypy` and IDE type analysis, defeating static typo checking.
- **`hand-maintained-enum`:** Maintain `TokenTag` manually in `tokeniser.py` separately from `operators.yml`.
  - *Rejected because:* Hand-maintained lists drift from `operators.yml` whenever operators are added or renamed.

---

## 4. Invariants

- **`scanner.tokens.static-mypy-visibility`** *(enforcement: mypy, test)*: `TokenTag` is defined statically in committed source (`mathics_scanner/token_tags.py`) so `mypy` checks every member reference at static-analysis time.
- **`scanner.tokens.str-backward-compatibility`** *(enforcement: test)*: `TokenTag` inherits from `enum.StrEnum`, so `isinstance(tag, str)` and `Token.tag == "Symbol"` remain true everywhere without breaking existing callers or `getattr(self, "p_" + token.tag)` dispatch.
- **`scanner.tokens.complete-tag-freshness`** *(enforcement: test)*: Every tag in `TOKENS`, `FILENAME_TOKENS`, `NAME_PATTERN_TOKENS`, `box-operators`, `no-meaning-*-operators`, `"END"`, and `"??invalid"` has a matching member in `TokenTag` and stays in lockstep with `operators.yml`.

---

## 5. Verification

Automated checks in `test/` and CI:
1. **Freshness / completeness test:** Assert every tag produced across `TOKENS`, `FILENAME_TOKENS`, `NAME_PATTERN_TOKENS`, `box-operators`, `no-meaning-*-operators`, `"END"`, and `"??invalid"` exists on `TokenTag` and matches regenerated output.
2. **`StrEnum` compatibility & `mypy`:** Assert `isinstance(TokenTag.SYMBOL, str)`, `TokenTag.SYMBOL == "Symbol"`, and clean `mypy` runs.

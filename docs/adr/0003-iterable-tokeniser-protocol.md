# ADR-0003: Standard Python Iterator Protocol on `Tokeniser`

- **Status:** Proposed (Step 1 of [`Mathics3/mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152))
- **Date:** 2026-12-10
- **Related Issues / PRs:** [`Mathics3-scanner#186`](https://github.com/Mathics3/Mathics3-scanner/pull/186), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152)

---

## 1. Context

`Tokeniser` currently exposes `.next() -> Token`, returning `Token("END", "", len(source_text))` at end-of-input, with a long-standing `# TODO` at `mathics_scanner/tokeniser.py:765` noting that implementing `__next__` would make `Tokeniser` iterable.

Downstream callers that only want a token stream (`list(Tokeniser(feeder))`, comprehensions, test helpers) currently have to write manual `while` loops checking `token.tag != "END"`, while parser lookahead in `mathics-core` relies on explicit `.next()` calls.

---

## 2. Decision

1. `Tokeniser` implements `__iter__(self) -> Self` (returning `self`) and `__next__(self) -> Token`.
2. `__next__()` delegates to `.next()` and raises `StopIteration` when `Token.tag == TokenTag.END` (instead of yielding `END` infinitely).
3. `.next()` itself is preserved unchanged—continuing to return `Token(TokenTag.END, ...)` at EOF—so explicit parser lookahead in `mathics-core` remains 100% backward-compatible.
4. Multi-line `get_more_input()` handling works identically through both `.next()` and `__next__()`.

---

## 3. Consequences

- Callers can iterate directly over `Tokeniser` with standard Python idioms (`for tok in tokeniser`, `list(tokeniser)`) without breaking existing `parser` code that calls `.next()`.

---

## 4. Verification

Automated tests in `test/` verify:
1. `list(Tokeniser(feeder))` produces the exact same sequence of `Token` objects as repeated `.next()` calls up to (and excluding) `TokenTag.END`.
2. Calling `next(tokeniser)` again after exhaustion raises `StopIteration`.

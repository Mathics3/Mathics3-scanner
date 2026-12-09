# Standard Python Iterator Protocol on `Tokeniser`

- **Address:** `scanner/tokeniser/iterable-protocol`
- **Status:** Proposed (Step 1 of [`Mathics3/mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152))
- **Date:** 2026-12-10
- **Related:** [`Mathics3-scanner#186`](https://github.com/Mathics3/Mathics3-scanner/pull/186), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152)

---

## 1. Boundaries

### Why
`Tokeniser` currently exposes `.next() -> Token`, returning `Token("END", "", len(source_text))` at end-of-input, with a long-standing `# TODO` at `mathics_scanner/tokeniser.py:765` noting that implementing `__next__` would make `Tokeniser` iterable. Callers that only want a token stream (`list(Tokeniser(feeder))`, comprehensions, test helpers) currently duplicate `while` loops checking `token.tag != "END"`.

### When
Applies to all callers consuming tokens from `Tokeniser`, including multi-line streams using `get_more_input()`. Explicit parser lookahead in `mathics-core` that calls `.next()` directly remains unchanged.

### Where
- Include: `mathics_scanner/tokeniser.py` (`Tokeniser.__iter__`, `Tokeniser.__next__`), `test/test_tokeniser.py`
- Exclude: `Tokeniser.next()` EOF contract (`Token(TokenTag.END, ...)`), `mathics-core` parser lookahead internals

---

## 2. Decision

### What
1. `Tokeniser` implements `__iter__(self) -> Self` (returning `self`) and `__next__(self) -> Token`.
2. `__next__()` delegates to `.next()` and raises `StopIteration` when `Token.tag == TokenTag.END` (instead of yielding `END` infinitely).
3. `.next()` itself is preserved unchanged—continuing to return `Token(TokenTag.END, ...)` at EOF—so explicit parser lookahead in `mathics-core` remains 100% backward-compatible.

### Trade-off
Two EOF conventions exist side by side (`.next()` returns `TokenTag.END`; `next(tokeniser)` / `for tok in tokeniser` raises `StopIteration`), which is explicit, minimal, and non-breaking while downstream parsers still rely on `.next()`.

---

## 3. Alternatives

- **`convert-next-to-stopiteration`:** Change `.next()` itself to raise `StopIteration` at EOF.
  - *Rejected because:* `mathics-core`'s parser and existing tests call `.next()` directly and check `token.tag == "END"`; changing `.next()` would break downstream callers without a coordinated major release.
- **`external-wrapper-function`:** Provide a standalone generator helper `iter_tokens(tokeniser)` without implementing `__iter__` / `__next__` on `Tokeniser`.
  - *Rejected because:* Standard Python iteration (`for tok in tokeniser`, `list(tokeniser)`) directly resolves `tokeniser.py:765` without forcing callers to import an extra wrapper.

---

## 4. Invariants

- **`scanner.tokeniser.iterable-protocol`** *(enforcement: test)*: `Tokeniser` implements `__iter__` returning `self` and `__next__` yielding every token produced by `.next()` up to (and excluding) `TokenTag.END`, raising `StopIteration` at EOF and on any subsequent `next(tokeniser)` calls.
- **`scanner.tokeniser.legacy-next-preserved`** *(enforcement: test)*: Calling `.next()` directly at EOF continues to return `Token(TokenTag.END, "", ...)` across single-line and `get_more_input()` multi-line inputs.

---

## 5. Verification

Automated tests in `test/`:
1. **Stream equivalence:** Assert `list(Tokeniser(feeder))` produces the exact same sequence of `Token` objects as repeated `.next()` calls up to (and excluding) `TokenTag.END`, including multi-line `get_more_input()` inputs.
2. **Exhaustion behavior:** Assert calling `next(tokeniser)` again after exhaustion raises `StopIteration`, while `.next()` still returns `TokenTag.END`.

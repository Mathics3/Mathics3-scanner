# Generated ASCII Operator Dispatch Buckets in `LITERAL_TOKENS`

- **Address:** `scanner/tables/generated-ascii-dispatch-buckets`
- **Status:** Draft (follow-up to [`Mathics3-scanner#191`](https://github.com/Mathics3/Mathics3-scanner/pull/191))
- **Date:** 2026-12-13
- **Related:** [`scanner/tokeniser/lazy-escape-normalization`](../tokeniser/lazy-escape-normalization.md), [`Mathics3-scanner#191`](https://github.com/Mathics3/Mathics3-scanner/pull/191)

---

## 1. Boundaries

### Why
In Step 1 (`#191`), `mathics_scanner/generate/operators.py` began emitting `plain-operator-tokens` and `unicode-operator-buckets` into `operators.json`. `UNICODE_LITERAL_TOKENS` in `mathics_scanner/token_tables.py` already consumes `unicode-operator-buckets` directly, whereas ASCII `LITERAL_TOKENS` in `token_tables.py` is still hand-maintained—mixing generated operator tags (`!=`, `===`, `|->`, `/@`) with non-operator lexical rules (`String`, `Slot`, `Out`, `Number`, `Pattern`, `Get`, `Put`, `QuestionQuestion`).

### When
Applies to ASCII leading-character dispatch in `mathics_scanner/token_tables.py` (`LITERAL_TOKENS` and `init_module()`). Must preserve every non-operator lexical rule and lookahead ordering (`Number` before `Dot`, `Unset` before `Set`, `Pattern` before `Symbol`).

### Where
- Include: `mathics_scanner/token_tables.py`, `mathics_scanner/generate/operators.py`, `mathics_scanner/data/operators.json`
- Exclude: `UNICODE_LITERAL_TOKENS` (already driven by `unicode-operator-buckets`)

---

## 2. Decision

### What
1. **Consume `plain-operator-tokens` for ASCII operator buckets:** Build the operator portion of ASCII `LITERAL_TOKENS` from `operators.json["plain-operator-tokens"]` (already grouped by leading character and pre-sorted longest-spelling-first at JSON generation time).
2. **Keep only non-operator lexical overrides in Python:** Retain a minimal explicit table/order for non-operator lexical rules (`String` `"`, `Slot`/`SlotSequence` `#`, `Out` `%`, `Number` before `Dot` `.`, `Get`/`Put` `<`/`>`, `QuestionQuestion`/`PatternTest` `?`, `Unset` before `Set` `=`, `box-operators`, `Pattern`) and merge them deterministically with `plain-operator-tokens` (either in `generate/operators.py` or `init_module()`).

### Trade-off
Some ASCII leading characters (`.`, `=`, `<`, `>`, `?`, `:`) combine plain operators from `operators.yml` with context-sensitive or lookahead rules (`Number`, `Unset`, `Get`, `Put`, `QuestionQuestion`, `MessageName`), so merging requires explicit precedence rules for those leading characters rather than naive concatenation.

---

## 3. Alternatives

- **`keep-hand-maintained-ascii-buckets`:** Leave `LITERAL_TOKENS` hand-written in `token_tables.py`.
  - *Rejected long-term because:* Adding or changing an ASCII operator spelling in `operators.yml` still requires a matching manual edit in `token_tables.py`.
- **`drop-all-lexical-overrides`:** Treat every ASCII token purely as a flat operator string from `operators.yml`.
  - *Rejected because:* Lexical constructs such as `.5` (`Number` vs. `Dot`), `=.` (`Unset` vs. `Set`), `"..."` (`String`), `#1` (`Slot`), and `%%` (`Out`) are not flat operator spellings in `operators.yml`.

---

## 4. Invariants

- **`scanner.tables.single-source-ascii-operators`** *(enforcement: test)*: Adding an ASCII operator spelling to `operators.yml` and regenerating `operators.json` updates ASCII dispatch without manual edits to `LITERAL_TOKENS` operator entries.
- **`scanner.tables.lexical-priority-preserved`** *(enforcement: test)*: Merged ASCII buckets preserve lookahead and prefix ordering (`Number` `.5` before `Dot`, `Unset` `=.` before `Set`, `PutAppend` `>>>` before `Put` `>>` before `GreaterEqual` `>=` before `Greater` `>`).

---

## 5. Verification

Automated checks in `test/`:
1. **Dispatch parity check:** Assert the generated/merged ASCII dispatch map produces the exact same token streams as the explicit `LITERAL_TOKENS` table across `test/test_tokeniser.py` and `mathics-core/test/core/parser`.
2. **Priority & prefix ordering:** Existing precedence tests in `test/test_tokeniser.py` (`test_LITERAL_TOKENS_dict`, `test_precedence_and_lookahead_ordering`) remain green.

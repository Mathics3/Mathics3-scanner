# Glyph-Based Token Names Aligned with `CodeTokenize`

- **Address:** `scanner/tokens/codetokenize-glyph-names`
- **Status:** Draft (follow-up to [`Mathics3-scanner#191`](https://github.com/Mathics3/Mathics3-scanner/pull/191), [`Mathics3-scanner#190`](https://github.com/Mathics3/Mathics3-scanner/discussions/190), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152))
- **Date:** 2026-12-13
- **Related:** [`scanner/tokens/static-token-tag-enum`](static-token-tag-enum.md), [`scanner/operators/operation-identity-and-labels`](../operators/operation-identity-and-labels.md), [`Mathics3-scanner#191`](https://github.com/Mathics3/Mathics3-scanner/pull/191), [`Mathics3-scanner#190`](https://github.com/Mathics3/Mathics3-scanner/discussions/190)

---

## 1. Boundaries

### Why
`Tokeniser` currently names operator tokens after Wolfram Builtin evaluation functions (`AddTo`, `Set`, `SetDelayed`, `Unequal`, `MapApply`, `RawComma`) rather than their surface glyph appearance (`PlusEqual`, `Equal`, `ColonEqual`, `BangEqual`, `AtAtAt`, `Comma` in Wolfram `CodeParser` / `CodeTokenize`). Because the scanner sits at the surface lexical layer—before parsing or evaluation semantics—coupling token names to Builtin function names requires a manual bridge (`MATHICS3_TAG_TO_CODETOKENIZE` in `mathics_scanner/token_tables.py`) and complicates alignment with `CodeTokenize` and front-end consumers such as `Mathics3-pygments`.

### When
Applies to any future renaming of `TokenTag` members and operator dispatch tags once `mathics-core`'s parser (`p_<Tag>` methods) and downstream consumers can migrate in lockstep. Does **not** break compatibility during Step 1 (`#191`), where `TokenTag` preserves existing string names.

### Where
- Include: `mathics_scanner/token_tags.py`, `mathics_scanner/token_tables.py` (`MATHICS3_TAG_TO_CODETOKENIZE`, `_explicit_expression_tokens()`), `mathics_scanner/generate/operators.py`, `mathics_scanner/data/operators.yml`, and downstream parser dispatch in `mathics-core`
- Exclude: runtime evaluation symbols in `mathics-core` builtins (semantic names like `AddTo` stay in the AST/evaluation layer)

---

## 2. Decision

### What
1. **Migrate token names toward `CodeTokenize` glyph names:** Align `TokenTag` and operator token tags with physical glyph names (for example `PlusEqual` instead of `AddTo`, `Equal` instead of `Set`, `ColonEqual` instead of `SetDelayed`, `BangEqual` instead of `Unequal`) so scanner tokens describe lexical syntax rather than evaluation semantics.
2. **Coordinate across `Mathics3-scanner` and `mathics-core`:** Provide a transitional alias / deprecation window (or synchronized release bump) because `mathics-core`'s parser dispatches via `p_<Tag>` methods and token tag constants.
3. **Retire `MATHICS3_TAG_TO_CODETOKENIZE`:** Once `TokenTag` names match `CodeTokenize` directly, delete `MATHICS3_TAG_TO_CODETOKENIZE` from `mathics_scanner/token_tables.py`.

This retires only the lexical-label serialization bridge. The parser still needs an explicit semantic operation identity (for example, `CodeTokenize: PlusEqual` / surface `+=` → `WolframAST: AddTo`); the proposed separation is described in [`scanner/operators/operation-identity-and-labels`](../operators/operation-identity-and-labels.md).

### Trade-off
Renaming `TokenTag` values is a breaking change for any parser matching raw tag strings (`p_AddTo` vs. `p_PlusEqual`), so it cannot land unilaterally in `Mathics3-scanner` without either transitional aliases or a coordinated `mathics-core` PR.

---

## 3. Alternatives

- **`keep-builtin-names-indefinitely`:** Keep Builtin-derived tag names (`AddTo`, `Set`, `RawComma`) permanently and maintain `MATHICS3_TAG_TO_CODETOKENIZE` as a side table.
  - *Rejected because:* It forces front-ends, syntax highlighters (`Mathics3-pygments`), and `CodeParser`-aligned tooling to translate scanner tags continuously and conflates surface syntax with evaluation heads.
- **`rename-immediately-in-step1`:** Perform the rename inside Step 1 (`#191`).
  - *Rejected because:* Step 1 aims to keep 100% drop-in compatibility with existing `mathics-core` parser handlers; bundling a cross-repo tag rename would stall Step 1.

---

## 4. Invariants

- **`scanner.tokens.glyph-naming-target`** *(enforcement: review, test)*: When migrated, scanner token tags reflect surface glyph/lexical forms (`CodeTokenize` convention) rather than Builtin evaluation heads, eliminating the need for `MATHICS3_TAG_TO_CODETOKENIZE`.
- **`scanner.tokens.coordinated-parser-transition`** *(enforcement: test)*: Any deprecation or rename preserves `mathics-core` parser compatibility during the transition window (via aliases or synchronized release).

---

## 5. Verification

Planned checks when implementing this ADR:
1. **Mapping parity / retirement check:** During transition, assert `MATHICS3_TAG_TO_CODETOKENIZE` covers all divergent tags; after migration, assert `MATHICS3_TAG_TO_CODETOKENIZE` is removed and `TokenTag` members match `CodeTokenize` names.
2. **Cross-repo parser suite:** Run `mathics-core/test/core/parser` against the updated `TokenTag` names to verify all `p_<Tag>` handlers and syntax error messages pass.

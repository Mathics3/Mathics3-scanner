# Architecture Decision Records (ADRs)

This directory records architectural decisions, invariants, and design context for `Mathics3-scanner`.

## Why ADRs?

Key design context—such as how Robert Jacobson's operator tables relate to Wolfram `CodeParser` (`CodeTokenize`), where the boundary between tokenization and parsing lies, and why character normalizations occur at a specific stage—historically lived in PR review threads or `# FIXME` comments inside source files. ADRs capture these invariants in one canonical place and pair them with automated consistency tests in `test/`.

## Naming & Layout (`<domain>/<object>/<decision>`)

ADRs are addressed semantically by **Domain / Object / Decision** instead of sequential numbers (`0001-`, `0002-`):

```text
docs/adr/<domain>/<object>/<decision>.md
```

- **No numbering collisions:** Parallel PRs introducing new ADRs (for example, follow-ups from [Discussion #190](https://github.com/Mathics3/Mathics3-scanner/discussions/190)) never race for the next `000x` number.
- **Cross-repo alignment:** The `<domain>` prefix (such as `scanner/`) aligns across `Mathics3-scanner` and downstream consumers like `mathics-core`.
- **Semantic IDs:** Alternatives and invariants inside each ADR use stable descriptive IDs (e.g., `scanner.tokeniser.lazy-cursor-normalization`) rather than `inv-001` / `alt-001` counters, so items can be added or removed without renumbering.
- **Chronology & replacements:** Creation/edit history comes from `git log`; replacements are linked explicitly via `Supersedes` / `Superseded by` metadata.

## Structure

Each ADR uses a concise five-part Markdown layout:
1. **Boundaries** — *Why* (problem & constraints), *When* (applicability / exemptions), and *Where* (affected files/modules).
2. **Decision** — *What* was decided and the conscious *Trade-off*.
3. **Alternatives** — Rejected options (with semantic IDs) and why each was not chosen.
4. **Invariants** — Concrete checkable rules (with semantic IDs) and how they are enforced (`test`, `mypy`, `review`).
5. **Verification** — Automated tests in `test/` that enforce the invariants.

## Index

| Domain / Object / Decision | Title | Status |
|---|---|---|
| [`scanner/tokeniser/lazy-escape-normalization`](scanner/tokeniser/lazy-escape-normalization.md) | Lazy Cursor-Driven Escape Normalization and Build-Time Operator Dispatch | Proposed (Step 1 of `mathics-core#2152`) |
| [`scanner/tokens/static-token-tag-enum`](scanner/tokens/static-token-tag-enum.md) | Generated Static `TokenTag(StrEnum)` | Proposed (Step 1 of `mathics-core#2152`) |
| [`scanner/tokeniser/iterable-protocol`](scanner/tokeniser/iterable-protocol.md) | Standard Python Iterator Protocol on `Tokeniser` | Proposed (Step 1 of `mathics-core#2152`) |
| [`scanner/tokens/codetokenize-glyph-names`](scanner/tokens/codetokenize-glyph-names.md) | Glyph-Based Token Names Aligned with `CodeTokenize` | Draft (follow-up to `#191`, `#190`) |
| [`scanner/tables/generated-ascii-dispatch-buckets`](scanner/tables/generated-ascii-dispatch-buckets.md) | Generated ASCII Operator Dispatch Buckets in `LITERAL_TOKENS` | Draft (follow-up to `#191`) |
| [`scanner/operators/operation-identity-and-labels`](scanner/operators/operation-identity-and-labels.md) | Surface Operator Composition and Semantic Operation Identity | Draft (clarifies `scanner/tokens/codetokenize-glyph-names`) |

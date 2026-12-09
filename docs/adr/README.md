# Architecture Decision Records (ADRs)

This directory records architectural decisions, invariants, and historical design context for `Mathics3-scanner`.

## Why ADRs?

Key design context—such as how Robert Jacobson's operator tables relate to Wolfram `CodeParser` (`CodeTokenize`), where the boundary between tokenization and parsing lies, and why character normalizations occur at a specific stage—historically lived in PR review threads or `# FIXME` comments inside source files. ADRs capture these invariants in one canonical place and pair them with automated consistency tests in `test/`.

## Format

Each ADR follows a lightweight four-part structure:
1. **Context** — The historical background, problem, and concrete triggering cases.
2. **Decision** — The architectural invariant and structural design chosen.
3. **Consequences** — What becomes simpler, what is removed, and what edge cases remain.
4. **Verification** — Automated tests in `test/` that enforce the invariant.

## Index

| ADR | Title | Status |
|---|---|---|
| [ADR-0001](0001-scanner-multi-form-normalization.md) | Lazy Cursor-Driven Escape Normalization and Unified Dispatch | Proposed (Step 1 of `mathics-core#2152`) |
| [ADR-0002](0002-generated-static-token-tag-enum.md) | Generated Static `TokenTag(StrEnum)` | Proposed (Step 1 of `mathics-core#2152`) |
| [ADR-0003](0003-iterable-tokeniser-protocol.md) | Standard Python Iterator Protocol on `Tokeniser` | Proposed (Step 1 of `mathics-core#2152`) |

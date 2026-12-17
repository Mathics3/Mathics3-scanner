# Surface Operator Composition and Semantic Operation Identity

- **Address:** `scanner/operators/operation-identity-and-labels`
- **Status:** Draft (clarifies [`scanner/tokens/codetokenize-glyph-names`](../tokens/codetokenize-glyph-names.md))
- **Date:** 2026-12-14
- **Related:** [`scanner/tokens/codetokenize-glyph-names`](../tokens/codetokenize-glyph-names.md), [`Mathics3-scanner#191`](https://github.com/Mathics3/Mathics3-scanner/pull/191), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152)

---

## 1. Boundaries

### Why

The proposed `TokenTag` migration separates a token's surface label from a Wolfram Language Builtin name. The parser still needs the semantic operation identity: for `+=`, `CodeTokenize` calls the token `PlusEqual`, while the Wolfram Language AST head is `AddTo`. Removing `MATHICS3_TAG_TO_CODETOKENIZE` must not make these identities indistinguishable or leave the parser to reconstruct the AST head from a display string.

The existing `operators.yml` entry for `AddTo` already records semantic and parse properties such as `FullForm`, arity, affix, precedence, and usage. This is a natural source to investigate for a shared typed descriptor rather than adding another manually maintained string map.

### When

Applies when aligning scanner token labels with `CodeTokenize` and coordinating their use in `mathics-core`'s parser. It does not redefine the runtime implementation of Wolfram Language Builtins.

### Where

- Include: shared operator metadata and token generation in `Mathics3-scanner`; semantic operation resolution and AST construction in `mathics-core`.
- Exclude: Builtin evaluation implementation and a new runtime `Operation` AST node.

---

## 2. Decision

### What

1. Keep three concepts distinct:
   - **Surface form:** an ordered structural composition of operator atoms; for example, `+=` is `PlusSign ∘ EqualsSign`.
   - **Token label:** the lexical name emitted by the scanner; the proposed `CodeTokenize`-aligned label is `PlusEqual`.
   - **Operation identity:** the semantic parser/AST operation; for this example, `AddTo`.
2. Keep semantic ownership in `mathics-core`: it resolves a surface token, using parser context where needed, to a typed `OperationId` and builds the AST from that identity. For `+=`, the identity/AST head is `AddTo`, not `PlusEqual`. A shared typed descriptor may connect the operation identity, its surface forms, namespace-qualified labels, and parse properties (arity, affix, precedence); it must not make the scanner's `TokenTag` string the semantic API.
3. Prefer extending or generating from the existing operator metadata pipeline over adding a parallel hand-maintained translation table. The precise serialized fields and generation location remain open for the coordinated implementation design.
4. Do not assume a one-to-one mapping between token labels and operations. A surface token may require parser context (for example, fixity) to select an operation; an operation may also have multiple surface forms.
5. Retiring `MATHICS3_TAG_TO_CODETOKENIZE` removes the presentation/serialization bridge only. The semantic relationship from a surface form and parse context to an operation identity remains explicit in typed operator metadata.

### Trade-off

This adds an explicit layer between lexical recognition and AST construction. It avoids making token-label spelling an implicit semantic API, at the cost of coordinating the descriptor across the scanner metadata and core parser.

---

## 3. Alternatives

- **`use-token-label-as-operation-id`:** Make `PlusEqual` the parser's operation key and AST head.
  - *Rejected because:* `PlusEqual` is a lexical label; the Wolfram Language AST head for this example is `AddTo`.
- **`add-reverse-string-map-in-core`:** Replace `MATHICS3_TAG_TO_CODETOKENIZE` with an untyped `TokenTag -> str` map in `mathics-core`.
  - *Rejected as the final model because:* It relocates the translation without expressing the distinction or ensuring one source of truth. A short-lived compatibility adapter remains possible during migration.
- **`infer-operation-from-composed-signs`:** Treat `PlusSign ∘ EqualsSign` as sufficient to determine `AddTo`.
  - *Rejected because:* Composition describes surface syntax, not its semantic meaning; the relation to `AddTo` must be declared.

---

## 4. Invariants

- **`scanner.operators.surface-is-not-semantics`** *(enforcement: review, test)*: A composed surface form and its token label do not replace the semantic operation identity.
- **`scanner.operators.operation-labels-namespaced`** *(enforcement: test)*: Labels such as `WolframAST: AddTo` and `CodeTokenize: PlusEqual` are distinguishable; neither is inferred from the other's string value.
- **`scanner.operators.contextual-resolution`** *(enforcement: test)*: Parser context is retained where one lexical form can participate in more than one operation/fixity.
- **`scanner.operators.single-metadata-source`** *(enforcement: test)*: Generated token labels and parser-facing operation metadata stay consistent without a second hand-maintained string-translation table.

---

## 5. Verification

Planned checks for implementation:

1. **`+=` round trip:** The scanner recognizes the composed surface form as one token; its label is `PlusEqual`; the parser resolves the operation identity `AddTo` and produces the existing `AddTo[...]` AST.
2. **Context-sensitive operators:** Verify that labels used in multiple parse positions (for example, prefix/postfix `!`) resolve according to parser context rather than a global one-to-one tag map.
3. **Metadata parity:** Verify that generated labels and parser operation identities agree with the source operator metadata, with no duplicate hand-maintained bridge.

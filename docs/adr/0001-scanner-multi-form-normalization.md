# ADR-0001: Lazy Cursor-Driven Escape Normalization and Unified Dispatch

- **Status:** Proposed (Step 1 of [`Mathics3/mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152))
- **Date:** 2026-12-10
- **Related Issues / PRs:** [`Mathics3-scanner#184`](https://github.com/Mathics3/Mathics3-scanner/pull/184), [`Mathics3-scanner#185`](https://github.com/Mathics3/Mathics3-scanner/issues/185), [`Mathics3-scanner#186`](https://github.com/Mathics3/Mathics3-scanner/pull/186), [`mathics-core#2150`](https://github.com/Mathics3/mathics-core/pull/2150), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152)

---

## 1. Context

### 1.1 Historical Evolution of `Mathics3-scanner`
`mathics_scanner/tokeniser.py` was originally written before the YAML/JSON operator and named-character tables (`mathics_scanner/data/operators.yml`, `named-characters.yml`) existed. Those tables were later introduced based on Robert Jacobson's research on Wolfram Language operator precedence and lexical structure, before `CodeParser` (`CodeTokenize`) was widely used to inspect WMA's exact token-level behavior.

As a result, two historical artifacts remained inside `tokeniser.py`:
1. **Fluidity between tokenization and parsing in table metadata:** Some constructs (such as precision/accuracy backquotes ``100`6``, ``100``6``, or context-qualified symbols ``a`b``) are single leaf tokens (`Number` or `Symbol`) in WMA's `CodeTokenize`, even though `RawBackquote` had previously been listed as a binary operator entry in `operators.yml` (corrected in `#184`).
2. **Partial migration from hardcoded tables to JSON tables:** `LITERAL_TOKENS` and `TOKENS` in `tokeniser.py` remained partially hand-maintained alongside `operators.json`, accumulating commented `# Redundant?` entries from `#184` and a `# FIXME` about sorting operator spellings longest-first (`tokeniser.py:542`).

### 1.2 The Dual-Path Bug (`next()` vs. `t_RawBackslash`)
In Wolfram Language, a single lexical character or operator can be written in multiple surface forms:
- ASCII (`!=`, `->`, `` ` ``),
- Escaped named characters (`\[NotEqual]`, `\[Element]`, `\[RawBackquote]`, `\[Alpha]`),
- Hex/octal character escapes (`\:xxxx`, `\.xx`, `\ooo`),
- Direct Unicode (`≠`, `∈`, `→`, `α`).

In `Tokeniser`:
- Direct ASCII and Unicode input flowed through `next()` and `LITERAL_TOKENS` / `TOKENS`.
- Any input starting with `\` branched into the ~115-line method `t_RawBackslash` (`tokeniser.py:951`), which decoded the named character and then attempted to **re-implement token dispatch** (`# FIXME: DRY with code in next()` at `tokeniser.py:1018`).

This dual-path architecture caused recurring bugs:
- Fixing `1 \[Element] Integers` in `t_RawBackslash` did not automatically unify with `1 ∈ Integers` in `next()`, and token start positions (`self.pos`) drifted between the two paths (`#184`).
- Escaped characters embedded inside composite tokens—such as `100\[RawBackquote]6`, ``100`\[RawBackquote]6``, or `a12\[RawBackquote]b` (`#185`)—failed with `SyntaxError` because `t_Number` and `t_Symbol` only saw the raw `\[RawBackquote]` substring instead of `` ` ``.

---

## 2. Decision

### Invariant 1: Lazy Cursor-Driven Character Escape Normalization with Incremental Offset Mapping
1. **Lazy cursor normalization (no separate full-text pass):** Escape normalization (`\[Name]`, `\:xxxx`, `\.xx`, `\ooo`) runs **on demand at the scanner cursor** rather than in an upfront whole-input pass. Because `Tokeniser` pulls additional lines incrementally via `get_more_input()`, lazy cursor normalization naturally handles escapes split across `get_more_input()` / line-continuation (`\\\n`) boundaries and grows the `norm_index -> source_index` offset map incrementally line by line.
2. **WMA `CodeTokenize` carve-out for `"` and `(*` openers:** Escaped characters normalize for symbols, numbers, and operators (for example, `\[RawEqual]\[RawEqual]` → `EqualEqual`, `\.2d>` → `Rule`, `100\[RawBackquote]6` → `Number`, `a12\[RawBackquote]b` → `Symbol`), **except that escaped characters never open string literals (`"`) or block comments (`(*`)**:
   - `\[RawDoubleQuote]abc\[RawDoubleQuote]` and `\.22abc\.22` do not enter `t_String`; they produce `UnhandledCharacter` / syntax errors.
   - `\.28* c *)` does not open a comment; it tokenizes as `OpenParen`, `Star`, ...
   - Inside `"..."` and `Filename` tokens, escapes remain governed by string-literal rules (`t_String`).
3. **Removing duplicate dispatch from `t_RawBackslash`:** The ~115-line duplicate token-dispatch logic inside `t_RawBackslash` is **removed**. The only remaining role for raw `\` handling during token dispatch is:
   - Linear syntax / box operators that genuinely begin with `\` (`\(`, `\)`, `\_`, `\^`, `\%`, etc.),
   - Line continuations (`\\\n`), and
   - Raising `NamedCharacterSyntaxError` (`sntufn`) or escape `SyntaxError` (`sntoct1`, `snthex`) at the exact original `source_text` offset when an escape sequence is malformed or unknown.
4. **`RawBackquote` parity:** `RawBackquote` is treated strictly as another surface spelling of `` ` `` inside `Number` and `Symbol` scanning, so ``100`6`` and `100\[RawBackquote]6`, as well as ``a12`b`` and `a12\[RawBackquote]b` (`#185`), flow through the exact same recognizer.

### Invariant 2: Table-Driven Longest-Spelling-First Operator Dispatch Alongside Explicit Lexical Rules
`LITERAL_TOKENS` maps leading characters to **token tag names** that index into compiled regex patterns in `TOKENS`. It contains both plain operator spellings from `operators.json` and non-operator/lookahead rules (`String`, `Slot`, `SlotSequence`, `Out`, `Get`, `Put`, `Pattern`, `Symbol`, `Number`, `QuestionQuestion`, `box-operators`, `no-meaning-*` operators).

Accordingly:
1. Plain fixed-string operator spellings from `operators.json` (`operator-to-string`) are auto-populated and sorted **longest-spelling-first** per leading character (`key=len, reverse=True`), eliminating the manual `# FIXME` at `tokeniser.py:542` and the commented `# Redundant?` operator entries from `#184`.
2. Context-sensitive and regex-based lexical rules (`Number` before `Dot` for `.5`, `Unset` lookahead before `Set`, `Pattern` before `Symbol`, `String`, `Slot`/`SlotSequence`, `Out`, `Get`/`Put`, `QuestionQuestion`, `box-operators`) remain explicitly ordered ahead of or around the generated fixed-string operator entries, rather than pretending every bucket entry is ordered by raw pattern string length.

---

## 3. Consequences

### Positive
- **Eliminates `t_RawBackslash` duplication:** One token recognizer (`next()`) handles ASCII, Unicode, and `\[NamedCharacter]` spellings identically.
- **Compatible with `get_more_input()`:** Lazy cursor normalization requires no upfront re-buffering of multi-line REPL or file streams.
- **Resolves `#184` and `#185` uniformly with WMA parity:** `1 \[Element] Integers` and `1 ∈ Integers` produce identical operator tokens with exact source offsets, `100\[RawBackquote]6` and `a12\[RawBackquote]b` scan as `Number` and `Symbol`, and `\[RawDoubleQuote]` / `\.28*` obey WMA's opener carve-out.

### Trade-offs / Care Required
- **Original source offsets (`Token.pos`) and error reporting:** Because `\[Element]` (10 chars in `source_text`) normalizes to `∈` (1 char), `Token.pos` and `feeder.message()` must always map cursor positions back through the incremental offset table so carets and positions match the caller's original input.

---

## 4. Verification

Automated tests in `test/` enforce this ADR:
1. **Multi-form equivalence test:** For operator entries in `operators.json`, `\[RawEqual]\[RawEqual]` (`EqualEqual`), `\.2d>` (`Rule`), and composite `Number` / `Symbol` inputs (`100\[RawBackquote]6`, `a12\[RawBackquote]b`), verify identical `Token.tag` and exact original `Token.pos`.
2. **Opener carve-out test:** Verify `\[RawDoubleQuote]abc\[RawDoubleQuote]` and `\.22abc\.22` raise `UnhandledCharacter` / syntax error (never `String`), and `\.28* c *)` tokenizes as `OpenParen`, `Star`, ... (never a comment).
3. **Multi-line / `get_more_input()` test:** Verify escapes split or arriving across `get_more_input()` boundaries report exact offsets in the combined source stream.
4. **Precedence ordering test:** Verify concrete prefix/lookahead invariants (`Number` `.5` before `Dot`, `Unset` `=.` before `Set`, `!!` before `!`, `|->` before `|`, `===` before `==` before `=`) without relying on undefined string-length comparisons over regex tag names.

# Lazy Cursor-Driven Escape Normalization and Build-Time Operator Dispatch

- **Address:** `scanner/tokeniser/lazy-escape-normalization`
- **Status:** Proposed (Step 1 of [`Mathics3/mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152))
- **Date:** 2026-12-10
- **Related:** [`Mathics3-scanner#184`](https://github.com/Mathics3/Mathics3-scanner/pull/184), [`Mathics3-scanner#185`](https://github.com/Mathics3/Mathics3-scanner/issues/185), [`Mathics3-scanner#186`](https://github.com/Mathics3/Mathics3-scanner/pull/186), [`Mathics3-scanner#187`](https://github.com/Mathics3/Mathics3-scanner/pull/187), [`mathics-core#2150`](https://github.com/Mathics3/mathics-core/pull/2150), [`mathics-core#2152`](https://github.com/Mathics3/mathics-core/issues/2152)

---

## 1. Boundaries

### Why
`mathics_scanner/tokeniser.py` predates the YAML/JSON operator and named-character tables (`operators.yml`, `named-characters.yml`) and Wolfram `CodeParser` (`CodeTokenize`) inspection. Two structural artifacts accumulated as a result:

1. **Dual-path tokenization (`next()` vs. `t_RawBackslash`):** Direct ASCII and Unicode input (`!=`, `∈`) ran through `next()` and `LITERAL_TOKENS` / `TOKENS`, while any input starting with `\` branched into the ~115-line `t_RawBackslash` method (`tokeniser.py:951`) that decoded the escape and re-implemented token dispatch (`# FIXME: DRY with code in next()` at `tokeniser.py:1018`). Fixing operator handling in one path drifted from the other (`#184`), token `pos` offsets diverged, and composite tokens containing escapes such as ``100\[RawBackquote]6`` or ``a12\[RawBackquote]b`` (`#185`) failed with `SyntaxError` because `t_Number` / `t_Symbol` saw raw `\[RawBackquote]` instead of `` ` ``.
2. **Partially hand-maintained dispatch tables:** `LITERAL_TOKENS` and `TOKENS` in `tokeniser.py` accumulated `# Redundant?` operator entries from `#184` and an unresolved `# FIXME` (`tokeniser.py:542`) about ordering operator spellings longest-first.

### When
Applies to all expression tokenization in `Tokeniser` (`expr`, `filename`, and `name-pattern` modes), including multi-line streams fed incrementally via `get_more_input()` and line continuations (`\\\n`). Inside `"..."` strings (`t_String`) and `Filename` tokens, escapes remain governed by string/filename rules; escaped characters never open string literals (`"`) or block comments (`(*`).

### Where
- Include: `mathics_scanner/tokeniser.py`, `mathics_scanner/escape_sequences.py`, `mathics_scanner/generate/operators.py`, `mathics_scanner/data/operators.json`
- Exclude: `mathics_scanner/tokeniser.py` (`t_String` internal string-escape handling)

---

## 2. Decision

### What
1. **Lazy cursor-driven escape normalization with incremental offset mapping:** Normalize character escapes (`\[Name]`, `\:xxxx`, `\.xx`, `\ooo`) **on demand at the scanner cursor** inside `Tokeniser` rather than in an upfront whole-input pass. Because `get_more_input()` appends lines lazily, cursor-driven normalization naturally handles escapes arriving across line boundaries and grows a `norm_index -> source_index` offset map line by line.
2. **WMA `CodeTokenize` opener carve-out:** Normalized escapes participate in symbols, numbers, and operators (`\[RawEqual]\[RawEqual]` → `EqualEqual`, `\.2d>` → `Rule`, ``100\[RawBackquote]6`` → `Number`, ``a12\[RawBackquote]b`` → `Symbol`), **except** escaped characters never open `"..."` strings or `(* ... *)` comments:
   - `\[RawDoubleQuote]abc\[RawDoubleQuote]` and `\.22abc\.22` raise `UnhandledCharacter` / syntax errors rather than entering `t_String`.
   - `\.28* c *)` tokenizes as `OpenParen`, `Star`, ... rather than opening a comment.
3. **Remove duplicate dispatch in `t_RawBackslash`:** Delete the ~115-line duplicate token-dispatch branch in `t_RawBackslash`. Raw `\` handling during dispatch is reduced to linear syntax / box operators (`\(`, `\)`, `\_`, `\^`, `\%`, etc.), line continuations (`\\\n`), and raising `NamedCharacterSyntaxError` (`sntufn`) / escape `SyntaxError` (`sntoct1`, `snthex`) at the exact original `source_text` offset when an escape is malformed or unknown.
4. **`RawBackquote` parity:** Treat `RawBackquote` strictly as another surface spelling of `` ` `` inside `Number` and `Symbol` scanning (`100\[RawBackquote]6`, `a12\[RawBackquote]b`, `#185`).
5. **Build-time pre-sorted operator dispatch:** Group plain fixed-string operator spellings (`operator-to-string`) by leading character and sort them **longest-spelling-first at JSON table generation time** in `mathics_scanner/generate/operators.py` (`operators.json`), eliminating the `# FIXME` at `tokeniser.py:542` and the commented `# Redundant?` entries without running any sorting loop in `init_module()`. Context-sensitive and regex/lookahead rules (`Number` before `Dot` for `.5`, `Unset` before `Set`, `Pattern` before `Symbol`, `String`, `Slot`/`SlotSequence`, `Out`, `Get`/`Put`, `QuestionQuestion`, `box-operators`) remain explicitly ordered alongside the pre-sorted operator buckets.

### Trade-off
Because `\[Element]` (10 source characters) normalizes to `∈` (1 character), every `Token.pos` and `feeder.message()` diagnostic must map cursor positions back through the incremental offset table so reported offsets and carets match the caller's original input.

---

## 3. Alternatives

- **`upfront-full-pass-normalization`:** Normalize the entire input string in a separate pre-pass before creating `Tokeniser`.
  - *Rejected because:* `Tokeniser` pulls additional lines incrementally via `get_more_input()`, and escapes or string/comment contexts can span line boundaries; an upfront pass either breaks streaming or forces whole-file buffering and still requires knowing string/comment openers.
- **`runtime-sort-in-init-module`:** Populate and sort operator spellings in a `for` loop inside `init_module()` at module import time (`tokeniser.py:542-546`).
  - *Rejected because:* Moving grouping and longest-first sorting into `mathics_scanner/generate/operators.py` keeps runtime startup zero-loop and moves all static table preparation into build-time JSON generation.
- **`bucket-length-sort-all-tokens`:** Sort every `LITERAL_TOKENS` bucket by `len(pattern)` in `test_LITERAL_TOKENS_dict`.
  - *Rejected because:* `LITERAL_TOKENS` holds tag names pointing to regexes (including lookahead and composite rules like `Number`, `Unset`, `String`, `Slot`, `Pattern`), not literal strings; ordering must be verified on concrete prefix/lookahead pairs rather than string length.

---

## 4. Invariants

- **`scanner.tokeniser.lazy-cursor-normalization`** *(enforcement: test)*: Escape sequences (`\[Name]`, `\:xxxx`, `\.xx`, `\ooo`) normalize lazily at the cursor across `get_more_input()` boundaries, keeping a single token recognizer (`next()`) for ASCII, Unicode, and escaped forms with exact original `Token.pos` via the incremental offset map.
- **`scanner.tokeniser.opener-carve-out`** *(enforcement: test)*: Escaped characters normalize for symbols, numbers (`RawBackquote` included), and operators, but never open `"` string literals or `(*` block comments.
- **`scanner.tokeniser.no-duplicate-backslash-dispatch`** *(enforcement: review, test)*: `t_RawBackslash` contains no secondary copy of `LITERAL_TOKENS` / `TOKENS` dispatch; malformed/unknown escapes report original `source_text` positions.
- **`scanner.tables.pre-sorted-at-build`** *(enforcement: test)*: Plain operator spellings from `operators.json` are pre-grouped and pre-sorted longest-spelling-first during JSON generation (`generate/operators.py`), with regex/lookahead rules (`Number`/`Dot`, `Unset`/`Set`, `Pattern`/`Symbol`, `String`, `Slot`, `Out`, `Get`/`Put`, `QuestionQuestion`, `box-operators`) explicitly ordered around them.

---

## 5. Verification

Automated tests in `test/`:
1. **Multi-form equivalence:** For operator entries in `operators.json`, `\[RawEqual]\[RawEqual]` (`EqualEqual`), `\.2d>` (`Rule`), and composite `Number` / `Symbol` inputs (`100\[RawBackquote]6`, `a12\[RawBackquote]b`), assert identical `Token.tag` and exact original `Token.pos`.
2. **Opener carve-out:** Assert `\[RawDoubleQuote]abc\[RawDoubleQuote]` and `\.22abc\.22` raise `UnhandledCharacter` / syntax error (never `String`), and `\.28* c *)` tokenizes as `OpenParen`, `Star`, ... (never a comment).
3. **Multi-line / `get_more_input()`:** Assert escapes split or arriving across `get_more_input()` boundaries report exact offsets in the combined source stream.
4. **Precedence ordering:** Assert concrete prefix/lookahead invariants (`Number` `.5` before `Dot`, `Unset` `=.` before `Set`, `!!` before `!`, `|->` before `|`, `===` before `==` before `=`).

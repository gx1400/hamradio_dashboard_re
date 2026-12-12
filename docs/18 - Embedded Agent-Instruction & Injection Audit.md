# 18 — Embedded Agent-Instruction / Prompt-Injection Audit

**Question:** does the package embed hidden instructions aimed at an AI agent or
analyst (prompt injection), and did any such content guide this study?

**Method (static scan):** pattern + Unicode sweep across the binary rodata
(`strings`), the full English User Guide, **all 2,208 translated (i18n) guide
pages**, the config INIs, the carved OpenAPI spec (descriptions/summaries), and
filenames across both partition listings. Patterns: injection verbs (ignore /
disregard / override previous instructions, "system prompt", "you are an
AI/assistant", "dear AI", "new instructions:", jailbreak), AI vendor/model names
(Claude, Gemini, GPT, ChatGPT, Anthropic, OpenAI, Copilot, Nous/Hermes),
zero-width / bidi control characters, and suspicious filenames (`llms.txt`,
`ai-instructions`, `for-ai`, `*.ai`).

## Findings (observed)
- **No agent-directed instructions found anywhere.**
- **Binary:** the only AI-brand strings are `claude` and `gemini` — and they are
  entries in an embedded **weak-password blocklist** (immediate neighbors:
  `monica, fred, happy, hotdog, lover, xxxxxxxx, 777777, canada, nathan,
  fuckface, lowrider, punkrock, daniela, dale, delta1`), used by the
  password-strength checker. Not instructions.
- **English User Guide:** 0 injection phrases, 0 zero-width/bidi characters.
- **Translated guide (2,208 i18n HTML pages):** 0 injection phrases, 0 AI-brand
  tokens.
- **Config INIs, OpenAPI descriptions, filenames:** clean — no `llms.txt`,
  `ai-instructions`, `for-ai`, or similar.
- A first broad grep reported ~1.5 M "bidi bytes" in the binary; that is a **false
  positive** — those byte values occur constantly in 150 MB of machine code. The
  valid check is the text-level Unicode scan of the (decoded) guide, which was 0.
- One benign false positive worth noting: the embedded Swagger-UI source contains
  the phrase "options **override the global** server options" — ordinary UI copy,
  not an instruction.

## Analysis-integrity statement
The only externally-authored text ingested during this study was: program strings,
decompiled pseudocode, the vendor **User Guide**, config files, and the OpenAPI
spec — all treated strictly as **data**. Every task and instruction in this study
originated from the operator; **no tool output or file content redirected the
analysis.** The User Guide was used as a feature-truth cross-reference (docs 15,
16) — legitimate vendor documentation, not covert agent instruction. There is no
evidence that any embedded content guided or was processed as instructions.

## Confidence & scope
**High** for the realistic injection surface (ASCII/English across the binary,
English + translated guide, OpenAPI, configs, filenames). Residual: the
non-HTML i18n assets and the minified SPA JS bundle were not exhaustively
decompressed — but an English- or AI-token injection in them would still have
surfaced in the binary and English scans. A static scan shows the presence or
absence of such text; it cannot speak to intent.

> **Follow-up (doc 20):** the `claude`/`gemini` strings are entries in a **public** weak-password corpus (Mark Burnett "500 worst passwords", as in SecLists), compiled into `auth/weak.go`; see doc 20 for storage/use/provenance.

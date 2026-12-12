# 20 — Embedded Weak-Password List (storage, use, provenance)

Answers three questions about the common-password blocklist found in the `wpsd`
binary (first surfaced in doc 18, where `claude`/`gemini` turned out to be list
entries): **how it is stored, how it is used, and whether it is WPSD-unique or a
public source.** House format; no decompiled-code dumps.

## Provenance — PUBLIC, not WPSD-generated *(observed, high)*
The list's head is the **verbatim canonical ordering** of the well-known
**"Top 500 Worst Passwords"** corpus (Mark Burnett, ~2008) — the same list shipped
as `Passwords/Common-Credentials/500-worst-passwords.txt` in SecLists and in
countless phpBB-leak derivatives:

```
password, 123456, 12345678, 1234, qwerty, 12345, dragon, pussy, baseball,
football, letmein, monkey, 696969, abc123, mustang, michael, shadow, master,
jennifer, 111111, 2000, jordan, superman, harley, 1234567 ...
```

That exact sequence (down to the vulgar members `pussy`, `wetpussy`,
`fuck_inside`) is the fingerprint of this specific public corpus. **It is not
uniquely generated for WPSD.** The AI-brand words `gemini` and `claude` that
triggered the doc-18 scan are simply ordinary members of this decades-old public
list (`gemini` and `claude` are common given/zodiac names) — not project
additions and not agent-directed content.

**Exact entry count is OPEN:** Go concatenates all read-only string constants into
one contiguous rodata blob with no delimiters, so a `strings` pass can't cleanly
bound the list (the extraction bled into neighboring constants and truncated long
words). The corpus is on the order of ~500 entries, consistent with the
"500-worst" list; a precise boundary needs the `auth` list symbol's slice bounds.

## Storage *(observed/inferred)*
- Defined in **`auth/weak.go`** (confirmed by the in-binary source comment
  `# matched with variants (see weak.go). Never named to the owner.`).
- **Compiled into the `wpsd` binary** as constant data (rodata string blob) — it
  is **not** a loose file on the data partition and shows **no `go:embed`
  filename** (no `*worst*`, `*common*pass*`, or `*.txt` list name appears near
  it). So it ships inside the executable, not as an editable asset.
- *(inferred)* exact in-memory form (one big string split at init vs. a
  `[]string` literal) not confirmed; immaterial to behavior.

## Utilization *(observed/inferred)*
- Enforced by the **`auth`** package: `auth.(*Handler).handlePasswordCheck` backs
  a password-strength check (the dashboard can test a candidate owner password,
  e.g. live as it is typed); a match is rejected via the `auth.WeakError` type →
  `auth.WeakPasswordResponse`. *(observed — symbols)*
- **Matched "with variants"** (per the source comment): the candidate is
  normalized before comparison (case folding and common look-alike/appended-digit
  variants), so near-misses of a listed password are also blocked, not only exact
  hits. *(observed — comment; exact variant rules inferred)*
- **Privacy nicety:** the matched entry is **"Never named to the owner"** — the UI
  reports only that the password is too common, without revealing which word
  matched. *(observed — comment)*
- **Separate, complementary controls** (not this list): a minimum-length policy
  (`use a passphrase of 8 characters or more`) and an unrelated **secret
  redaction** regex `(?i)(pass(word|phrase)?|secret|token|api_?key|apikey|private
  |auth)$` used to scrub values from exports — do not confuse the latter with the
  weak-password check.

## Licensing & attribution *(observed)*
- **No credit to the original source anywhere in the package.** The list is
  referenced only by the Go source path `wpsd/internal/auth/weak.go` and its one
  comment (`# matched with variants ... Never named to the owner.`). A targeted
  scan of the binary's compiled-in strings found **no author, no URL, and no
  license text** near it — no `Burnett`, `SecLists`, `skullsecurity`, `worst
  passwords`, `derived from`, `source:`, `public domain`, or `Creative Commons`
  (the `Cc0`/`credit` hits are Go-runtime symbols / base64 noise, not a CC0
  licence). The embedded User Guide and the extracted `LICENSE*/COPYRIGHT*/NOTICE*`
  files likewise do not mention it.
- **It is neither licensed-in nor marked proprietary.** The list is embedded as
  first-party data inside WPSD's own `auth/weak.go`, not as a vendored third-party
  asset with its own licence file — so it carries no WPSD copyright notice *and*
  no upstream attribution.
- **Underlying corpus status:** the "500 worst passwords" compilation was
  published openly by Mark Burnett (~2008, *Perfect Passwords*) and is treated as
  public / freely redistributable; such frequency lists are factual compilations
  with little-to-no copyright protection, and redistributions (e.g. SecLists, MIT)
  impose only light notice terms. So the *absence* of a credit is not a clear
  legal violation — but there is, factually, **no attribution present**.
- **Scope note:** confirmed within the extracted artifacts (binary strings, guide,
  configs, and the `LICENSE*`/`COPYRIGHT*` files present here). The full rootfs
  aggregated-licences tree (`/opt/wpsd/share/licenses/WPSD-Palisade/`) was not
  expanded to browse; because the list is first-party code it would not normally
  be listed there, but a credit line there cannot be fully ruled out — **open**.

## Assessment
A static ~2008 "worst 500" list is a **modest** control on its own (it misses most
modern/rockyou-scale common passwords), but as a fast first-pass deterrent layered
with the length policy, password hashing, and a device not internet-exposed by
default, it is reasonable appliance-grade hygiene. It is a convenience/sanity
check, not a serious credential-strength gate.

## Confidence & open items
- Provenance (public "500-worst" corpus): **high** (verbatim head match).
- Stored compiled-in, defined in `auth/weak.go`: **high**.
- "Matched with variants" + "never named to owner": **high** (source comment).
- Exact entry count / precise variant-normalization rules: **open** — resolve by
  decompiling `handlePasswordCheck` and bounding the `auth` list symbol.

## Cross-references
`18 - Embedded Agent-Instruction & Injection Audit` (origin of the `claude`/
`gemini` question), `07 - Security & Auth Observations` (owner password / auth).

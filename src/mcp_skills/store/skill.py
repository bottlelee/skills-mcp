"""Frontmatter parsing, canonicalisation, validation and secret scanning.

The canonical form (docs/design.md §3.9 / §7) is the single source of truth for
hashing and diffing. The agent owns ``name`` / ``description`` / ``tags`` and the
body; the server owns ``scope`` / ``version`` / ``created`` / ``updated`` and
overwrites them on every write so the canonical bytes are fully deterministic.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

import yaml

# slug: ^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$
SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")

# body size gates (bytes). Defaults only — the service overrides them from
# config (``MCP_SKILLS_BODY_WARN_BYTES`` / ``MCP_SKILLS_BODY_REJECT_BYTES``);
# the names stay importable for tests and as the documented defaults
# (design §3.11 item 3).
BODY_WARN_BYTES = 32 * 1024
BODY_REJECT_BYTES = 50 * 1024

# required section headers (design §3.2 / §7)
REQUIRED_SECTIONS = ("適用場景", "步驟")

# secret heuristics (design §7). Warning only; user confirms before apply.
# Patterns widened by boxer #4 to cover the common cloud/SSO token formats that
# the original set (OpenAI / AWS id / api_key / password / PEM) missed.
# FR-016 adds three behaviour-defined families ON TOP of the shipped ones
# (additive, not replacing — plan D-11 "patterns additive in SECRET_RE region";
# family definitions per contracts/dependency-validation.md §8 first bullet,
# where the regex text below is implement discretion within those definitions;
# warning semantics unchanged: non-blocking, user confirms at apply):
#   A: JWT-shaped strings (`eyJ…` two-segment form)
#   B: AWS secret access keys via credential-context pairing with the 40-char value shape
#   C: generic token/secret/credential assignments of sufficient length
SECRET_RE = re.compile(
    r"""
    (?:
      sk_live_[A-Za-z0-9]{24,}                 # Stripe live secret key
    | sk-[A-Za-z0-9]{16,}                       # OpenAI-style key
    | gh[pousr]_[A-Za-z0-9]{36,}                # GitHub token
    | glpat-[A-Za-z0-9\-_]{20,}                 # GitLab token
    | xox[baprs]-[A-Za-z0-9-]{10,}              # Slack token
    | AIza[0-9A-Za-z\-_]{35}                    # Google API key
    | AKIA[0-9A-Z]{16}                          # AWS access key id
    | bearer\s+[A-Za-z0-9._\-]{20,}=*           # Bearer auth token
    | api[_-]?key\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{12,}
    | password\s*[=:]\s*['\"]?\S{6,}
    | -----BEGIN\s+(?:RSA|EC|OPENSSH|DSA|PGP)?\s+PRIVATE\s+KEY-----
    # FR-016 A — `eyJ…` two-segment form: base64url header run + dot + payload
    # run. Segment floors are threshold discretion; keyword-only prose and short
    # fragments stay invisible (T046 corpus controls).
    | eyJ[A-Za-z0-9_\-]{12,}\.[A-Za-z0-9_\-]{8,}
    # FR-016 B — credential-context PAIRING with the 40-char value shape: BOTH
    # sides required (context term alone or bare value alone stay silent). The
    # context term is the secret-access-key vocabulary with optional aws prefix
    # and _/-/space separators; assignment operator optional (direct adjacency
    # in prose pairs too), separator window ≤3 chars of whitespace/operators.
    | (?:aws)?[_ \-]*secret[_ \-]*(?:[_ \-]*access)?[_ \-]*key[\s=:]{0,3}['\"]?[A-Za-z0-9/+=]{40}
    # FR-016 C — generic token/secret/credential assignments of sufficient
    # length: optional qualified prefix (api_token / auth-secret style), [=:]
    # operator required (assignment family — bare vocabulary stays silent),
    # value ≥16 alnum/_/- chars ("sufficient length" discretion; near-miss
    # values an order of magnitude below stay invisible per T046 corpus).
    | (?:[A-Za-z0-9]+[_\-])?(?:token|secret|credentials?)\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{16,}
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)

# frontmatter key order for canonical serialisation (server-owned keys first,
# then agent-owned keys, then body).
FM_ORDER = ["scope", "version", "created", "updated", "name", "description", "tags"]


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class ParsedSkill:
    """Result of parsing a raw skill.md.

    ``raw_block`` carries the RAW frontmatter block text when YAML parsing
    fails (FR-018 / contracts/dependency-validation.md §8 Raw-frontmatter
    bullet): it never repopulates ``frontmatter``, and ONLY the secret-scan
    surface reads it — required-frontmatter validation behavior is unchanged
    (Edge L155: "scanning neither weakens nor replaces" it). It stays ``None``
    for every other document shape, keeping the non-degraded scan surface
    byte-identical.
    """
    frontmatter: dict
    body: str
    raw_block: str | None = None


def compute_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_slug(slug: str) -> bool:
    return bool(slug) and bool(SLUG_RE.match(slug))


def split_markdown(text: str) -> ParsedSkill:
    """Split a skill.md into (frontmatter dict, body).

    Tolerates an optional leading ``---`` fence. Returns empty frontmatter when
    no YAML block is present.
    """
    s = text
    if s.startswith("\ufeff"):
        s = s[1:]
    if s.startswith("---"):
        # strip leading fence line
        raw_block: str | None = None
        nl = s.find("\n")
        if nl != -1:
            rest = s[nl + 1:]
            end = rest.find("\n---")
            if end != -1:
                fm_text = rest[:end]
                body = rest[end + 4:]
                if body.startswith("\n"):
                    body = body[1:]
                try:
                    fm = yaml.safe_load(fm_text) or {}
                except yaml.YAMLError:
                    # FR-018 / §8 Raw-frontmatter bullet: a block that fails YAML
                    # parsing MUST still be fed to secret scanning as raw text —
                    # carry the block bytes on ParsedSkill.raw_block (scan surface
                    # only; ``fm`` degrades to {} exactly as before, so required-
                    # frontmatter validation is untouched). Non-mapping degradation
                    # below is NOT a parse failure and stays out of FR-018 scope.
                    fm = {}
                    raw_block = fm_text
                if not isinstance(fm, dict):
                    # A non-mapping frontmatter (e.g. a YAML list) is
                    # corrupt; degrade to "no frontmatter" instead of
                    # crashing every consumer with AttributeError.
                    fm = {}
                return ParsedSkill(frontmatter=fm, body=body, raw_block=raw_block)
    # no frontmatter
    return ParsedSkill(frontmatter={}, body=s.strip())


def build_canonical(
    *,
    scope: str,
    version: int,
    created: str,
    updated: str,
    name: str,
    description: str,
    tags: list[str],
    body: str,
    depends_on: list[str] | None = None,
) -> str:
    """Assemble the canonical skill.md bytes (design §3.9).

    ``depends_on`` is the optional agent-owned dependency list (skill ids the
    skill requires). It is preserved only when not ``None``: a skill with no
    dependencies has no ``depends_on`` key.
    """
    fm = {
        "scope": scope,
        "version": version,
        "created": created,
        "updated": updated,
        "name": name,
        "description": description,
        "tags": list(tags),
    }
    if depends_on is not None:
        fm["depends_on"] = list(depends_on)
    fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True,
                             default_flow_style=False, width=4096)
    body_text = body if body.endswith("\n") else body + "\n"
    return "---\n" + fm_text + "---\n\n" + body_text


def parse_depends_on_value(value: object) -> list[str]:
    """Parse and validate a ``depends_on`` frontmatter value.

    Accepts a list of skill-id strings. Raises ``ValueError`` with a
    human-readable message when the value is not a list or an entry is not
    a valid slug.
    """
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(
            "frontmatter 'depends_on' must be a list of skill ids")
    items = list(value)
    out: list[str] = []
    for item in items:
        if not isinstance(item, str):
            raise ValueError(
                "frontmatter 'depends_on' entries must be strings")
        if not validate_slug(item):
            raise ValueError(
                f"frontmatter 'depends_on' entry {item!r} is not a valid skill id")
        if item not in out:
            out.append(item)
    return out


def extract_depends_on(parsed: ParsedSkill) -> list[str]:
    """Extract the declared dependency ids from a parsed skill.

    Returns ``[]`` when the skill has no ``depends_on`` frontmatter key.
    Raises ``ValueError`` when the value is present but invalid.
    """
    if "depends_on" not in parsed.frontmatter:
        return []
    return parse_depends_on_value(parsed.frontmatter["depends_on"])


def canonical_sha256(canonical: str) -> str:
    return compute_sha256(canonical)


def scan_secrets(text: str) -> list[str]:
    hits = []
    for m in SECRET_RE.finditer(text):
        hits.append(m.group(0)[:24] + "…")
    # de-dupe while preserving order
    seen: set[str] = set()
    uniq: list[str] = []
    for h in hits:
        if h not in seen:
            seen.add(h)
            uniq.append(h)
    return uniq


def _scan_text(parsed: ParsedSkill) -> str:
    """Full text the secret scan should cover: frontmatter + body (T-5).

    Scanning only ``parsed.body`` let a secret in ``description``/``tags``/
    ``name`` (frontmatter) bypass the warning gate, so reconstruct the
    frontmatter and scan it together with the body.

    FR-018 / T049: when YAML parsing FAILS, ``split_markdown`` carries the raw
    block bytes on ``parsed.raw_block`` — a failed block cannot be reconstructed
    (the frontmatter degrades to ``{}``), so its RAW text is included here as
    well; the scan surface must not silently lose it. Scan-only evidence:
    required-frontmatter validation never reads this field, and refusal codes
    are untouched (Edge L155 — scanning neither weakens nor replaces). With
    ``raw_block`` None (every non-degraded document) the join below reproduces
    the prior expression byte-for-byte.
    """
    fm_lines = []
    for k, v in parsed.frontmatter.items():
        if isinstance(v, (list, tuple)):
            fm_lines.append(f"{k}: [{', '.join(str(x) for x in v)}]")
        else:
            fm_lines.append(f"{k}: {v}")
    parts = ["\n".join(fm_lines)]
    if parsed.raw_block is not None:
        parts.append(parsed.raw_block)
    parts.append(parsed.body)
    return "\n\n".join(parts)


def _validate_depends_on(res: ValidationResult, slug: str, fm: dict) -> None:
    """FR-002: `depends_on`, when present, must be a list of valid skill ids
    and must not contain the skill's own id."""
    if "depends_on" not in fm:
        return
    try:
        deps = parse_depends_on_value(fm["depends_on"])
    except ValueError as exc:
        res.errors.append(str(exc))
        return
    if slug in deps:
        res.errors.append(
            f"frontmatter 'depends_on' must not contain the skill's own id ({slug!r})")


def validate_create(
    *,
    slug: str,
    scope: str,
    parsed: ParsedSkill,
    merge_warnings: list[str] | None = None,
    body_warn_bytes: int | None = None,
    body_reject_bytes: int | None = None,
) -> ValidationResult:
    """Validate a *create* proposal's raw content (design §7).

    ``body_warn_bytes`` / ``body_reject_bytes`` override the module defaults
    (design §3.11 item 3); ``None`` ⇒ use ``BODY_WARN_BYTES`` /
    ``BODY_REJECT_BYTES``.
    """
    res = ValidationResult(ok=True)
    fm = parsed.frontmatter

    if not validate_slug(slug):
        res.errors.append(
            f"INVALID_SLUG: {slug!r} must match {SLUG_RE.pattern}")

    name = fm.get("name")
    if not name:
        res.errors.append("frontmatter field 'name' is required")
    elif str(name) != slug:
        res.errors.append(f"frontmatter 'name' ({name!r}) must equal slug ({slug!r})")

    if not fm.get("description"):
        res.errors.append("frontmatter field 'description' is required")

    tags = fm.get("tags")
    if tags is None:
        res.errors.append("frontmatter field 'tags' is required")
    elif not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        res.errors.append("frontmatter 'tags' must be a list of strings")

    if fm.get("scope") and str(fm.get("scope")) != scope:
        res.errors.append(
            f"frontmatter 'scope' ({fm.get('scope')!r}) must equal target scope ({scope!r})")

    _validate_depends_on(res, slug, fm)

    warn = BODY_WARN_BYTES if body_warn_bytes is None else body_warn_bytes
    reject = BODY_REJECT_BYTES if body_reject_bytes is None else body_reject_bytes

    body = parsed.body
    body_len = len(body.encode("utf-8"))
    if body_len > reject:
        res.errors.append(
            f"body too large: {body_len} bytes > {reject} "
            f"(consider moving to an independent asset, design §3.11)")
    elif body_len > warn:
        res.warnings.append(
            f"body large: {body_len} bytes > {warn}; "
            "consider splitting (design §3.11)")

    body_lower = body.lower()
    missing = [s for s in REQUIRED_SECTIONS if s.lower() not in body_lower]
    for s in missing:
        res.warnings.append(f"body missing section: ## {s}")

    secrets = scan_secrets(_scan_text(parsed))
    for s in secrets:
        res.warnings.append(f"potential secret detected: {s}")

    if merge_warnings:
        res.warnings.extend(merge_warnings)

    res.ok = not res.errors
    return res


def validate_update(
    *,
    slug: str,
    parsed: ParsedSkill,
    body_warn_bytes: int | None = None,
    body_reject_bytes: int | None = None,
) -> ValidationResult:
    """Validate an *update* proposal's raw content.

    ``name`` must still equal slug (design review D8); description required.
    ``body_warn_bytes`` / ``body_reject_bytes`` override the module defaults
    (design §3.11 item 3); ``None`` ⇒ use ``BODY_WARN_BYTES`` /
    ``BODY_REJECT_BYTES``.
    """
    res = ValidationResult(ok=True)
    fm = parsed.frontmatter

    if not validate_slug(slug):
        res.errors.append(f"INVALID_SLUG: {slug!r} must match {SLUG_RE.pattern}")

    name = fm.get("name")
    if not name:
        res.errors.append("frontmatter field 'name' is required")
    elif str(name) != slug:
        res.errors.append(f"frontmatter 'name' ({name!r}) must equal slug ({slug!r})")

    if not fm.get("description"):
        res.errors.append("frontmatter field 'description' is required")

    _validate_depends_on(res, slug, fm)

    warn = BODY_WARN_BYTES if body_warn_bytes is None else body_warn_bytes
    reject = BODY_REJECT_BYTES if body_reject_bytes is None else body_reject_bytes

    body = parsed.body
    body_len = len(body.encode("utf-8"))
    if body_len > reject:
        res.errors.append(
            f"body too large: {body_len} bytes > {reject}")
    elif body_len > warn:
        res.warnings.append(
            f"body large: {body_len} bytes > {warn}; "
            "consider splitting (design §3.11)")

    secrets = scan_secrets(_scan_text(parsed))
    for s in secrets:
        res.warnings.append(f"potential secret detected: {s}")

    res.ok = not res.errors
    return res

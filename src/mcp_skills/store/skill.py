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

# body size gates (bytes). Fixed constants, no config (design §3.11 item 3).
BODY_WARN_BYTES = 20 * 1024
BODY_REJECT_BYTES = 50 * 1024

# required section headers (design §3.2 / §7)
REQUIRED_SECTIONS = ("適用場景", "步驟")

# secret heuristics (design §7). Warning only; user confirms before apply.
SECRET_RE = re.compile(
    r"""
    (?:
      sk-[A-Za-z0-9]{16,}                       # OpenAI-style key
    | AKIA[0-9A-Z]{16}                          # AWS access key id
    | api[_-]?key\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{12,}
    | password\s*[=:]\s*['\"]?\S{6,}
    | -----BEGIN\s+(?:RSA|EC|OPENSSH|DSA|PGP)?\s+PRIVATE\s+KEY-----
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
    """Result of parsing a raw skill.md."""
    frontmatter: dict
    body: str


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
                    fm = {}
                return ParsedSkill(frontmatter=fm, body=body)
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
) -> str:
    """Assemble the canonical skill.md bytes (design §3.9)."""
    fm = {
        "scope": scope,
        "version": version,
        "created": created,
        "updated": updated,
        "name": name,
        "description": description,
        "tags": list(tags),
    }
    fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True,
                             default_flow_style=False, width=4096)
    body_text = body if body.endswith("\n") else body + "\n"
    return "---\n" + fm_text + "---\n\n" + body_text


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


def validate_create(
    *,
    slug: str,
    scope: str,
    parsed: ParsedSkill,
    merge_warnings: list[str] | None = None,
) -> ValidationResult:
    """Validate a *create* proposal's raw content (design §7)."""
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

    body = parsed.body
    body_len = len(body.encode("utf-8"))
    if body_len > BODY_REJECT_BYTES:
        res.errors.append(
            f"body too large: {body_len} bytes > {BODY_REJECT_BYTES} "
            f"(consider moving to an independent asset, design §3.11)")
    elif body_len > BODY_WARN_BYTES:
        res.warnings.append(
            f"body large: {body_len} bytes > {BODY_WARN_BYTES}; "
            "consider splitting (design §3.11)")

    body_lower = body.lower()
    missing = [s for s in REQUIRED_SECTIONS if s.lower() not in body_lower]
    for s in missing:
        res.warnings.append(f"body missing section: ## {s}")

    secrets = scan_secrets(body)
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
) -> ValidationResult:
    """Validate an *update* proposal's raw content.

    ``name`` must still equal slug (design review D8); description required.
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

    body = parsed.body
    body_len = len(body.encode("utf-8"))
    if body_len > BODY_REJECT_BYTES:
        res.errors.append(
            f"body too large: {body_len} bytes > {BODY_REJECT_BYTES}")
    elif body_len > BODY_WARN_BYTES:
        res.warnings.append(
            f"body large: {body_len} bytes > {BODY_WARN_BYTES}; "
            "consider splitting (design §3.11)")

    secrets = scan_secrets(body)
    for s in secrets:
        res.warnings.append(f"potential secret detected: {s}")

    res.ok = not res.errors
    return res

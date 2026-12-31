"""Service layer: backend-agnostic orchestration of propose/apply/read.

This module holds all business logic (validation, canonicalisation, hashing,
diffing, merge evidence, capacity gates, expiry). It talks to a
:class:`~mcp_skills.store.base.StoreBackend` only through its primitive
interface, so it works unchanged against LocalFS or SQLite.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from .config import Config
from .store import StoreBackend
from .store import index as index_mod
from .store.diff import unified_diff
from .store.merge import compute_merge_candidates
from .store.skill import (
    ParsedSkill, split_markdown, build_canonical, compute_sha256,
    validate_slug, validate_create, validate_update, extract_depends_on,
)

# A9 binding name — contracts/dependency-validation.md §6 (frozen #4/#13):
# the named machine-readable repair surface on ``search_skills`` records.
UNRESOLVED_LEGACY_FIELD = "unresolved_legacy_dependencies"

ACTION_CREATE = "create"
ACTION_UPDATE = "update"
ACTION_ROLLBACK = "rollback"
ACTION_DELETE = "delete"
ACTION_MOVE = "move"
ACTION_RESTORE = "restore"

# FR-010 pending-cap counting class (data-model.md §4 / lifecycle §3): a stored
# proposal counts toward MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE iff its
# recorded status is live-pending ("pending") or expired-marked-but-not-yet-
# pruned ("expired" — deliberate: it keeps consuming quota until pruned or
# discarded, Edge "Cap accounting"); applied/discarded/invalidated are resolved
# and never count. Vocabulary per lifecycle §1: these five strings are the whole
# recorded-status universe; no sixth status string exists (or may be introduced).
UNRESOLVED_PROPOSAL_STATUSES = frozenset({"pending", "expired"})


# Metadata size gate (boxer #2/#3): reason / notes / session are caller-controlled
# and, unlike the skill body (capped at 50 KB in store/skill.py), were unbounded.
# Audit records accumulate without bound by default — retention is knob-controlled
# (`MCP_SKILLS_AUDIT_KEEP_DAYS` defaults to unlimited; a positive value is an
# explicit operator decision) — so an uncapped field is a disk-exhaustion DoS.
META_MAX_BYTES = 2 * 1024


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def new_proposal_id(now: datetime) -> str:
    """Process-unique proposal id (review T-4).

    A ``uuid4`` suffix is appended to the timestamp so two processes/containers
    creating a proposal within the same second still get distinct ids (the old
    module-global ``itertools.count`` collided across processes in center mode).
    """
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"prop-{stamp}-{uuid.uuid4().hex[:12]}"


def validation_assessment(warnings: list[str]) -> dict:
    """Pre-apply validation-gate assessment for a create/update proposal (FR-007 / FR-016).

    ``validated`` is False whenever there are outstanding warnings (e.g. secrets),
    surfacing the proposal as *unvalidated* for the user before they consent — the
    gate never applies a flagged proposal silently. Returned by ``propose`` for
    both create and update (boxer #4: it was previously computed only for update
    and, worse, never included in the propose result at all).
    """
    return {
        "validated": not warnings,
        "has_secrets": any("secret" in w.lower() for w in warnings),
        "warnings": list(warnings),
    }


class ServiceError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class SkillsService:
    def __init__(self, config: Config, backend: StoreBackend):
        self.config = config
        self.backend = backend

    # --- scope helpers --------------------------------------------------
    def _require_scope(self, scope: str) -> None:
        if scope not in ("global", "project"):
            raise ServiceError("INVALID_SCOPE", f"unknown scope {scope!r}")
        if scope == "project" and not self.config.project_enabled:
            raise ServiceError("SCOPE_DISABLED",
                               "project scope disabled (set MCP_SKILLS_PROJECT)")

    def _enforce_meta(self, **fields: str | None) -> None:
        """Boxer #2/#3: bound caller-controlled metadata (reason/notes/session).

        The skill *body* is size-gated in ``store/skill.py``; the audit/runs
        metadata was not. Audit records are retained per retention knobs that
        default to unlimited (``MCP_SKILLS_AUDIT_KEEP_DAYS`` /
        ``MCP_SKILLS_PROPOSAL_KEEP_DAYS``; positive values are an explicit
        operator decision), so without this bound an oversized field is a
        disk-exhaustion DoS. Reject oversized values up front.
        """
        for name, value in fields.items():
            if not value:
                continue
            if not isinstance(value, str):
                raise ServiceError("VALIDATION_ERROR", f"{name} must be a string")
            n = len(value.encode("utf-8"))
            if n > META_MAX_BYTES:
                raise ServiceError(
                    "VALIDATION_ERROR",
                    f"{name} too large: {n} bytes > {META_MAX_BYTES}")

    def _active_count(self, scope: str) -> int:
        return self.backend.count_active(scope)

    def _cap_reached(self, scope: str) -> bool:
        cap = self.config.max_skills_per_scope
        if cap <= 0:
            return False
        try:
            count = self._active_count(scope)
        except KeyError:
            # A disabled scope cannot hold skills, so it can never be full.
            # Let the action-specific validation raise the proper
            # SCOPE_DISABLED (e.g. moving into a disabled project scope).
            return False
        return count >= cap

    def _eviction_candidates(self, scope: str) -> list[dict]:
        skills = self._summaries_for(scope)
        now = utcnow()
        cands = index_mod.eviction_candidates(
            scope, skills, self.config.stale_days, now)
        out = []
        for c in cands:
            out.append({
                "name": c.name, "uri": c.uri, "signal": c.signal,
                "runs": c.runs, "last_run": c.last_run,
                "created": c.created, "updated": c.updated,
            })
        return out

    # --- summaries ------------------------------------------------------
    def _summary(self, scope: str, skill_id: str) -> dict:
        row = self.backend.get_skill(scope, skill_id)
        if row is None:
            return None
        fm = split_markdown(row.content).frontmatter
        stats = self.backend.get_run_stats(scope, skill_id)
        return {
            "name": fm.get("name", skill_id),
            "description": fm.get("description", ""),
            "version": row.version,
            "tags": fm.get("tags", []),
            "created": row.created,
            "updated": row.updated,
            "stats": stats,
        }

    def _summaries_for(self, scope: str) -> list[dict]:
        out = []
        for sid in self.backend.list_skill_ids(scope):
            s = self._summary(scope, sid)
            if s:
                out.append(s)
        return out

    def all_summaries(self) -> dict[str, list[dict]]:
        out = {}
        for scope in ("global", "project"):
            if scope == "project" and not self.config.project_enabled:
                continue
            out[scope] = self._summaries_for(scope)
        return out

    # --- single-skill reads --------------------------------------------
    def _read_skill(self, scope: str, name: str) -> str | None:
        self._require_scope(scope)
        row = self.backend.get_skill(scope, name)
        return row.content if row else None

    def _history(self, scope: str, name: str) -> list[dict] | None:
        self._require_scope(scope)
        if self.backend.get_skill(scope, name) is None:
            return None
        return self.backend.get_history(scope, name)

    def _version(self, scope: str, name: str, version: int) -> str | None:
        self._require_scope(scope)
        if self.backend.get_skill(scope, name) is None:
            return None
        return self.backend.get_version(scope, name, version)

    def get_proposal(self, proposal_id: str) -> dict | None:
        return self.backend.get_proposal(proposal_id)

    # --- read side ------------------------------------------------------
    def index_markdown(self) -> str:
        now = utcnow()
        scopes = self.all_summaries()
        pending = [self._pending_view(p, now)
                   for p in self.backend.list_proposals()
                   if self._is_pending(p, now)]
        return index_mod.generate_index(
            config=self.config, scopes=scopes,
            pending_proposals=pending, now_iso=iso(now))

    def _unresolved_legacy_dependencies(self, scope: str) -> dict[str, list[str]]:
        """FR-023 surface computation (contracts/dependency-validation.md §6).

        Derived-on-read from parsed stored content — no new persisted state
        (Constitution III safe; identical on both backends by construction per
        NFR-004). Boundary pin (§6): extractable declared ids ONLY — a stored
        skill failing the strict parse probe contributes NOTHING here (it is
        named by delete-side fail-closed refusals, never surfaced as an edge).

        Returns ``{skill_id: [unresolvable declared ids]}`` for skills whose
        list is non-empty (the caller applies the conditional-presence rule)."""
        out: dict[str, list[str]] = {}
        for sid in self.backend.list_skill_ids(scope):
            row = self.backend.get_skill(scope, sid)
            if row is None:
                continue
            try:
                deps = self._strict_deps(row.content)
            except ValueError:
                continue   # parse-failed ⇒ invisible to this surface (§6 pin)
            unresolved = [d for d in deps
                          if self.backend.get_skill(scope, d) is None]
            if unresolved:
                out[sid] = unresolved
        return out

    def search_skills(self, query: str | None = None,
                      scope: str | None = None,
                      tags: list[str] | None = None) -> list[dict]:
        if scope is not None:
            self._require_scope(scope)
            scopes = [scope]
        else:
            scopes = ["global"] + (["project"] if self.config.project_enabled else [])
        q = (query or "").lower()
        tagset = set(tags or [])
        legacy_map = {sc: self._unresolved_legacy_dependencies(sc) for sc in scopes}
        results = []
        for sc in scopes:
            for s in self._summaries_for(sc):
                if tagset and not tagset.issubset(set(s.get("tags", []))):
                    continue
                if q:
                    hay = " ".join([s["name"], s["description"],
                                    " ".join(s.get("tags", []))]).lower()
                    if q not in hay:
                        continue
                rec = {
                    "scope": sc, "name": s["name"],
                    "description": s["description"],
                    "version": s["version"],
                    "tags": s.get("tags", []),
                    "runs": s["stats"],
                    "updated": s["updated"],
                    "uri": f"skills://skill/{sc}/{s['name']}",
                }
                # FR-023 named surface: key present IFF non-empty (§6 presence
                # rule — conditional keeps clean records lean).
                unresolved = legacy_map[sc].get(s["name"])
                if unresolved:
                    rec[UNRESOLVED_LEGACY_FIELD] = unresolved
                results.append(rec)
        return results

    # --- dependency validation machinery (003 FR-001..FR-004/FR-023) -----
    # Sole canonical口径 for exemption decisions: contracts/
    # dependency-validation.md §2 — entry-level byte identity. NOT the
    # comparison: whole-document bytes, serialized-list equality, or any
    # fuzzy/case/whitespace normalization beyond YAML parse itself.

    @staticmethod
    def _strict_deps(content: str) -> list[str]:
        """Strict ``depends_on`` extraction of one stored/proposed content blob.

        Raises ``ValueError`` when the frontmatter block fails strict parsing or
        the ``depends_on`` VALUE is structurally broken (the D-14 fail-closed
        probe; note ``split_markdown`` degrades corrupt YAML / non-mapping fm to
        ``{}`` SILENTLY — skill.py L96–103 — so a re-parse alone cannot be the
        detection: an empty parse of content that visibly declares deps is a
        failure too). Returns the parsed, deduped entry list (``[]`` when no
        dependencies are declared by well-formed frontmatter).
        """
        text = content.lstrip("\ufeff") if isinstance(content, str) else ""
        if not text.startswith("---"):
            # No frontmatter block at all ⇒ nothing declared (well-formed
            # absence): ``split_markdown`` returns fm={} for this shape too.
            return []
        nl = text.find("\n")
        rest = text[nl + 1:] if nl != -1 else ""
        end = rest.find("\n---")
        if end == -1:
            raise ValueError("frontmatter block is not closed (missing '---')")
        fm_text = rest[:end]
        try:
            import yaml as _yaml
            raw_fm = _yaml.safe_load(fm_text)
        except Exception as e:  # noqa: BLE001 — any parse failure is corrupt
            raise ValueError(f"frontmatter fails strict YAML parsing ({e})") \
                from e
        if not isinstance(raw_fm, dict):
            raise ValueError(
                "frontmatter is not a mapping (degrades to {} silently)")
        parsed = split_markdown(content)   # same tolerant parse for the value
        try:
            deps = extract_depends_on(parsed)
        except ValueError:
            raise
        if not deps and isinstance(raw_fm.get("depends_on"), str):
            # The block-terminator search found a LATER '---' (e.g. an inline
            # ``depends_on: ---`` line) so the tolerant parse saw truncated fm
            # while the strict view shows a non-list declaration ⇒ structural.
            raise ValueError(
                "frontmatter 'depends_on' must be a list of skill ids")
        return deps

    def _parsed_base_deps(self, scope: str, skill_id: str):
        """(deps_list | None) for the CURRENT stored base; ``None`` = strict
        parse failed ⇒ exemption set empty (§2 fail-closed edge)."""
        row = self.backend.get_skill(scope, skill_id)
        if row is None:
            return []
        try:
            deps = self._strict_deps(row.content)
        except ValueError:
            return None
        text = row.content.lstrip("\ufeff")
        if not text.startswith("---"):
            return deps
        nl = text.find("\n")
        rest = text[nl + 1:] if nl != -1 else ""
        end = rest.find("\n---")
        raw_block = rest[:end] if end != -1 else ""
        if not deps and "depends_on" in raw_block:
            return None   # degraded parse of a declaring block ⇒ unparseable
        return deps

    def _unresolved_ids(self, scope: str, declared) -> list[str]:
        """Declared ids that resolve to no existing active skill IN SCOPE."""
        out = []
        for dep in declared or []:
            if self.backend.get_skill(scope, dep) is None and dep not in out:
                out.append(dep)
        return out

    def _check_declared_deps(self, *, action: str, scope: str, skill_id: str,
                             content: str) -> list[str]:
        """C1/C2 existence rule (contracts/dependency-validation.md §1).

        Every declared ``depends_on`` id must name an existing active skill in
        the SAME scope, except entries exempt under §2 (exact-string presence
        in the parsed stored base — legacy survivors may legitimately stay
        unresolvable, FR-023). Returns the ids that are neither exempt NOR
        resolvable. A fail-closed-unparseable base yields an empty exemption
        set (§2 final sentence); an unparseable PROPOSAL raises ``ValueError``
        so callers map it to their phase's pinned code family (propose ⇒
        VALIDATION_ERROR / apply ⇒ DEPENDENCY_UNRESOLVED; rollback propose is
        structural-only)."""
        try:
            declared = self._strict_deps(content)
        except ValueError as e:
            raise ValueError(
                f"frontmatter 'depends_on' of proposed content for "
                f"{action} {skill_id!r}: {e}") from e
        base = self._parsed_base_deps(scope, skill_id) \
            if action != ACTION_CREATE else []
        exempt = set(base) if base is not None else set()
        out = []
        for d in declared:
            if d in exempt:
                continue
            if self.backend.get_skill(scope, d) is None and d not in out:
                out.append(d)
        return out

    def _apply_dep_revalidation(self, *, action: str, scope: str,
                                skill_id: str, content: str) -> None:
        """C2 apply-time revalidation inside the serialization boundary.

        Missing id ⇒ ``DEPENDENCY_UNRESOLVED`` naming each unresolvable id
        (error catalog §1.1 — single shared identifier); structural defects in
        the PROPOSED content surface as the same dependency-family code here
        (apply-side), while the rollback PROPose path keeps its pinned
        VALIDATION_ERROR placement separately (§1.2 bullet 5). Zero writes:
        callers invoke this before any put/history/audit mutation (§7).
        """
        try:
            missing = self._check_declared_deps(
                action=action, scope=scope, skill_id=skill_id, content=content)
        except ValueError as e:
            raise ServiceError("DEPENDENCY_UNRESOLVED", str(e)) from e
        if missing:
            raise ServiceError(
                "DEPENDENCY_UNRESOLVED",
                f"{action} of {scope}/{skill_id!r} declares depends_on id(s) "
                f"that do not exist in scope {scope!r}: "
                f"{', '.join(missing)}. Repair by updating the content to a "
                f"resolvable dependency, or create the missing skill first.")

    def _propose_dep_gate(self, *, action: str, scope: str, skill_id: str,
                          content: str) -> list[str]:
        """C1 propose-time existence validation (FR-003).

        Offending ids ⇒ ``VALIDATION_ERROR`` listing them; nothing stored
        (callers gate BEFORE ``_write_proposal``). Returns the surviving
        legacy-preserved unresolved ids (warning obligation §3 item 2)."""
        try:
            declared = self._strict_deps(content)
        except ValueError as e:
            raise ServiceError("VALIDATION_ERROR", str(e)) from e
        base = self._parsed_base_deps(scope, skill_id) \
            if action != ACTION_CREATE else []
        exempt = set(base) if base is not None else set()
        offenders = [d for d in declared
                     if d not in exempt
                     and self.backend.get_skill(scope, d) is None]
        if offenders:
            raise ServiceError(
                "VALIDATION_ERROR",
                f"{action} declares depends_on id(s) that do not exist in "
                f"scope {scope!r}: {', '.join(offenders)}. Every dependency "
                f"must name an existing skill in the same scope; fix the "
                f"depends_on list or create the missing skill first.")
        # FR-023 warning obligation: EACH surviving legacy entry named.
        preserved_legacy = [d for d in declared if d in exempt]
        return self._unresolved_ids(scope, preserved_legacy)

    def _legacy_warnings(self, scope: str, unresolved: list[str]) -> list[str]:
        """Non-blocking warnings listing each unresolved legacy id (§3 item 2)."""
        return [f"保留既有未解析依賴（legacy edge，不阻塞）：{dep} — "
                f"{scope} 內不存在此 skill；建議後續更新時修復或移除該條目"
                for dep in unresolved]

    def _apply_dep_revalidation_rollback(self, *, scope: str, skill_id: str,
                                         content: str) -> None:
        """C2 apply-time revalidation on the rollback path (D-08).

        Exemption base = entries present in the CURRENT stored base; an
        unresolvable id ⇒ ``DEPENDENCY_UNRESOLVED`` carrying repair-path
        guidance (update with repaired content, or recreate the target dep
        skill — T012 acceptance wording)."""
        try:
            declared = self._strict_deps(content)
        except ValueError as e:
            raise ServiceError("DEPENDENCY_UNRESOLVED",
                               f"rollback of {scope}/{skill_id!r}: {e}") from e
        base = self._parsed_base_deps(scope, skill_id)
        exempt = set(base) if base is not None else set()
        missing = [d for d in declared if d not in exempt]
        if missing:
            raise ServiceError(
                "DEPENDENCY_UNRESOLVED",
                f"rollback of {scope}/{skill_id!r} re-ingests depends_on id(s) "
                f"that do not exist in scope {scope!r}: {', '.join(missing)}. "
                f"To repair: update the skill with repaired content (drop or "
                f"fix the dependency), or recreate the missing target skill "
                f"first.")

    # --- propose --------------------------------------------------------
    def propose(self, action: str, scope: str, skill_id: str | None = None,
                content: str | None = None, reason: str | None = None,
                target_version: int | None = None,
                target_scope: str | None = None,
                session: str | None = None,
                force: bool = False) -> dict:
        self._require_scope(scope)
        self._enforce_meta(reason=reason, session=session)
        if not reason:
            raise ServiceError("VALIDATION_ERROR", "reason is required")
        now = utcnow()
        pid = new_proposal_id(now)
        expires = now + timedelta(hours=self.config.proposal_ttl_hours)

        # ---- capacity gate (propose side) ----
        cap_target = scope
        if action == ACTION_MOVE:
            if not target_scope:
                raise ServiceError("VALIDATION_ERROR", "move requires target_scope")
            cap_target = target_scope
        elif action == ACTION_RESTORE:
            cap_target = scope
        if action in (ACTION_CREATE, ACTION_RESTORE, ACTION_MOVE):
            if self._cap_reached(cap_target):
                return {
                    "ok": False,
                    "error": "CAP_REACHED",
                    "message": (f"{cap_target} scope reached cap "
                                f"{self.config.max_skills_per_scope}"),
                    "scope": cap_target,
                    "count": self._active_count(cap_target),
                    "cap": self.config.max_skills_per_scope,
                    "eviction_candidates": self._eviction_candidates(cap_target),
                    "next": ("優先合併：update 既有 skill 或向用戶提合併建議；或先 "
                             "propose(action=delete) 淘汰一個再試"),
                }

        # ---- FR-010 pending-cap critical section (T034 / D-01) ----------------
        # contracts/proposal-lifecycle-contracts.md §3 Atomic-unit rule, verbatim:
        # "one propose call computes `existing_unresolved(scope) + len(new_records_this_call)` inside the serialization boundary — sqlite: single BEGIN IMMEDIATE transaction formed by scope_write_lock(scope) + backend.transaction() (count and inserts share the transaction; autocommit connections prevent implicit-txn races); local: scope flock held across count+writes."
        # The unresolved-count is computed INSIDE this boundary, never pre-computed
        # outside (plan UV-a). A rejection stores NOTHING — including half companion
        # sets of a forced delete (FR-010 fail-before-store / no-half-created-set
        # invariant). No new GC trigger and no new lock ordering: the same two
        # primitives apply() already uses, acquired in the same fixed order
        # scope→txn; per-skill flocks are never taken on this path (the propose
        # handlers only read skills and write proposal records), so the single
        # acquisition cannot self-deadlock. Scope choice: counting/locking ride the
        # PROPOSAL's own recorded scope — every record this call creates (companions
        # included) lands in that same scope, which is also where local stores its
        # files and what sqlite rows carry in ``proposals.scope``.
        with self.backend.scope_write_lock(scope):
            with self.backend.transaction():
                rejection = self._pending_cap_gate(
                    action=action, scope=scope, skill_id=skill_id, force=force)
                if rejection is not None:
                    # fail-before-store: the gate returns before ANY write of this
                    # call; dict-return channel per error-catalog §1.1 row 1 /
                    # preamble CAP_REACHED precedent (rejections never raise).
                    return rejection
                return self._propose_dispatch(action, pid, now, expires, scope,
                                              skill_id, content, reason,
                                              target_version, target_scope,
                                              session, force)

    def _unresolved_count(self, scope: str) -> int:
        """Committed unresolved-proposal count for ``scope`` (data-model.md §4):
        live-pending ∪ expired-marked-unpruned records; applied/discarded/invalidated
        never count. Rides the shipped read API only — identical on both backends by
        construction (NFR-004). Called INSIDE the propose critical section, so the
        count is never stale relative to this call's own inserts (lifecycle §3:
        "the unresolved-count is computed *inside* that boundary")."""
        return sum(1 for p in self.backend.list_proposals(scope)
                   if p.get("status") in UNRESOLVED_PROPOSAL_STATUSES)

    def _pending_cap_gate(self, *, action: str, scope: str,
                          skill_id: str | None, force: bool):
        """FR-010 pending-cap gate — runs INSIDE the propose critical section
        (``scope_write_lock`` + ``transaction()``), BEFORE any record of this call
        exists.

        Computes ``existing_unresolved(scope) + len(new_records_this_call)`` and,
        when the sum EXCEEDS ``MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE``, rejects
        the WHOLE call with ``PENDING_CAP_REACHED`` (error catalog §1.1 row 1 pins
        the field set: ``{ok:false, error, message, scope, count, cap}`` + optional
        ``next`` — no wrong-family guidance fields; nothing of this call is stored).
        Comparison is strict ``>``: the equality boundary (sum == cap) accepts. Cap
        ``0`` = unlimited only as an explicit operator choice (§3.1 row 1); negatives
        are already clamped to 0 by ``_get_int(lo=0)`` so they behave as that
        explicit unlimited choice (lifecycle §3 "Cap accounting under defaults").

        A forced delete's companion update set counts as ONE unit (FR-010 no-half-
        created-proposal-set invariant): planned size = 1 delete + one parsed
        dependent update each. Fail-closed unparseable candidates never become
        companions — ``_propose_delete`` refuses the whole call while any remain
        (dependency-validation.md §4) — so they cannot make this count under-count;
        non-forced deletes create exactly one record (the companion loop only runs
        under force, and an ordinary delete with blockers never reaches a write)."""
        cap = self.config.max_pending_proposals_per_scope
        if cap <= 0:
            return None                    # explicit operator choice: unlimited
        existing = self._unresolved_count(scope)
        planned = 1                        # every accepted call stores one record…
        if action == ACTION_DELETE and force:
            dependents, _unparseable = self._dependents_blocking(scope, skill_id)
            planned += len(dependents)     # …a forced delete adds its companion set
        if existing + planned <= cap:      # strict > rejects; equality accepts
            return None
        # §1.1 row 1 field-set pin — count context mirrors the active-skill
        # precedent's semantics ("count" = current unresolved count at rejection);
        # wrong-family fields (eviction/merge guidance) are prohibited here because
        # they do not reduce the unresolved-proposal count; `next` points only at
        # the real levers named by lifecycle §3 (discard + retention knobs).
        return {
            "ok": False,
            "error": "PENDING_CAP_REACHED",
            "message": (f"{scope} scope reached the unresolved-proposal cap "
                        f"({existing}/{cap}; counting class = live-pending ∪ "
                        f"expired-marked-unpruned, data-model §4). This propose "
                        f"would add {planned} record(s), exceeding "
                        f"MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE={cap}. "
                        f"Fail-before-store: nothing of this call was stored."),
            "scope": scope,
            "count": existing,
            "cap": cap,
            "next": ("釋放配額的真實槓桿（lifecycle §3：operator levers = discard + "
                     "retention knobs）：對既有提案 apply 或 discard（捨棄）；或由操作員"
                     "調高 MCP_SKILLS_MAX_PENDING_PROPOSALS_PER_SCOPE；或設定正值的 "
                     "MCP_SKILLS_PROPOSAL_KEEP_DAYS，讓終結記錄經保留期清除。"),
        }

    def _propose_dispatch(self, action, pid, now, expires, scope, skill_id,
                          content, reason, target_version, target_scope,
                          session, force):
        """Action-specific validation + handler call — executed INSIDE the FR-010
        pending-cap critical section (body unchanged from pre-T034 propose())."""
        # ---- action-specific validation ----
        if action == ACTION_CREATE:
            return self._propose_create(pid, now, expires, scope, skill_id,
                                        content, reason, session)
        if action == ACTION_UPDATE:
            return self._propose_simple(pid, now, expires, scope, skill_id,
                                        content, reason, session,
                                        action="update", bump=True)
        if action == ACTION_ROLLBACK:
            return self._propose_rollback(pid, now, expires, scope, skill_id,
                                          reason, target_version, session)
        if action == ACTION_DELETE:
            return self._propose_delete(pid, now, expires, scope, skill_id,
                                        reason, session,
                                        force=force)
        if action == ACTION_MOVE:
            return self._propose_move(pid, now, expires, scope, skill_id,
                                      target_scope, reason, session)
        if action == ACTION_RESTORE:
            return self._propose_restore(pid, now, expires, scope, skill_id,
                                         reason, session)
        raise ServiceError("INVALID_ACTION", f"unknown action {action!r}")

    def _write_proposal(self, *, pid, now, expires, action, scope, skill_id,
                        reason, session, base_sha, content_sha, content, diff,
                        warnings, target_scope=None, extra=None):
        proposal = {
            "id": pid, "status": "pending", "created": iso(now),
            "expires": iso(expires), "action": action, "scope": scope,
            "skill_id": skill_id, "reason": reason, "session": session or "",
            "base_sha256": base_sha, "content_sha256": content_sha,
            "content": content, "diff": diff, "warnings": warnings,
            "applied_at": None, "target_scope": target_scope,
        }
        if extra:
            proposal.update(extra)
        self.backend.create_proposal(proposal)
        return proposal

    def _propose_create(self, pid, now, expires, scope, skill_id, content,
                        reason, session):
        if not skill_id or not validate_slug(skill_id):
            raise ServiceError("INVALID_SLUG",
                               f"create requires a valid slug, got {skill_id!r}")
        if not content:
            raise ServiceError("VALIDATION_ERROR", "create requires content")
        if self.backend.get_skill(scope, skill_id) is not None:
            raise ServiceError("PROPOSAL_STALE",
                               f"skill {skill_id!r} already exists in {scope}")
        parsed = split_markdown(content)
        existing = []
        for sc in ("global", "project"):
            if sc == "project" and not self.config.project_enabled:
                continue
            for sid in self.backend.list_skill_ids(sc):
                row = self.backend.get_skill(sc, sid)
                existing.append({
                    "scope": sc, "name": split_markdown(row.content).frontmatter.get("name", sid),
                    "description": split_markdown(row.content).frontmatter.get("description", ""),
                    "tags": split_markdown(row.content).frontmatter.get("tags", []),
                    "body": row.content,
                })
        merge_candidates = compute_merge_candidates(parsed, existing)
        mw = []
        for mc in merge_candidates:
            if mc.relation in ("duplicate", "subcase"):
                mw.append(f"相似既有 skill（{mc.relation}）: {mc.name} ({mc.scope}) — {mc.suggestion}")
        res = validate_create(slug=skill_id, scope=scope, parsed=parsed,
                              merge_warnings=mw,
                              body_warn_bytes=self.config.body_warn_bytes,
                              body_reject_bytes=self.config.body_reject_bytes)
        if not res.ok:
            raise ServiceError("VALIDATION_ERROR", "; ".join(res.errors))
        depends_on = None
        # FR-003 (C1): propose-time existence validation — every declared id
        # must resolve in-scope or be §2-exempt; nothing stored on violation.
        preserved_legacy = self._propose_dep_gate(
            action=ACTION_CREATE, scope=scope, skill_id=skill_id, content=content)
        if "depends_on" in parsed.frontmatter:
            depends_on = extract_depends_on(parsed)
        canonical = build_canonical(scope=scope, version=1, created=iso(now),
                                    updated=iso(now),
                                    name=str(parsed.frontmatter.get("name", skill_id)),
                                    description=str(parsed.frontmatter.get("description", "")),
                                    tags=list(parsed.frontmatter.get("tags") or []),
                                    body=parsed.body,
                                    depends_on=depends_on)
        warnings = list(res.warnings)
        # FR-023 §3 item 2: non-blocking warning listing EACH surviving legacy
        # dangling edge preserved through the C1 exemption (shown with diff).
        if preserved_legacy:
            warnings.extend(self._legacy_warnings(scope, preserved_legacy))
        proposal = self._write_proposal(
            pid=pid, now=now, expires=expires, action=ACTION_CREATE, scope=scope,
            skill_id=skill_id, reason=reason, session=session,
            base_sha=compute_sha256(""), content_sha=compute_sha256(canonical),
            content=canonical, diff=unified_diff("", canonical), warnings=warnings,
            extra={"validation": validation_assessment(warnings)})
        return self._propose_result(proposal, merge_candidates)

    def _canonical_from_agent(self, parsed: ParsedSkill, *, scope, version,
                              created, updated) -> str:
        fm = parsed.frontmatter
        depends_on = None
        if "depends_on" in fm:
            depends_on = extract_depends_on(parsed)
        return build_canonical(
            scope=scope, version=version, created=created, updated=updated,
            name=str(fm.get("name", "")), description=str(fm.get("description", "")),
            tags=list(fm.get("tags") or []), body=parsed.body,
            depends_on=depends_on)

    def _current_canonical(self, scope, skill_id) -> str:
        row = self.backend.get_skill(scope, skill_id)
        if row is None:
            raise ServiceError("SKILL_NOT_FOUND", f"{scope}/{skill_id} not found")
        return row.content

    def _propose_simple(self, pid, now, expires, scope, skill_id, content,
                        reason, session, *, action, bump):
        if not content:
            raise ServiceError("VALIDATION_ERROR", f"{action} requires content")
        current = self._current_canonical(scope, skill_id)
        cur_version = split_markdown(current).frontmatter.get("version", 0)
        new_version = int(cur_version) + 1 if bump else int(cur_version)
        parsed = split_markdown(content)
        if action == ACTION_UPDATE:
            res = validate_update(slug=skill_id, parsed=parsed,
                                  body_warn_bytes=self.config.body_warn_bytes,
                                  body_reject_bytes=self.config.body_reject_bytes)
            if not res.ok:
                raise ServiceError("VALIDATION_ERROR", "; ".join(res.errors))
            # NO_CHANGE: the agent-owned content is identical to what is stored
            # (server-owned version/created/updated normalized away) — write
            # nothing and surface the contract error (contracts/mcp-tools.md).
            noop = self._canonical_from_agent(
                parsed, scope=scope, version=int(cur_version),
                created=split_markdown(current).frontmatter.get("created", iso(now)),
                updated=split_markdown(current).frontmatter.get("updated", iso(now)))
            if compute_sha256(noop) == compute_sha256(current):
                raise ServiceError("NO_CHANGE",
                                   f"{action} proposed content identical to current")
        else:
            res = ParsedSkill(frontmatter={}, body="")  # unused
        # FR-003 (C1): same propose-time existence gate for update — new
        # dangling entries are refused even when legacy base edges survive.
        preserved_legacy = self._propose_dep_gate(
            action=action, scope=scope, skill_id=skill_id, content=content)
        canonical = self._canonical_from_agent(
            parsed, scope=scope, version=new_version,
            created=split_markdown(current).frontmatter.get("created", iso(now)),
            updated=iso(now))
        warnings = list(res.warnings)
        if preserved_legacy:
            warnings.extend(self._legacy_warnings(scope, preserved_legacy))
        # Pre-apply validation-gate assessment for update proposals (FR-007 /
        # FR-016): surfaced on the stored proposal so the user sees an
        # unvalidated flag (e.g. secrets) before they consent to apply. The
        # `run_evidence` half is the FR-007 signal — recorded runs *inform* the
        # update decision; they never decide it unilaterally.
        extra = None
        if action == ACTION_UPDATE:
            assessment = validation_assessment(warnings)
            assessment["run_evidence"] = self._run_evidence(scope, skill_id)
            extra = {"validation": assessment}
        proposal = self._write_proposal(
            pid=pid, now=now, expires=expires, action=action, scope=scope,
            skill_id=skill_id, reason=reason, session=session,
            base_sha=compute_sha256(current), content_sha=compute_sha256(canonical),
            content=canonical, diff=unified_diff(current, canonical),
            warnings=warnings, extra=extra)
        return self._propose_result(proposal, [])

    def _propose_rollback(self, pid, now, expires, scope, skill_id, reason,
                          target_version, session):
        if target_version is None:
            raise ServiceError("VALIDATION_ERROR", "rollback requires target_version")
        current = self._current_canonical(scope, skill_id)
        history = self.backend.get_history(scope, skill_id)
        ver_map = {h["version"]: h for h in history}
        if target_version not in ver_map:
            raise ServiceError("VERSION_NOT_FOUND",
                               f"version {target_version} pruned for {skill_id}")
        vrow = self.backend.get_version(scope, skill_id, target_version)
        if vrow is None:
            raise ServiceError("VERSION_NOT_FOUND",
                               f"version {target_version} not found")
        # roll back = take target body, mint new version, server rewrites fm
        parsed = split_markdown(vrow)
        # D-08 (catalog §1.2 bullet 5, pinned): structural parse of the archived
        # version's ``depends_on`` at PROPOSE time — a defect is named as
        # VALIDATION_ERROR here and NO proposal is stored; today's uncaught
        # extract_depends_on raise escaping as INTERNAL_ERROR is gone. Only the
        # STRUCTURAL family is gated here; existence resolves at apply (C2).
        try:
            self._strict_deps(vrow)
        except ValueError as e:
            raise ServiceError(
                "VALIDATION_ERROR",
                f"rollback target version {target_version} of "
                f"{scope}/{skill_id!r} carries a structurally broken "
                f"'depends_on' field ({e}); the archived content cannot be "
                f"re-ingested. Repair the stored version content first.") \
                from e
        cur_version = int(split_markdown(current).frontmatter.get("version", 0))
        new_version = cur_version + 1
        canonical = self._canonical_from_agent(
            parsed, scope=scope, version=new_version,
            created=split_markdown(current).frontmatter.get("created", iso(now)),
            updated=iso(now))
        proposal = self._write_proposal(
            pid=pid, now=now, expires=expires, action=ACTION_ROLLBACK, scope=scope,
            skill_id=skill_id, reason=reason, session=session,
            base_sha=compute_sha256(current), content_sha=compute_sha256(canonical),
            content=canonical, diff=unified_diff(current, canonical), warnings=[])
        return self._propose_result(proposal, [])

    def _propose_delete(self, pid, now, expires, scope, skill_id, reason, session,
                        force=False):
        current = self._current_canonical(scope, skill_id)
        dependents, unparseable = self._dependents_blocking(scope, skill_id)
        blockers = dependents + [s for s in unparseable if s not in dependents]
        if not force and blockers:
            raise ServiceError(
                "DEPENDENCY_REQUIRED",
                f"skill {skill_id!r} is required by skill(s) "
                f"{', '.join(blockers)}; a skill must not be deleted while "
                f"other skills depend on it. The MCP must remind the user not "
                f"to delete it; to proceed, first update the dependent skill(s) "
                f"to remove the dependency, or pass force: true to force the "
                f"delete (the MCP will then also propose updates for the "
                f"dependent skill(s)).")
        # When the user insists (force), every PARSED dependent gets an update
        # proposal removing only the target from its depends_on; compute them
        # before writing the delete proposal so a failure leaves no
        # half-created proposal set. Fail-closed candidates (§4) cannot be
        # auto-repaired — force refuses while any remain, naming them: their
        # true dependency sets are unknown (D-13 + FR-002 identical semantics).
        if force and unparseable:
            raise ServiceError(
                "DEPENDENCY_REQUIRED",
                f"skill {skill_id!r} cannot be force-deleted while in-scope "
                f"stored skill(s) with unreadable content may depend on it: "
                f"{', '.join(unparseable)}. Their frontmatter fails strict "
                f"parsing, so their dependency declarations cannot be verified "
                f"(fail-closed). Repair or remove those skill(s) first.")
        update_proposals: list[dict] = []
        if force and dependents:
            for dep_id in dependents:
                upid = new_proposal_id(now)
                uexpires = now + timedelta(hours=self.config.proposal_ttl_hours)
                upd_reason = (f"remove dependency on {skill_id} "
                              f"(forced delete of {skill_id})")
                upd = self._propose_dependent_update(
                    upid, now, uexpires, scope, dep_id, skill_id,
                    upd_reason, session)
                update_proposals.append(upd)
        stamp = now.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")
        key = f"{skill_id}__{stamp}"
        # FR-002 marker persistence (data-model §1 rows): ``forced`` truthy only
        # when this propose flow was forced; ``companion_proposal_ids`` links the
        # companion set for apply-time coverage. Extras channel survives store
        # round-trips on both backends without migration.
        extra = {"_archive_key": key}
        if force:
            extra["forced"] = True
            extra["companion_proposal_ids"] = [u["id"] for u in update_proposals]
        proposal = self._write_proposal(
            pid=pid, now=now, expires=expires, action=ACTION_DELETE, scope=scope,
            skill_id=skill_id, reason=reason, session=session,
            base_sha=compute_sha256(current), content_sha="", content=None,
            diff=unified_diff(current, ""), warnings=[],
            extra=extra)
        result = self._propose_result(proposal, [])
        if update_proposals:
            result["dependent_updates"] = [
                self._proposal_summary(u) for u in update_proposals]
        return result

    def _dependents_of(self, scope: str, target_id: str) -> list[str]:
        """Active skills in ``scope`` whose ``depends_on`` contains ``target_id``.

        D-14 fail-closed probe (contracts/dependency-validation.md §4): a stored
        skill whose content fails strict parsing — or whose ``depends_on``
        extraction raises, OR which degrades to an empty parse while its raw
        frontmatter block visibly declares dependencies (skill.py L96–103
        silent degradation) — is treated as *potentially dependent* and NAMED in
        the returned list (marked with a leading probe-failure convention the
        callers turn into actionable refusals). Detection never relies on
        exceptions alone. This module-level helper keeps its historical
        tolerant semantics for read-side callers; delete-protection uses
        :meth:`_dependent_scan` instead."""
        out = []
        for sid in self.backend.list_skill_ids(scope):
            row = self.backend.get_skill(scope, sid)
            if row is None:
                continue
            try:
                parsed = split_markdown(row.content)
                deps = extract_depends_on(parsed)
            except ValueError:
                # Corrupt stored frontmatter: ignore the skill defensively.
                continue
            if target_id in deps:
                out.append(sid)
        return out

    def _dependents_blocking(self, scope: str, target_id: str):
        """Delete-protection scan: returns ``(blocking_ids, unparseable)``.

        ``blocking_ids`` = active skills declaring ``target_id`` (parsed set);
        ``unparseable`` = fail-closed candidates (§4). Either non-empty blocks
        an ordinary delete; the forced path checks companion coverage over the
        union with identical semantics (FR-002 binding clause)."""
        dependents: list[str] = []
        unparseable: list[str] = []
        for sid in self.backend.list_skill_ids(scope):
            row = self.backend.get_skill(scope, sid)
            if row is None:
                continue
            try:
                deps = self._strict_deps(row.content)
            except ValueError:
                unparseable.append(sid)   # fail-closed (§4 probe failure)
                continue
            if not deps and "depends_on" in (row.content or ""):
                unparseable.append(sid)   # degraded parse of a declaring block
                continue
            if target_id in deps:
                dependents.append(sid)
        return dependents, unparseable

    def _propose_dependent_update(self, pid, now, expires, scope, skill_id,
                                   removed_id, reason, session) -> dict:
        """Create an update proposal for ``skill_id`` that removes
        ``removed_id`` from its ``depends_on`` (other dependencies kept)."""
        row = self.backend.get_skill(scope, skill_id)
        if row is None:
            raise ServiceError("SKILL_NOT_FOUND", f"{scope}/{skill_id} not found")
        current = row.content
        parsed = split_markdown(current)
        deps = extract_depends_on(parsed)
        if removed_id not in deps:
            raise ServiceError(
                "VALIDATION_ERROR",
                f"skill {skill_id!r} does not depend on {removed_id!r}")
        new_deps = [d for d in deps if d != removed_id]
        fm = dict(parsed.frontmatter)
        if new_deps:
            fm["depends_on"] = new_deps
        else:
            fm.pop("depends_on", None)
        new_parsed = ParsedSkill(frontmatter=fm, body=parsed.body)
        res = validate_update(slug=skill_id, parsed=new_parsed,
                              body_warn_bytes=self.config.body_warn_bytes,
                              body_reject_bytes=self.config.body_reject_bytes)
        if not res.ok:
            raise ServiceError("VALIDATION_ERROR", "; ".join(res.errors))
        cur_version = int(parsed.frontmatter.get("version", 0) or 0)
        canonical = build_canonical(
            scope=scope, version=cur_version + 1,
            created=str(parsed.frontmatter.get("created") or iso(now)),
            updated=iso(now),
            name=str(fm.get("name", skill_id)),
            description=str(fm.get("description", "")),
            tags=list(fm.get("tags") or []),
            body=new_parsed.body,
            depends_on=new_deps if new_deps else None)
        return self._write_proposal(
            pid=pid, now=now, expires=expires, action=ACTION_UPDATE,
            scope=scope, skill_id=skill_id, reason=reason, session=session,
            base_sha=compute_sha256(current), content_sha=compute_sha256(canonical),
            content=canonical, diff=unified_diff(current, canonical),
            warnings=list(res.warnings))

    def _proposal_summary(self, proposal: dict) -> dict:
        return {
            "proposal_id": proposal["id"],
            "uri": f"skills://proposal/{proposal['id']}",
            "action": proposal["action"],
            "scope": proposal["scope"],
            "skill_id": proposal["skill_id"],
            "reason": proposal["reason"],
            "diff": proposal["diff"],
            "base_sha256": proposal["base_sha256"],
            "content_sha256": proposal["content_sha256"],
            "expires_at": proposal["expires"],
        }

    def _propose_move(self, pid, now, expires, scope, skill_id, target_scope,
                      reason, session):
        if not target_scope:
            raise ServiceError("VALIDATION_ERROR", "move requires target_scope")
        if target_scope not in ("global", "project"):
            raise ServiceError("INVALID_SCOPE", f"bad target_scope {target_scope!r}")
        if target_scope == "project" and not self.config.project_enabled:
            raise ServiceError("SCOPE_DISABLED", "project scope disabled")
        current = self._current_canonical(scope, skill_id)
        if self.backend.get_skill(target_scope, skill_id) is not None:
            raise ServiceError("PROPOSAL_STALE",
                               f"{skill_id!r} already exists in {target_scope}")
        # rewrite scope in frontmatter for the diff
        parsed = split_markdown(current)
        fm = dict(parsed.frontmatter)
        fm["scope"] = target_scope
        import yaml
        new_fm = "---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True) + "---\n\n"
        new_body = parsed.body
        if not new_body.endswith("\n"):
            new_body += "\n"
        new_canonical = new_fm + new_body
        proposal = self._write_proposal(
            pid=pid, now=now, expires=expires, action=ACTION_MOVE, scope=scope,
            skill_id=skill_id, reason=reason, session=session,
            base_sha=compute_sha256(current), content_sha=compute_sha256(new_canonical),
            content=new_canonical, diff=unified_diff(current, new_canonical),
            warnings=[], target_scope=target_scope)
        return self._propose_result(proposal, [])

    def _propose_restore(self, pid, now, expires, scope, skill_id, reason, session):
        archives = self.backend.list_archives(scope)
        match = next((a for a in archives if a["slug"] == skill_id), None)
        if match is None:
            raise ServiceError("PROPOSAL_NOT_FOUND",
                               f"no archive for {skill_id!r} in {scope}")
        cur = self.backend.get_skill(scope, skill_id)
        if cur is not None:
            raise ServiceError("PROPOSAL_STALE",
                               f"{skill_id!r} already exists in {scope}")
        # content known only at apply (backend mints version); store empty here
        proposal = self._write_proposal(
            pid=pid, now=now, expires=expires, action=ACTION_RESTORE, scope=scope,
            skill_id=skill_id, reason=reason, session=session,
            base_sha="", content_sha="", content=None,
            diff="(content taken from archive at apply time)", warnings=[],
            extra={"_archive_key": match["key"]})
        return self._propose_result(proposal, [])

    def _propose_result(self, proposal, merge_candidates) -> dict:
        return {
            "ok": True,
            "proposal_id": proposal["id"],
            "uri": f"skills://proposal/{proposal['id']}",
            "diff": proposal["diff"],
            "warnings": proposal["warnings"],
            "validation": proposal.get("validation"),
            "merge_candidates": [
                {"scope": m.scope, "name": m.name, "relation": m.relation,
                 "evidence": m.evidence, "suggestion": m.suggestion}
                for m in merge_candidates
            ],
            "expires_at": proposal["expires"],
            "next": ("向用戶完整展示 diff 與合併候選；用戶同意後調用 apply_skill_change"),
        }

    # --- apply ----------------------------------------------------------
    def apply(self, proposal_id: str, session: str | None = None) -> dict:
        self._enforce_meta(session=session)
        proposal = self.backend.get_proposal(proposal_id)
        if proposal is None:
            raise ServiceError("PROPOSAL_NOT_FOUND", f"proposal {proposal_id!r}")
        now = utcnow()
        # lazy expiry
        if proposal["status"] == "pending" and now.isoformat() > proposal["expires"]:
            self.backend.set_proposal_status(proposal_id, "expired")
            proposal["status"] = "expired"
        if proposal["status"] == "expired":
            raise ServiceError("PROPOSAL_EXPIRED", "proposal expired")
        if proposal["status"] != "pending":
            raise ServiceError("PROPOSAL_NOT_PENDING",
                               f"proposal is {proposal['status']}")
        scope = proposal["scope"]
        skill_id = proposal["skill_id"]

        with self.backend.scope_write_lock(scope):
            with self.backend.skill_write_lock(scope, skill_id):
                # One DB transaction for the whole apply (T-1 / T-7): sqlite
                # runs put_skill + append_history + set_proposal_status +
                # append_audit in a single BEGIN IMMEDIATE block, so concurrent
                # writers serialize and an in-block failure rolls the batch —
                # including the audit row — back with everything else. The
                # default backend is a no-op here — local already serializes via
                # the per-skill flock above and writes each file atomically.
                with self.backend.transaction():
                    # D-02 ordering fix (T028 / FR-011): _do_apply runs FIRST;
                    # only after it returns successfully do sibling pendings get
                    # invalidated — a failed apply now writes zero status changes
                    # anywhere (the old pre-outcome `_invalidate_siblings` call
                    # site was the F5 defect). The trigger stays unconditional
                    # for all six actions at this one call site; no siblings ⇒
                    # empty list = triggered no-op.
                    result = self._do_apply(proposal, now, session)
                    invalidated = self._invalidate_siblings(
                        proposal_id, scope, skill_id)
                    result["invalidated"] = invalidated
                    # data-model.md state machine: apply -> applied. Mark this
                    # proposal terminal and record when it was applied
                    # (previously left as "pending", which also broke proposal GC).
                    self.backend.set_proposal_status(
                        proposal_id, "applied", applied_at=now.isoformat())
                    # ONE hoisted audit write for all six actions (D-02/T028;
                    # lifecycle §4 Audit-coupling): receives the REAL
                    # post-invalidation list; shape unchanged — action/version
                    # derive from proposal+result. Same lock+transaction block,
                    # pinned order status-batch-then-audit.
                    self._write_audit(proposal["action"], scope, skill_id,
                                      result.get("version"),
                                      proposal["reason"], proposal_id, session,
                                      invalidated)
            self._regenerate_index(scope)
        self._gc_best_effort()
        # FR-020: which resources changed so the client can invalidate caches.
        result["changed_uris"] = self._apply_changed_uris(proposal_id, result)
        return result

    # --- D-05 restore prepare (T044) --------------------------------------
    def _prepare_restore(self, scope: str, key: str) -> tuple[dict, list[str]]:
        """D-05 shared service-layer restore preparation step — the single validation
        point feeding BOTH backends ("parity falls out structurally when both backends
        write the shared prepared payload", contracts/dependency-validation.md §5).

        Position in the flow (Constitution III concurrency / T036 precedent): invoked
        from :meth:`_do_apply`'s ACTION_RESTORE branch, i.e. INSIDE apply()'s
        serialization boundary (scope flock → skill flock → transaction block) and
        BEFORE any write of this action — every gate below completes or the call
        raises, so a refused restore has written nothing anywhere (§7 zero-write
        discipline; Principle IV consent surface untouched). Read-only by
        construction: the store primitives used here (:meth:`get_archive`,
        :meth:`get_skill`, :meth:`get_archive_digest`) acquire no locks on either
        backend ⇒ ZERO new lock acquisitions and zero new lock ordering; single
        acquisition of the boundary's existing locks covers the whole step.

        Fault precedence follows §5's canonical "Fault precedence (pinned)"
        enumeration — first failure wins; the steps below execute 1:1 in enumerated
        order (binding text consumed by pointer at contracts/dependency-validation.md
        §5, not re-typed here):

        1. strict archive fetch — absent ⇒ the existing ``PROPOSAL_NOT_FOUND`` path,
           code unchanged (A8 frozen inventory; same code family
           :meth:`_propose_restore` already uses for a missing archive).
        2. target presence/state re-check (§C5 i-a) — restore requires its target to
           be ABSENT; unexpected presence ⇒ ``RESTORE_REJECTED`` naming the failed
           check. This is HEAD's apply-time presence refusal RE-HOMED from the
           ACTION_RESTORE branch (it raised ``PROPOSAL_STALE`` there): same check,
           new family code per error catalog §1.1 + triage-r4 patch B(iv). Operand
           equivalence: product-reachable states always have proposal skill_id ==
           backend-derived archive slug == ``key.split("__")[0]`` (propose matches
           archives by that very slug), so the derived operand is observably identical
           to HEAD's here. Propose-time staleness codes remain untouched elsewhere
           (A8); no legacy test pins this path's old code (grep re-verified at T044).
        3. FR-012 identity — in-archive frontmatter ``name`` must equal the
           storage-key slug; mismatch / missing / corrupt identity ⇒
           ``RESTORE_REJECTED``. The write target derives ONLY from the storage key
           (data-model §5) — the in-archive name is validated, never trusted as the
           target: kills local's fm-name trust (the F6 redirect class) at the source
           and prevents the non-str-name carry-forward that crashes sqlite index
           regeneration post-commit.
        4. recorded-digest verification WHEN PRESENT — recorded ``content_sha256``
           vs sha256 of the fetched bytes: mismatch ⇒ ``RESTORE_REJECTED``; missing
           (legacy shape under either schema era) ⇒ A6 proceed-with-warning, NEVER a
           refusal source. Read-together obligation (frozen #12 reserved alternative):
           content (step 1) and recorded digest are read inside this same boundary
           window via the additive ``get_archive_digest`` side-read, keeping
           ``get_archive``'s observable ``{key, scope, content}`` contract
           byte-unchanged. Ambiguous evidence (missing file / torn JSON / non-string
           value ⇒ ``None``) is treated like absence: Constitution V — only positive
           mismatch may refuse; the warning carries the contract digest vocabulary.
        5. strict structural parse of the archived ``depends_on`` through the D-14
           house probe (:meth:`_strict_deps`) — failure ⇒ ``DEPENDENCY_UNRESOLVED``
           naming the structural defect (DR-R3F01 verbatim clause unchanged); this
           kills local's silent-drop catch ("declarations evaporate") and sqlite's
           raw-copy divergence class at the source, fail-closed per §5.
        6. in-scope existence resolution of every entry — unresolvable ids ⇒
           ``DEPENDENCY_UNRESOLVED`` naming EACH (FR-013/SC-014). No exemption
           applies: restore entries are newly declared by definition (§1-C5 — the
           target is absent, so no stored base exists). Runs REGARDLESS of digest
           presence — A6's warning path never exempts this check. Edge note: an entry
           naming the restored skill's own slug resolves against a provably-absent
           target (step 2) and therefore surfaces here as unresolvable — enumeration-
           faithful dependency-family routing; step 7's own-id gate stays as
           defense-in-depth for any future re-ordering.
        7. create-side validator-family re-run (§C5 i-b) on the prepared payload's
           validation face — any hard error of :func:`validate_create` ⇒
           ``RESTORE_REJECTED`` ('a corrupted/degraded skill cannot pass as mere
           existence.'); warnings stay non-blocking per shipped semantics. The re-run
           consumes the archive's RAW parsed fields with ZERO coercion anywhere in
           this path (§5 operationalization): a degraded value fails HERE instead of
           being repaired into clean payload — validating after any repair would
           defeat exactly that clause (e.g. a string ``tags`` would serialize through
           ``list()`` into per-character entries and slip past the gate).

        Returns ``(prepared, warnings)``:

        * ``prepared`` — the validated, uncoerced field set of the restore write
          target: ``skill_id`` derived ONLY from the storage key, the archived
          content bytes (digest-verified when recorded), the recorded digest or
          ``None``, the parsed frontmatter/body, and the normalized ``depends_on``
          list (``None`` = field absent). T045 landed: both backends write this
          payload AS-IS via ``backend.restore_skill(scope, key, prepared)`` — no
          re-serialization and zero post-verification transformation of ``content``
          anywhere downstream of step 4 (research R10 invariant); version minting +
          ledger replay/appends stay with the write path.
        * ``warnings`` — A6 proceed-with-warning text (digest vocabulary) for the
          caller to ride an observable output surface of the operation; empty unless
          step 4 took the missing-digest branch. A refusal discards it with the raise
          (no result exists to carry it — carrier behavior for refused ops is unpinned
          by any artifact, T040 decision-7 precedent).
        """
        # Step 1 — strict archive fetch (absent ⇒ existing PROPOSAL_NOT_FOUND path).
        archive = self.backend.get_archive(scope, key)
        if archive is None:
            raise ServiceError(
                "PROPOSAL_NOT_FOUND",
                f"no archive {key!r} in scope {scope!r} for restore — the archived "
                f"entry is gone by apply time")
        content = archive["content"]

        # Identity/write-target derivation: ONLY from the storage key (data-model §5;
        # local keys are "<slug>__<stamp>", list_archives slugs derive identically).
        slug = key.split("__")[0] if isinstance(key, str) else ""

        # Step 2 — target presence/state re-check (§C5 i-a); RE-HOMED HEAD refusal.
        if self.backend.get_skill(scope, slug) is not None:
            raise ServiceError(
                "RESTORE_REJECTED",
                f"restore integrity check failed (target presence/state): {slug!r} "
                f"already exists in scope {scope!r}; restore requires its target to "
                f"be absent — refusing rather than performing a blind overwrite")

        # Step 3 — FR-012 identity: in-archive name == storage-key slug.
        parsed = split_markdown(content)
        fm = parsed.frontmatter
        raw_name = fm.get("name")
        if not isinstance(raw_name, str) or raw_name != slug:
            raise ServiceError(
                "RESTORE_REJECTED",
                f"restore integrity check failed (archive identity): in-archive "
                f"frontmatter name {raw_name!r} does not equal the storage-key slug "
                f"{slug!r} of archive {key!r}; mismatch, missing or corrupt identity "
                f"data is refused — the write target derives only from the storage key")

        # Step 4 — recorded-digest verification WHEN PRESENT (read-together: this
        # side-read rides the same boundary window as the step-1 content fetch).
        warnings: list[str] = []
        recorded = self.backend.get_archive_digest(scope, key)
        if isinstance(recorded, str) and recorded:
            actual = compute_sha256(content)
            if recorded != actual:
                raise ServiceError(
                    "RESTORE_REJECTED",
                    f"restore integrity check failed (recorded content digest): "
                    f"archive {key!r} records content_sha256={recorded!r} but the "
                    f"stored bytes verify as sha256={actual!r}; refusing — a "
                    f"corrupted archive must not be restored")
        else:
            # A6 legacy shape: absence is evidence-free, never a verdict.
            warnings.append(
                f"A6 legacy archive {key!r}: no recorded content digest "
                f"(content_sha256) — byte verification skipped with warning per "
                f"spec A6; all presence/state/dependency/integrity checks still applied")

        # Step 5 — strict structural parse of the archived depends_on (D-14 probe).
        declared = "depends_on" in fm
        try:
            deps = self._strict_deps(content)
        except ValueError as exc:
            raise ServiceError(
                "DEPENDENCY_UNRESOLVED",
                f"restore ingestion of {scope}/{slug!r} (archive {key!r}): the "
                f"archived 'depends_on' field fails strict structural parse — {exc}. "
                f"Refusing fail-closed rather than dropping or ignoring the "
                f"declarations; a failed parse yields no resolvable entries."
            ) from exc

        # Step 6 — in-scope existence resolution of every entry (no exemption:
        # newly declared by definition, §1-C5; runs regardless of digest presence).
        missing = self._unresolved_ids(scope, deps)
        if missing:
            raise ServiceError(
                "DEPENDENCY_UNRESOLVED",
                f"restore of {scope}/{slug!r} re-ingests depends_on id(s) that do "
                f"not exist in scope {scope!r}: {', '.join(missing)}. Repair by "
                f"creating the missing skill first, or restore an archive whose "
                f"declarations all resolve.")

        # Step 7 — create-side validator-family re-run (§C5 i-b) on the raw parsed
        # payload face: degraded values fail here; nothing in this path coerces.
        verdict = validate_create(slug=slug, scope=scope, parsed=parsed,
                                  body_warn_bytes=self.config.body_warn_bytes,
                                  body_reject_bytes=self.config.body_reject_bytes)
        if not verdict.ok:
            raise ServiceError(
                "RESTORE_REJECTED",
                f"restore integrity check failed (create-side validator re-run) for "
                f"{scope}/{slug!r}: " + "; ".join(verdict.errors))

        prepared = {
            "scope": scope,
            "key": key,
            # Write target derived ONLY from the storage key (§5 / data-model §5).
            "skill_id": slug,
            # Archived skill.md bytes — digest-verified above when recorded.
            "content": content,
            # str | None; None = A6 legacy shape (no usable recorded digest).
            "recorded_digest": recorded,
            # ParsedSkill of the archived content (raw frontmatter + body).
            "parsed": parsed,
            # Normalized deduped declaration list; None = field absent (§2 shape).
            "depends_on": deps if declared else None,
        }
        return prepared, warnings

    def _do_apply(self, proposal, now, session) -> dict:
        """Per-action apply logic; refusals raise BEFORE any mutation of this
        branch (§7 zero-write discipline). The audit write no longer lives here
        — :meth:`apply` hoists it to a single post-invalidation call for all
        six actions (D-02/T028), so each returned dict carries the substance
        fields only and ``invalidated`` is attached by the caller once the real
        list exists."""
        action = proposal["action"]
        scope = proposal["scope"]
        skill_id = proposal["skill_id"]

        if action == ACTION_CREATE:
            if self.backend.get_skill(scope, skill_id) is not None:
                raise ServiceError("PROPOSAL_STALE", f"{skill_id!r} exists")
            if self._cap_reached(scope):
                raise ServiceError("CAP_REACHED", f"{scope} cap reached")
            # FR-004 (C2): revalidate declared deps against CURRENT store state
            # inside the serialization boundary, BEFORE any put/history/audit
            # write — missing id ⇒ DEPENDENCY_UNRESOLVED naming it; zero writes.
            self._apply_dep_revalidation(action=action, scope=scope,
                                         skill_id=skill_id,
                                         content=proposal["content"])
            self.backend.put_skill(scope, skill_id, proposal["content"], 1,
                                   iso(now), iso(now))
            self._append_history(scope, skill_id, 1, "create", proposal["reason"],
                                 proposal["content_sha256"], proposal["content"],
                                 iso(now))
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": 1}

        if action == ACTION_UPDATE:
            current = self._current_canonical(scope, skill_id)
            if compute_sha256(current) != proposal["base_sha256"]:
                raise ServiceError("PROPOSAL_STALE", "skill changed since propose")
            # FR-004 (C2): same boundary-inner revalidation for update.
            self._apply_dep_revalidation(action=action, scope=scope,
                                         skill_id=skill_id,
                                         content=proposal["content"])
            cur_version = int(split_markdown(current).frontmatter.get("version", 0))
            new_version = cur_version + 1
            self.backend.put_skill(scope, skill_id, proposal["content"], new_version,
                                   split_markdown(current).frontmatter.get("created", iso(now)),
                                   iso(now))
            self._append_history(scope, skill_id, new_version, "update",
                                 proposal["reason"], proposal["content_sha256"],
                                 proposal["content"], iso(now))
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": new_version}

        if action == ACTION_ROLLBACK:
            current = self._current_canonical(scope, skill_id)
            if compute_sha256(current) != proposal["base_sha256"]:
                raise ServiceError("PROPOSAL_STALE", "skill changed since propose")
            # D-08/C2 apply-side leg with repair-path guidance (T019 wording;
            # structural parse of the prepared payload was gated at propose).
            self._apply_dep_revalidation_rollback(
                scope=scope, skill_id=skill_id, content=proposal["content"])
            cur_version = int(split_markdown(current).frontmatter.get("version", 0))
            new_version = cur_version + 1
            self.backend.put_skill(scope, skill_id, proposal["content"], new_version,
                                   split_markdown(current).frontmatter.get("created", iso(now)),
                                   iso(now))
            self._append_history(scope, skill_id, new_version, "rollback",
                                 proposal["reason"], proposal["content_sha256"],
                                 proposal["content"], iso(now))
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": new_version}

        if action == ACTION_DELETE:
            current = self._current_canonical(scope, skill_id)
            if compute_sha256(current) != proposal["base_sha256"]:
                raise ServiceError("PROPOSAL_STALE", "skill changed since propose")
            # FR-001/FR-002 (C3/C4): recompute INSIDE the boundary — after base
            # check, before archive/write. D-14 fail-closed: unparseable stored
            # candidates count as potentially dependent on BOTH paths and are
            # named identically (never silently skipped). Zero writes on every
            # refusal (§7): no archive removal, no status churn.
            dependents, unparseable = self._dependents_blocking(scope, skill_id)
            blockers = dependents + [s for s in unparseable if s not in dependents]
            forced = proposal.get("forced") is True   # marker absence ⇒ not forced
            if blockers:
                if not forced:
                    raise ServiceError(
                        "DEPENDENCY_REQUIRED",
                        f"skill {skill_id!r} is required by skill(s) "
                        f"{', '.join(blockers)}; a skill must not be deleted "
                        f"while other skills depend on it. Remove the "
                        f"dependency first (update each dependent), or propose "
                        f"the delete with force: true after user consent.")
                # C4 coverage: every parsed dependent needs an already-applied
                # or live-pending companion from THIS propose flow; unparseable
                # candidates can never be covered — identical fail-closed.
                companions = proposal.get("companion_proposal_ids") or []
                uncovered = []
                for dep in dependents:
                    covered = False
                    for c in companions:
                        rec = self.backend.get_proposal(c)
                        if (rec is not None
                                and rec["action"] == ACTION_UPDATE
                                and rec["skill_id"] == dep
                                and rec["status"] in ("applied", "pending")):
                            covered = True
                            break
                    if not covered:
                        uncovered.append(dep)
                if uncovered or unparseable:
                    named = sorted(set(uncovered) | set(unparseable))
                    raise ServiceError(
                        "DEPENDENCY_REQUIRED",
                        f"forced delete of {skill_id!r} cannot proceed: "
                        f"dependent(s) without an applied or live-pending "
                        f"companion removal proposal, and/or unverifiable "
                        f"(unparseable) stored skill(s): {', '.join(named)}. "
                        f"Apply the companion updates first, re-propose with "
                        f"force: true after user consent, or repair/remove the "
                        f"unreadable skill(s).")
            key = proposal.get("_archive_key")
            if not key:
                stamp = now.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")
                key = f"{skill_id}__{stamp}"
            self.backend.archive_skill(scope, skill_id, key)
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": None}

        if action == ACTION_MOVE:
            target = proposal["target_scope"]
            if self.backend.get_skill(target, skill_id) is not None:
                raise ServiceError("PROPOSAL_STALE", f"{skill_id!r} exists in {target}")
            if self._cap_reached(target):
                raise ServiceError("CAP_REACHED", f"{target} cap reached")
            self._move_skill(scope, target, skill_id, proposal)
            return {"ok": True, "scope": target, "skill_id": skill_id,
                    "version": None}

        if action == ACTION_RESTORE:
            key = proposal.get("_archive_key")
            # D-05/T044: the single shared prepare step — all seven gates run HERE,
            # inside this serialization boundary and BEFORE any write of this action
            # (§7 zero-write discipline). HEAD's apply-time presence refusal
            # (PROPOSAL_STALE) is re-homed into its step 2 under the RESTORE_REJECTED
            # family code; propose-time staleness codes elsewhere are untouched (A8).
            # Capacity stays a pre-write gate AFTER integrity: for an archive that
            # prepare dooms, the actionable integrity fault outranks the cap note
            # (no artifact pins this co-occurrence ordering; both raise zero-write).
            prepared, restore_warnings = self._prepare_restore(scope, key)
            if self._cap_reached(scope):
                raise ServiceError("CAP_REACHED", f"{scope} cap reached")
            # T045/D-05: BOTH backends now write this single prepared payload — the very
            # bytes whose recorded digest step 4 verified against the archive read above,
            # with zero post-verification transformation between verification and write
            # (research R10: unification cannot weaken FR-015). The backend signature
            # carries `prepared` explicitly so no backend can re-fetch/re-parse the
            # archive for its written content (that would bypass this single prepare step);
            # local's restore additionally appends the minted-version history row there
            # (FR-014 parity gap closed at the write path, T042 arbiter).
            res = self.backend.restore_skill(scope, key, prepared)
            # backend wrote the payload, minted the new version and replayed/appended
            # its history+runs ledgers
            result = {"ok": True, "scope": scope, "skill_id": res["skill_id"],
                      "version": res["version"]}
            if restore_warnings:
                # A6 proceed-with-warning carrier (T044 decision): conditional
                # presence keeps HEAD's exact result shape on every clean restore —
                # the warning rides an observable output surface of THIS operation
                # (server._ok JSON-dumps the whole dict, so it also surfaces at the
                # tool boundary). Never a refusal source (§5 step 4).
                result["warnings"] = restore_warnings
            return result

        raise ServiceError("INVALID_ACTION", f"unknown action {action!r}")

    # --- write helpers --------------------------------------------------
    def _append_history(self, scope, skill_id, version, action, reason,
                        content_sha, content, ts):
        prev = None
        hist = self.backend.get_history(scope, skill_id)
        for h in hist:
            if h["version"] < version:
                prev = h
        self.backend.append_history(scope, skill_id, {
            "version": version, "ts": ts, "action": action, "reason": reason,
            "source": "agent", "session": "", "prev_sha256": prev["content_sha256"]
            if prev else "", "content_sha256": content_sha or "",
            "content": content or "",
        })

    def _write_audit(self, action, scope, skill_id, new_version, reason,
                     proposal_id, session, invalidated):
        self.backend.append_audit([{
            "ts": iso(utcnow()), "op": "apply", "action": action,
            "proposal_id": proposal_id, "scope": scope, "skill_id": skill_id,
            "new_version": new_version, "reason": reason, "session": session or "",
            "invalidated": invalidated,
        }])

    def _move_skill(self, scope, target, skill_id, proposal):
        # copy canonical content with rewritten scope frontmatter into target,
        # then remove from source.
        from .store.skill import split_markdown
        import yaml
        row = self.backend.get_skill(scope, skill_id)
        parsed = split_markdown(row.content)
        fm = dict(parsed.frontmatter)
        fm["scope"] = target
        new_fm = "---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True) + "---\n\n"
        body = parsed.body
        if not body.endswith("\n"):
            body += "\n"
        canonical = new_fm + body
        self.backend.put_skill(target, skill_id, canonical, row.version,
                               row.created, iso(utcnow()))
        # remove source skill files (local) — backend-agnostic via archive-less delete
        self._delete_active_skill(scope, skill_id)

    def _delete_active_skill(self, scope, skill_id):
        # Backend-agnostic removal so the service never reaches into a concrete
        # backend (FR-006 / SC-004 parity): LocalFS drops the directory, SQLite
        # deletes the scoped rows.
        self.backend.remove_skill(scope, skill_id)

    def _invalidate_siblings(self, pid, scope, skill_id) -> list[str]:
        invalidated = []
        for p in self.backend.list_proposals(scope):
            if (p["id"] != pid and p["status"] == "pending"
                    and p["skill_id"] == skill_id):
                self.backend.set_proposal_status(p["id"], "invalidated")
                invalidated.append(p["id"])
        return invalidated

    def _regenerate_index(self, scope: str) -> None:
        md = self.index_markdown()
        self.backend.materialize_index(scope, md)

    def _gc_best_effort(self) -> None:
        try:
            now = iso(utcnow())
            self.backend.gc_expired_proposals(self.config.proposal_keep_days, now)
            self.backend.gc_expired_archives(self.config.archive_keep_days, now)
            self.backend.gc_expired_audit(self.config.audit_keep_days, now)
        except Exception:
            pass  # best effort; must not fail the main operation

    def _apply_changed_uris(self, proposal_id: str, result: dict) -> list[str]:
        """FR-020: resource URIs affected by a successful apply, so the client
        can invalidate caches and re-read. Skill + index + proposal URIs."""
        uris = ["skills://index"]
        scope = result.get("scope")
        skill_id = result.get("skill_id")
        if scope and skill_id:
            uris.append(f"skills://skill/{scope}/{skill_id}")
        if proposal_id:
            uris.append(f"skills://proposal/{proposal_id}")
        return uris

    # --- discard / list / runs -----------------------------------------
    def discard(self, proposal_id: str, reason: str | None = None,
                session: str | None = None) -> dict:
        self._enforce_meta(reason=reason, session=session)
        proposal = self.backend.get_proposal(proposal_id)
        if proposal is None:
            raise ServiceError("PROPOSAL_NOT_FOUND", f"proposal {proposal_id!r}")
        if proposal["status"] != "pending":
            raise ServiceError("PROPOSAL_NOT_PENDING",
                               f"proposal is {proposal['status']}")
        self.backend.set_proposal_status(proposal_id, "discarded")
        self.backend.append_audit([{
            "ts": iso(utcnow()), "op": "discard", "action": None,
            "proposal_id": proposal_id, "scope": proposal["scope"],
            "skill_id": proposal["skill_id"], "new_version": None,
            "reason": reason or "", "session": session or "",
            "invalidated": [],
        }])
        return {"ok": True, "proposal_id": proposal_id, "status": "discarded"}

    def list_proposals(self, scope: str | None = None) -> list[dict]:
        now = utcnow()
        out = []
        for p in self.backend.list_proposals(scope):
            view = self._pending_view(p, now) if p["status"] == "pending" else {
                "id": p["id"], "action": p["action"], "scope": p["scope"],
                "skill_id": p["skill_id"], "created": p["created"],
                "expires": p["expires"], "status": p["status"],
                "reason": p["reason"],
            }
            out.append(view)
        return out

    def _pending_view(self, p: dict, now) -> dict:
        expired = now.isoformat() > p["expires"]
        return {
            "id": p["id"], "action": p["action"], "scope": p["scope"],
            "skill_id": p["skill_id"], "created": p["created"],
            "expires": p["expires"],
            "status": "expired" if expired else p["status"],
            "reason": p["reason"],
        }

    def _is_pending(self, p: dict, now) -> bool:
        if p.get("status") not in ("pending", "expired"):
            return False
        return now.isoformat() <= p.get("expires", "")

    def record_skill_run(self, scope: str, skill_id: str, outcome: str,
                         notes: str | None = None,
                         session: str | None = None) -> dict:
        self._require_scope(scope)
        self._enforce_meta(notes=notes, session=session)
        if self.backend.get_skill(scope, skill_id) is None:
            raise ServiceError("SKILL_NOT_FOUND", f"{scope}/{skill_id} not found")
        if outcome not in ("success", "failure", "partial"):
            raise ServiceError("VALIDATION_ERROR",
                               "outcome must be success|failure|partial")
        self.backend.append_run(scope, skill_id, {
            "ts": iso(utcnow()), "outcome": outcome, "notes": notes or "",
            "session": session or "",
        })
        stats = self.backend.get_run_stats(scope, skill_id)
        return {"ok": True, "stats": stats, "recent": self._recent_runs(scope, skill_id, 3)}

    def _recent_runs(self, scope, skill_id, n):
        # Backend-agnostic recent-runs accessor (FR-006 / SC-004 parity).
        return self.backend.get_recent_runs(scope, skill_id, n)

    def _run_evidence(self, scope: str, skill_id: str) -> dict:
        """FR-007 evidence assessment from recorded runs.

        A single one-off failure is **not** an update reason; repeated
        same-direction deviations (the same note appearing on ≥2 failures) are
        evidence the agent may act on. This is informational — it never decides
        the update, which stays with the reviewed two-phase flow.
        """
        stats = self.backend.get_run_stats(scope, skill_id)
        recent = self._recent_runs(scope, skill_id, 20)
        failures = [r for r in recent if r.get("outcome") == "failure"]
        note_counts: dict[str, int] = {}
        for r in failures:
            note = (r.get("notes") or "").strip().lower()
            if note:
                note_counts[note] = note_counts.get(note, 0) + 1
        repeated = any(count >= 2 for count in note_counts.values())
        total = stats.get("total", 0) or 0
        return {
            "total_runs": total,
            "success": stats.get("success", 0),
            "failure": stats.get("failure", 0),
            "partial": stats.get("partial", 0),
            "failure_rate": round(stats.get("failure", 0) / total, 3) if total else 0.0,
            "repeated_same_direction": repeated,
            "sample_notes": [r.get("notes", "") for r in failures[:3]],
        }

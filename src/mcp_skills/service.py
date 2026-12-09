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

ACTION_CREATE = "create"
ACTION_UPDATE = "update"
ACTION_ROLLBACK = "rollback"
ACTION_DELETE = "delete"
ACTION_MOVE = "move"
ACTION_RESTORE = "restore"


# Metadata size gate (boxer #2/#3): reason / notes / session are caller-controlled
# and, unlike the skill body (capped at 50 KB in store/skill.py), were unbounded.
# The audit trail is never pruned, so an uncapped field is a disk-exhaustion DoS.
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
        metadata was not, and the audit trail is never pruned, so an uncapped
        field is a disk-exhaustion DoS. Reject oversized values up front.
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
                results.append({
                    "scope": sc, "name": s["name"],
                    "description": s["description"],
                    "version": s["version"],
                    "tags": s.get("tags", []),
                    "runs": s["stats"],
                    "updated": s["updated"],
                    "uri": f"skills://skill/{sc}/{s['name']}",
                })
        return results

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
                              merge_warnings=mw)
        if not res.ok:
            raise ServiceError("VALIDATION_ERROR", "; ".join(res.errors))
        depends_on = None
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
            res = validate_update(slug=skill_id, parsed=parsed)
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
        canonical = self._canonical_from_agent(
            parsed, scope=scope, version=new_version,
            created=split_markdown(current).frontmatter.get("created", iso(now)),
            updated=iso(now))
        warnings = list(res.warnings)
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
        dependents = self._dependents_of(scope, skill_id)
        if not force and dependents:
            raise ServiceError(
                "DEPENDENCY_REQUIRED",
                f"skill {skill_id!r} is required by skill(s) "
                f"{', '.join(dependents)}; a skill must not be deleted while "
                f"other skills depend on it. The MCP must remind the user not "
                f"to delete it; to proceed, first update the dependent skill(s) "
                f"to remove the dependency, or pass force: true to force the "
                f"delete (the MCP will then also propose updates for the "
                f"dependent skill(s)).")
        # When the user insists (force), every dependent gets an update
        # proposal removing only the target from its depends_on; compute
        # them before writing the delete proposal so a failure leaves no
        # half-created proposal set.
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
        proposal = self._write_proposal(
            pid=pid, now=now, expires=expires, action=ACTION_DELETE, scope=scope,
            skill_id=skill_id, reason=reason, session=session,
            base_sha=compute_sha256(current), content_sha="", content=None,
            diff=unified_diff(current, ""), warnings=[],
            extra={"_archive_key": key})
        result = self._propose_result(proposal, [])
        if update_proposals:
            result["dependent_updates"] = [
                self._proposal_summary(u) for u in update_proposals]
        return result

    def _dependents_of(self, scope: str, target_id: str) -> list[str]:
        """Active skills in ``scope`` whose ``depends_on`` contains ``target_id``."""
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
        res = validate_update(slug=skill_id, parsed=new_parsed)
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
                # runs put_skill + append_history + append_audit in a single
                # BEGIN IMMEDIATE block, so concurrent writers serialize and the
                # audit can never be left missing when a later step fails. The
                # default backend is a no-op here — local already serializes via
                # the per-skill flock above and writes each file atomically.
                with self.backend.transaction():
                    invalidated = self._invalidate_siblings(
                        proposal_id, scope, skill_id)
                    result = self._do_apply(proposal, now, session, invalidated)
                    # data-model.md state machine: apply -> applied. Mark this
                    # proposal terminal and record when it was applied
                    # (previously left as "pending", which also broke proposal GC).
                    self.backend.set_proposal_status(
                        proposal_id, "applied", applied_at=now.isoformat())
            self._regenerate_index(scope)
        self._gc_best_effort()
        # FR-020: which resources changed so the client can invalidate caches.
        result["changed_uris"] = self._apply_changed_uris(proposal_id, result)
        return result

    def _do_apply(self, proposal, now, session, invalidated) -> dict:
        action = proposal["action"]
        scope = proposal["scope"]
        skill_id = proposal["skill_id"]

        if action == ACTION_CREATE:
            if self.backend.get_skill(scope, skill_id) is not None:
                raise ServiceError("PROPOSAL_STALE", f"{skill_id!r} exists")
            if self._cap_reached(scope):
                raise ServiceError("CAP_REACHED", f"{scope} cap reached")
            self.backend.put_skill(scope, skill_id, proposal["content"], 1,
                                   iso(now), iso(now))
            self._append_history(scope, skill_id, 1, "create", proposal["reason"],
                                 proposal["content_sha256"], proposal["content"],
                                 iso(now))
            self._write_audit("create", scope, skill_id, 1, proposal["reason"],
                              proposal["id"], session, invalidated)
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": 1, "invalidated": invalidated}

        if action == ACTION_UPDATE:
            current = self._current_canonical(scope, skill_id)
            if compute_sha256(current) != proposal["base_sha256"]:
                raise ServiceError("PROPOSAL_STALE", "skill changed since propose")
            cur_version = int(split_markdown(current).frontmatter.get("version", 0))
            new_version = cur_version + 1
            self.backend.put_skill(scope, skill_id, proposal["content"], new_version,
                                   split_markdown(current).frontmatter.get("created", iso(now)),
                                   iso(now))
            self._append_history(scope, skill_id, new_version, "update",
                                 proposal["reason"], proposal["content_sha256"],
                                 proposal["content"], iso(now))
            self._write_audit("update", scope, skill_id, new_version,
                              proposal["reason"], proposal["id"], session, invalidated)
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": new_version, "invalidated": invalidated}

        if action == ACTION_ROLLBACK:
            current = self._current_canonical(scope, skill_id)
            if compute_sha256(current) != proposal["base_sha256"]:
                raise ServiceError("PROPOSAL_STALE", "skill changed since propose")
            cur_version = int(split_markdown(current).frontmatter.get("version", 0))
            new_version = cur_version + 1
            self.backend.put_skill(scope, skill_id, proposal["content"], new_version,
                                   split_markdown(current).frontmatter.get("created", iso(now)),
                                   iso(now))
            self._append_history(scope, skill_id, new_version, "rollback",
                                 proposal["reason"], proposal["content_sha256"],
                                 proposal["content"], iso(now))
            self._write_audit("rollback", scope, skill_id, new_version,
                              proposal["reason"], proposal["id"], session, invalidated)
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": new_version, "invalidated": invalidated}

        if action == ACTION_DELETE:
            current = self._current_canonical(scope, skill_id)
            if compute_sha256(current) != proposal["base_sha256"]:
                raise ServiceError("PROPOSAL_STALE", "skill changed since propose")
            key = proposal.get("_archive_key")
            if not key:
                stamp = now.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")
                key = f"{skill_id}__{stamp}"
            self.backend.archive_skill(scope, skill_id, key)
            self._write_audit("delete", scope, skill_id, None,
                              proposal["reason"], proposal["id"], session, invalidated)
            return {"ok": True, "scope": scope, "skill_id": skill_id,
                    "version": None, "invalidated": invalidated}

        if action == ACTION_MOVE:
            target = proposal["target_scope"]
            if self.backend.get_skill(target, skill_id) is not None:
                raise ServiceError("PROPOSAL_STALE", f"{skill_id!r} exists in {target}")
            if self._cap_reached(target):
                raise ServiceError("CAP_REACHED", f"{target} cap reached")
            self._move_skill(scope, target, skill_id, proposal)
            self._write_audit("move", scope, skill_id, None,
                              proposal["reason"], proposal["id"], session, invalidated)
            return {"ok": True, "scope": target, "skill_id": skill_id,
                    "version": None, "invalidated": invalidated}

        if action == ACTION_RESTORE:
            if self.backend.get_skill(scope, skill_id) is not None:
                raise ServiceError("PROPOSAL_STALE", f"{skill_id!r} exists")
            if self._cap_reached(scope):
                raise ServiceError("CAP_REACHED", f"{scope} cap reached")
            key = proposal.get("_archive_key")
            res = self.backend.restore_skill(scope, key)
            # backend already minted the version and rebuilt history/runs
            self._write_audit("restore", scope, skill_id, res["version"],
                              proposal["reason"], proposal["id"], session, invalidated)
            return {"ok": True, "scope": scope, "skill_id": res["skill_id"],
                    "version": res["version"], "invalidated": invalidated}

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

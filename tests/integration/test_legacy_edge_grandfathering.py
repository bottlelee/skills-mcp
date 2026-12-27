"""T011 — FR-023 preservation full sequence (SC-012 / US1-s6), both backends.

The whole grandfathering machinery in one seeded flow:

 1. seed a stored base carrying ``depends_on:[ghost]`` (pre-feature legacy
    dangling edge, out-of-band simulated — FR-023's reason for existing);
 2. propose an update preserving the entry ⇒ succeeds with a NON-BLOCKING
    warning listing ``ghost``, shown with the diff;
 3. apply passes via the stored-base exemption (§1-C2 / §2) and the skill
    remains functional/readable afterwards;
 4. the named machine-readable surface — ``search_skills`` per-skill field
    ``unresolved_legacy_dependencies`` (contracts/dependency-validation.md §6,
    frozen #4/#13 canonical name) — exposes the surviving edge; key present
    iff non-empty (conditional-presence rule);
 5. quickstart §3 step 5: adding a NEW unresolvable entry alongside ``ghost``
    is refused (absolutism holds while legacy edges survive).

Dual-backend NFR-004 equivalence throughout (service-layer computation ⇒ the
surface is identical by construction; asserted anyway per fixture).
"""
from __future__ import annotations

import pytest

from mcp_skills.service import ServiceError
from tests._dep_seed import legacy_base_content, store_raw_skill
from tests.helpers import build_skill_content, valid_skill_body


def _seed_fresh(service, scope: str, slug: str):
    content = build_skill_content(
        slug, f"description of {slug}", [], valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason=f"seed {slug}")
    assert p["ok"], p
    res = service.apply(p["proposal_id"], session="seed")
    assert res["ok"], res


# --- the full SC-012 sequence ----------------------------------------------

def test_legacy_edge_preservation_full_sequence(backend):
    config, service, kind = backend
    stored_base = legacy_base_content("global", "legacy-skill", ["ghost"])
    store_raw_skill(service, kind, "global", "legacy-skill", stored_base)

    # --- step 2: byte-preserving update proposes with the warning obligation.
    content = build_skill_content(
        "legacy-skill", "description maintained by user", [],
        valid_skill_body(), scope="global", depends_on=["ghost"])
    p = service.propose(action="update", scope="global",
                        skill_id="legacy-skill", content=content,
                        reason="regular maintenance touching description")
    assert p["ok"], (
        f"byte-preserving update carrying only exempt legacy entries was "
        f"refused: {p!r}")
    warnings = p.get("warnings") or []
    # EACH unresolved legacy id listed under existing warning semantics.
    ghost_warnings = [w for w in warnings if "ghost" in str(w)]
    assert ghost_warnings, (
        f"no non-blocking warning listing 'ghost' among {warnings!r}")
    # shown with the diff (existing warning UX: proposal carries both)
    assert p.get("diff"), "proposal must carry the diff alongside warnings"

    # --- step 3: apply passes via exemption; skill remains functional.
    res = service.apply(p["proposal_id"], session="t")
    assert res["ok"], res
    current = service._read_skill("global", "legacy-skill")
    assert current is not None, "skill vanished through the exempted apply"
    from mcp_skills.store.skill import extract_depends_on, split_markdown
    deps = extract_depends_on(split_markdown(current))
    assert deps == ["ghost"], f"exempted edge was dropped or altered: {deps!r}"

    # --- step 4: the named surface exposes the surviving edge.
    results = service.search_skills(scope="global")
    rec = next(r for r in results if r["name"] == "legacy-skill")
    assert "unresolved_legacy_dependencies" in rec, (
        f"surface field absent on legacy-bearing skill: {rec!r}")
    assert rec["unresolved_legacy_dependencies"] == ["ghost"]

    # conditional-presence rule: a clean sibling carries NO key at all.
    _seed_fresh(service, "global", "clean-sibling")
    results2 = service.search_skills(scope="global")
    rec_clean = next(r for r in results2 if r["name"] == "clean-sibling")
    assert "unresolved_legacy_dependencies" not in rec_clean, (
        f"surface key must be absent when empty: {rec_clean!r}")

    # --- step 5: absolutism — a NEW unresolvable entry is refused even while
    # the legacy edge survives.
    with pytest.raises(ServiceError) as ei:
        bad = build_skill_content(
            "legacy-skill", "description v2", [], valid_skill_body(),
            scope="global", depends_on=["ghost", "brand-new-ghost"])
        service.propose(action="update", scope="global",
                        skill_id="legacy-skill", content=bad,
                        reason="smuggle a fresh dangling edge")
    assert ei.value.code == "VALIDATION_ERROR"
    assert "brand-new-ghost" in ei.value.message


# --- warning obligation: EACH id listed ------------------------------------

def test_warning_lists_each_unresolved_legacy_id(backend):
    config, service, kind = backend
    stored_base = legacy_base_content("global", "multi-legacy",
                                      ["ghost-a", "ghost-b"])
    store_raw_skill(service, kind, "global", "multi-legacy", stored_base)

    content = build_skill_content(
        "multi-legacy", "d maintained", [], valid_skill_body(),
        scope="global", depends_on=["ghost-a", "ghost-b"])
    p = service.propose(action="update", scope="global",
                        skill_id="multi-legacy", content=content,
                        reason="preserve two legacy edges")
    assert p["ok"], p
    warnings_text = " ".join(str(w) for w in (p.get("warnings") or []))
    assert "ghost-a" in warnings_text and "ghost-b" in warnings_text, (
        f"warning must list EACH unresolved id: {warnings_text!r}")


# --- surface boundary pin (§6): parse-failed skills contribute nothing ------

def test_surface_lists_extractable_ids_only(backend):
    """The §6 boundary pin: a stored skill whose content fails the strict parse
    probe contributes NO surface entry (it is named by delete-side refusals,
    never surfaced as an edge — T020 documents this split)."""
    from tests._dep_seed import corrupt_fm_content
    config, service, kind = backend
    bad = corrupt_fm_content("corrupt-one", raw_dep_line="depends_on: [ghost-x]")
    store_raw_skill(service, kind, "global", "corrupt-one", bad)

    results = service.search_skills(scope="global")
    for rec in results:
        assert "unresolved_legacy_dependencies" not in rec or \
            "ghost-x" not in rec.get("unresolved_legacy_dependencies", []), (
            f"parse-failed skill leaked into the surface: {rec!r}")


# --- legacy base survives a full functional read cycle ----------------------

def test_legacy_skill_remains_functional_after_apply(backend):
    """US1-s6 tail: post-apply the skill is readable through every public read
    surface (read/index/search) — 'functional' in this store's terms."""
    config, service, kind = backend
    stored_base = legacy_base_content("global", "keep-working", ["ghost"])
    store_raw_skill(service, kind, "global", "keep-working", stored_base)

    content = build_skill_content(
        "keep-working", "d v2", [], valid_skill_body(), scope="global",
        depends_on=["ghost"])
    p = service.propose(action="update", scope="global",
                        skill_id="keep-working", content=content,
                        reason="maintain")
    assert p["ok"], p
    assert service.apply(p["proposal_id"], session="t")["ok"]

    # every public read surface agrees the skill exists and reads.
    assert service._read_skill("global", "keep-working") is not None
    ids = service.backend.list_skill_ids("global")
    assert "keep-working" in ids
    hist = service._history("global", "keep-working")
    assert hist, "functional skill must carry history rows post-apply"
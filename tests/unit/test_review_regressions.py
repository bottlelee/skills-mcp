"""Regression tests for the adversarial-review fixes (T-3 / T-6 / T-8 / T-10).

Covers the defects found by re-running the boxer review on the repo:

* local ``create_proposal`` must reject a traversal proposal id (T-3);
* a torn JSON line in ``runs.jsonl`` must not crash the delete/restore flow
  (T-6), and a corrupt proposal file must not crash ``list_proposals`` /
  ``gc_expired_proposals`` (T-6);
* ``set_proposal_status`` must bind parameters correctly for whitelisted and
  non-whitelisted extras (T-10);
* the index ``## cap pressure`` section must match design.md §3.7 (per-scope
  header, ``runs ok/total``, cell escaping);
* ``record_skill_run`` must validate the scope (ServiceError, not KeyError).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from mcp_skills.service import ServiceError, SkillsService
from mcp_skills.store import make_backend
from mcp_skills.store.index import generate_index
from mcp_skills.store.skill import split_markdown

from tests.helpers import build_skill_content, make_config, valid_skill_body


def _build(monkeypatch, tmp_path_factory, kind="local", **overrides):
    config = make_config(monkeypatch, tmp_path_factory, kind=kind, **overrides)
    return SkillsService(config, make_backend(config)), config


def _seed(service, scope, slug, description="d", tags=None):
    content = build_skill_content(
        slug, description, tags or [], valid_skill_body(), scope=scope)
    p = service.propose(action="create", scope=scope, skill_id=slug,
                        content=content, reason="seed")
    assert p["ok"], p
    return service.apply(p["proposal_id"], session="seed")


# --- T-3: create_proposal traversal id ------------------------------------

def test_local_create_proposal_rejects_traversal_id(monkeypatch, tmp_path_factory):
    config = make_config(monkeypatch, tmp_path_factory, kind="local")
    backend = make_backend(config)
    with pytest.raises(ValueError):
        backend.create_proposal(
            {"id": "../evil", "status": "pending", "scope": "global"})
    # nothing may be written outside <home>/proposals
    assert not (config.home / "evil.json").exists()
    assert not (config.home.parent / "evil.json").exists()


# --- T-6: torn runs.jsonl / corrupt proposal files ----------------------

def test_local_delete_with_torn_runs_line(monkeypatch, tmp_path_factory):
    service, config = _build(monkeypatch, tmp_path_factory, kind="local")
    _seed(service, "global", "svc")
    service.record_skill_run("global", "svc", "success", notes="n")
    runs = config.home / "skills" / "svc" / "runs.jsonl"
    with open(runs, "a", encoding="utf-8") as f:
        f.write('{"torn": tru\n')
    d = service.propose(action="delete", scope="global", skill_id="svc",
                        reason="del")
    assert d["ok"], d
    res = service.apply(d["proposal_id"])
    assert res["ok"], res


def test_local_corrupt_proposal_file_is_skipped(monkeypatch, tmp_path_factory):
    config = make_config(monkeypatch, tmp_path_factory, kind="local")
    backend = make_backend(config)
    pdir = config.home / "proposals"
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "junk.json").write_text("{not json", encoding="utf-8")
    assert backend.list_proposals() == []
    assert backend.get_proposal("junk") is None
    # GC must not crash on the corrupt file either.
    removed = backend.gc_expired_proposals(14, "2026-12-05T00:00:00+00:00")
    assert removed == 0


# --- T-10: set_proposal_status parameter binding ---------------------------

def test_set_proposal_status_extra_binding(backend):
    config, service, kind = backend
    content = build_skill_content("svc", "d", [], valid_skill_body(), scope="global")
    p = service.propose(action="create", scope="global", skill_id="svc",
                        content=content, reason="r")
    assert p["ok"], p
    pid = p["proposal_id"]
    # whitelisted extra (applied_at) must bind correctly
    service.backend.set_proposal_status(
        pid, "applied", applied_at="2026-01-01T00:00:00+00:00")
    stored = service.backend.get_proposal(pid)
    assert stored is not None
    assert stored["status"] == "applied"
    assert stored["applied_at"] == "2026-01-01T00:00:00+00:00"
    # non-whitelisted extra must not shift the parameter binding (used to
    # raise ProgrammingError: "Incorrect number of bindings")
    service.backend.set_proposal_status(pid, "discarded", bogus="x")
    stored = service.backend.get_proposal(pid)
    assert stored is not None
    assert stored["bogus"] == "x"
    assert stored["status"] == "discarded"


# --- split_markdown tolerates a non-mapping frontmatter ------------------

def test_split_markdown_non_mapping_frontmatter_is_ignored():
    text = "---\n- a\n- b\n---\n\n## 適用場景\nx\n"
    parsed = split_markdown(text)
    assert parsed.frontmatter == {}


def test_local_restore_with_corrupt_meta_json(monkeypatch, tmp_path_factory):
    """A torn ``_meta.json`` in an archive must not crash the restore."""
    service, config = _build(monkeypatch, tmp_path_factory, kind="local")
    _seed(service, "global", "svc")
    d = service.propose(action="delete", scope="global", skill_id="svc",
                        reason="del")
    assert d["ok"], d
    service.apply(d["proposal_id"])
    # find the archive dir and corrupt its _meta.json
    archives = sorted((config.home / "archive").glob("*/_meta.json"))
    assert archives, "expected an archive"
    archives[0].write_text("{not json", encoding="utf-8")
    r = service.propose(action="restore", scope="global", skill_id="svc",
                        reason="res")
    assert r["ok"], r
    res = service.apply(r["proposal_id"])
    assert res["ok"], res


# --- index cap pressure format (design.md §3.7) ---------------------------

def _fake_scope_skill(name, stats, created="2026-01-01T00:00:00+00:00"):
    return {
        "name": name,
        "description": "d",
        "version": 1,
        "tags": [],
        "stats": stats,
        "updated": created,
        "created": created,
    }


def test_index_cap_pressure_matches_design_format(monkeypatch, tmp_path_factory):
    config = make_config(monkeypatch, tmp_path_factory, kind="local",
                         MCP_SKILLS_MAX_SKILLS_PER_SCOPE=2)
    config = replace(config, max_skills_per_scope=2)
    now_iso = "2026-12-05T00:00:00+00:00"
    scopes = {"global": [
        _fake_scope_skill("svc-a", {"total": 0, "success": 0, "partial": 0,
                                     "failure": 0, "last_run": None}),
        _fake_scope_skill("svc-b", {"total": 3, "success": 1, "partial": 0,
                                     "failure": 2,
                                     "last_run": "2026-12-04T00:00:00+00:00"}),
    ]}
    scopes["global"][0]["updated"] = "2026-01-01T00:00:00+00:00\n| INJECT | row |"
    md = generate_index(config=config, scopes=scopes, pending_proposals=[],
                        now_iso=now_iso)
    # the updated cell must not be able to inject a table row
    assert "\\| INJECT \\| row \\|" in md
    assert "| INJECT | row |" not in md
    assert "## cap pressure（僅當任一 enabled scope ≥90% cap 時出現，§3.10）" in md
    assert "- global 2/2 (≥90%)" in md
    assert "  - `svc-a` — never_run · runs 0/0 · created 2026-01-01T00:00:00+00:00" in md
    assert "  - `svc-b` — failing · runs 1/3 · created 2026-01-01T00:00:00+00:00" in md


# --- record_skill_run scope validation ------------------------------------

def test_record_skill_run_invalid_scope_raises_service_error(backend):
    config, service, kind = backend
    with pytest.raises(ServiceError) as ei:
        service.record_skill_run("nope", "svc", "success")
    assert ei.value.code == "INVALID_SCOPE"


# --- T005: cell-escaping injection payloads across BOTH formatters ---------
# (NFR-002 matrix row 'index/history cell escaping' — verdict *Partial* at plan
# time: only the index cap-pressure surface was asserted end-to-end above; this
# guard covers both ``store/index._cell`` AND ``server._md_cell`` directly with
# containment-breaking payloads, incl. the exact ``x\n| INJECTION | row |``.)

from mcp_skills.store.index import _cell as _index_cell          # noqa: E402
from mcp_skills.server import _md_cell                            # noqa: E402

_CELL_PAYLOADS = [
    "x\n| INJECTION | row |",   # the task-mandated payload (newline + pipes)
    "a|b|c",                    # bare pipe column-break attempt
    "\r\nrow two\rthree",       # CR/LF row-injection variants
    "| leading and trailing |",
]


@pytest.mark.parametrize("formatter_name,formatter", [
    ("store/index._cell", _index_cell),
    ("server._md_cell", _md_cell),
])
@pytest.mark.parametrize("payload", _CELL_PAYLOADS)
def test_cell_escape_containment_both_formatters(formatter_name, formatter,
                                                 payload):
    """Both table-cell formatters neutralise pipes and newlines.

    Weakening either escape (dropping the ``\\|`` replace or a newline squeeze)
    turns this parameterized guard red on both backends' rendering surfaces.
    """
    out = formatter(payload)
    # Newline containment: no row break can survive in either direction.
    assert "\n" not in out, f"{formatter_name} leaked a LF: {out!r}"
    assert "\r" not in out, f"{formatter_name} leaked a CR: {out!r}"
    if "|" in payload:
        # Every original pipe MUST be backslash-escaped; after collapsing the
        # escaped sequences no structural pipe may remain.
        assert "\\|" in out, f"{formatter_name} did not escape pipes: {out!r}"
        assert out.replace("\\|", "\x00").count("|") == 0, (
            f"{formatter_name} left an unescaped pipe: {out!r}")
    # The exact injection payload can never re-materialise as a table row.
    assert "| INJECTION | row |" not in out

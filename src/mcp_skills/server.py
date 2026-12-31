"""FastMCP server assembly: instructions, resources, tools (design §4)."""
from __future__ import annotations

import inspect
import json
import logging
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import CallToolResult, TextContent

from .config import Config, load_config
from .service import ServiceError, SkillsService
from .store import make_backend
from .workflow import WorkflowService

HERE = Path(__file__).parent
TEMPLATE_PATH = HERE.parent / "templates" / "skill.md"

# FR-022/D-09 (§2.2 containment): diagnostics for unexpected internal failures go to
# this log stream ONLY — never into any caller-visible field, and (Constitution III)
# never into the append-only jsonl ledgers either. Default propagation reaches the
# application's root logging configuration; nothing in this package disables it.
_LOGGER = logging.getLogger(__name__)

INSTRUCTIONS = """本服務是 agent 的可復用技能（SOP）庫，分兩個 scope：`global`（跨專案通用）與 `project`（僅當前專案）。

**讀取（任務開始時）**
1. 先讀 `skills://index`（輕量清單：名稱 / 一句話描述 / 標籤 / 執行統計）。不要一次讀取所有 skill 全文。
2. 任務與某 skill 的 description 或 tags 匹配時，讀 `skills://skill/<scope>/<name>` 取得全文，按其步驟執行；需要時再讀 `.../history`、`.../version/<n>`。

**覆盤（每次依 skill 完成任務後，必做）**
1. 調用 `record_skill_run` 記錄：outcome = `success` | `failure` | `partial`；notes 寫出與 skill 步驟的偏離。
2. 然後三選一：none / update / create（見完整決策策略）。create 時留意 propose 回傳的 `merge_candidates`，有 duplicate/subcase 時優先 update 既有 skill 或提合併建議。
3. 防污染：不把環境特有信息寫入 skill；更新用最小 diff。

**附件腳本（數據處理類 skill）**：腳本與 SOP 同版本、內嵌於正文 `## 附件腳本` 節；run-specific 輸入走 argv、中段腳本只認 `$WORKDIR`；腳本同 SOP 走兩段式 propose/apply + 密鑰掃描、server 不代執行。

**依賴（skill 依賴）**：skill 可用 frontmatter `depends_on: [id, …]` 宣告需要其他 skill。刪除仍被依賴的 skill 時（`propose(action=delete)`），MCP 會以 `DEPENDENCY_REQUIRED` 提醒用戶不刪除（列出依賴者）；用戶強制時（`force: true`），MCP 會一併為每個依賴該 skill 的 skill 產生「移除該依賴」的 update proposal（兩段式，需用戶同意）。

**寫入（強制流程）**
- create / update / rollback / delete / move 一律：`propose_skill_change` → 把 diff 完整展示給用戶 → 同意 → `apply_skill_change`。
- 未經用戶同意不得 apply；不得繞過 propose 直接修改 skills 目錄。
- 提案有 TTL（默認 24h）；skill 在提案後被修改時舊提案自動失效。

**容量與淘汰**：每 scope 最多 50 active skill；撞頂回傳 `CAP_REACHED` + `eviction_candidates`（證據非判決）；淘汰走兩段式歸檔（可 restore），server 絕不自動歸檔。

**scope 選擇**：僅當前專案 → `project`；跨專案通用 → `global`。"""


# --- tool result shaping (design B6: single JSON TextContent; isError on fail) ---
def _text(content: str, *, is_error: bool = False) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=content)],
        isError=is_error,
    )


def _ok(data: dict[str, Any]) -> CallToolResult:
    return _text(json.dumps(data, ensure_ascii=False, indent=2), is_error=False)


def _fail(code: str, message: str) -> CallToolResult:
    return _text(
        json.dumps({"ok": False, "error": code, "message": message},
                   ensure_ascii=False, indent=2),
        is_error=True,
    )


def _md_cell(value) -> str:
    """Escape a value for one markdown table cell (same rules as the index).

    A ``|`` would open a new column and a newline would inject an extra row;
    stored skill data (reason, session, …) is caller-controlled.
    """
    return (
        str(value)
        .replace("|", "\\|")
        .replace("\r\n", " ")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _wrap(fn):
    """Wrap a service fn so ServiceError -> JSON + isError, else JSON + ok.

    FR-022/D-09 (§2.2 containment): the BLANKET branch (unexpected exceptions only)
    keeps diagnostics server-side — full traceback via :meth:`logging.Logger.exception`
    on this module's logger — and returns a genericized envelope carrying at most the
    exception-type token plus fixed suppressed-details wording (code string stays
    ``INTERNAL_ERROR``, A8). Typed paths are untouched: ServiceError subclasses map
    through :func:`_fail` with their own codes/wordings exactly as before, and T055's
    boundary refusals ride the same typed helper — containment applies ONLY where an
    unexpected exception would otherwise escape to callers.
    """
    def wrapper(*args, **kwargs):
        try:
            return _ok(fn(*args, **kwargs))
        except ServiceError as e:
            return _fail(e.code, e.message)
        except Exception as e:  # noqa: BLE001 — FR-022/D-09 blanket containment below
            _LOGGER.exception("unhandled internal error in tool %r",
                              getattr(fn, "__name__", "?"))
            return _fail(
                "INTERNAL_ERROR",
                f"{type(e).__name__} (internal details suppressed; see server logs)",
            )
    wrapper.__name__ = getattr(fn, "__name__", "tool")
    wrapper.__doc__ = getattr(fn, "__doc__", None)
    return wrapper


# FR-021/D-10 (contracts/error-and-config-contracts.md §2.1): wire-level "argument
# omitted" marker for tool parameters declared required via the ``...`` sentinel in
# ``param_spec``. FastMCP's pydantic argument model fills a default for every
# omitted field before the wrapper runs, so an omission would otherwise arrive
# indistinguishable from an explicit null — yet §2.1 pins two distinct wordings.
# This unique NUL-bearing string stands in for "not provided" through the SDK's
# validate/fill pipeline: it is JSON-serializable (safe inside the advertised
# inputSchema ``default``), can never be produced by a legitimate client argument,
# and — decisively — never reaches service logic: :func:`_boundary_refusal` below
# refuses on it exactly as it refuses on a truly absent key. A caller that
# deliberately transmits this exact NUL string is misclassified as "omitted"
# (still a §2.1-family refusal; zero state impact) — accepted, documented edge.
_OMITTED_ARG = "\x00mcp-skills:required-param-omitted\x00"


def _boundary_refusal(kwargs: dict[str, Any], defaults: dict) -> CallToolResult | None:
    """FR-021/D-10 §2.1 envelope for the first sentinel-declared param missing/null.

    ``defaults`` is a tool's ``param_spec`` default mapping; every parameter whose
    declared default is the ``...`` sentinel is boundary-enforced here, BEFORE any
    service logic runs (FR-021: sentinels never reach propose/apply):

    * arrived MISSING — key absent (unit-level direct call) or still carrying
      :data:`_OMITTED_ARG` (wire-level default-fill of an omitted field) ⇒
      ``"required parameter '<name>' was not provided"``;
    * arrived as explicit JSON null ⇒ ``"parameter '<name>' must not be null"``.

    Returns the ``VALIDATION_ERROR`` :func:`_fail` envelope, or ``None`` when every
    boundary constraint holds (the caller then proceeds into service logic). Both
    cases share one code class per §2.1; wording is contract-verbatim and names the
    exact offending parameter; iteration order = param_spec declaration order.
    """
    for k, default in defaults.items():
        if default is not ...:  # only `...`-declared params are boundary-enforced
            continue
        value = kwargs.get(k)
        if k not in kwargs or value == _OMITTED_ARG:
            return _fail("VALIDATION_ERROR",
                         f"required parameter '{k}' was not provided")
        if value is None:
            return _fail("VALIDATION_ERROR",
                         f"parameter '{k}' must not be null")
    return None


def _tool_signature(param_spec: dict, *, with_context: bool = False) -> inspect.Signature:
    """Build a dynamic tool wrapper's FastMCP-visible signature from ``param_spec``.

    ``param_spec`` is the single source of truth for the boundary (the frozen T054
    matrix derives its required-param set from exactly these specs), so both
    registration families pin signatures built here instead of deriving the sync
    family's from the service method — whose own declarations can disagree with
    ``param_spec`` (at base HEAD e.g. ``propose``'s ``reason: str | None = None``
    vs spec ``(str, ...)``; unifying removes that leak path at its root).

    FR-021/D-10 wire relaxation (disclosed mechanism): a parameter declared
    required via the ``...`` sentinel is pinned as an OPTIONAL pydantic field —
    annotation widened to ``T | None``, default replaced by :data:`_OMITTED_ARG` —
    so missing / explicit-null arguments pass through the SDK's argument model and
    reach :func:`_boundary_refusal` at the wrapper (which returns the §2.1
    VALIDATION_ERROR) instead of being intercepted first by pydantic with raw
    "…validation error…Field required" text. Supplied values still validate against
    their declared type; optional parameters keep their declared annotations and
    defaults verbatim, so fully-valid calls arrive byte-identically at the service
    boundary as before T055. The advertised inputSchema therefore marks sentinel
    params non-required with a marker default — the schema relaxation T054's
    drift-guard adjudication anticipated ("T055 will necessarily relax the wire
    schema for nulls to pass through"). No frozen surface pins tool-schema
    required-ness/types (verified: only tool NAMES are asserted over the wire).
    """
    sig_params = []
    if with_context:
        sig_params.append(inspect.Parameter(
            "context", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=Context))
    for k, (t, default) in param_spec.items():
        if default is ...:
            sig_params.append(inspect.Parameter(
                k, inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=t | None, default=_OMITTED_ARG))
        else:
            sig_params.append(inspect.Parameter(
                k, inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=t, default=default))
    return inspect.Signature(sig_params)


def _register_tool(server: FastMCP, name: str, fn, description: str,
                   param_spec: dict) -> None:
    """Register a tool whose signature derives from ``param_spec``.

    ``param_spec`` maps param name -> (type, default). A dynamic function is
    built and registered; the wrapped version guarantees the JSON isError shape.
    FR-021/D-10: every ``...`` sentinel-declared parameter arriving MISSING or as
    explicit null is refused at this boundary — before service logic runs — with a
    named-parameter §2.1 VALIDATION_ERROR (two distinct wordings, one code class).
    """
    defaults = {k: v[1] for k, v in param_spec.items()}
    types_ = {k: v[0] for k, v in param_spec.items()}
    wrapped = _wrap(fn)

    def dynamic(**kwargs):
        refusal = _boundary_refusal(kwargs, defaults)  # FR-021 boundary: BEFORE service logic
        if refusal is not None:
            return refusal
        kwargs = {k: v for k, v in kwargs.items() if k in types_}
        for k in types_:
            if defaults[k] is ...:
                continue  # sentinel param: present + non-null already guaranteed by the boundary check
            if k not in kwargs or kwargs[k] is None:
                kwargs[k] = defaults.get(k)  # declared default (None/False) — unchanged from pre-T055
        return wrapped(**kwargs)

    dynamic.__name__ = name
    dynamic.__doc__ = description
    # FastMCP builds its argument-validation model from ``inspect.signature``.
    # Pin the boundary signature derived from param_spec (see _tool_signature);
    # without a pinned signature the wire schema collapses to a single required
    # ``kwargs: dict`` field and every tool call fails validation over the transport.
    dynamic.__signature__ = _tool_signature(param_spec)
    server.add_tool(dynamic, name=name, description=description,
                    structured_output=False)


async def _notify_resources(context: Context, result: CallToolResult) -> None:
    """FR-020 (design §4.3 / contracts/mcp-tools.md:87): after a successful
    write, emit ``notifications/resources/updated`` for the affected resource
    URIs (skill / index / proposal) so clients can invalidate caches.

    Best effort and synchronous-hiding: the underlying
    ``ServerSession.send_resource_updated`` is async, but FastMCP runs the tool
    body on the event loop, so this awaits it. If there is no live request
    context (e.g. a direct unit call) or a transport cannot deliver the
    notification, this silently no-ops — a notification must never turn a
    successful write into a failure.
    """
    try:
        uris = json.loads(result.content[0].text).get("changed_uris")
    except (ValueError, IndexError, AttributeError):
        return
    if not uris:
        return
    try:
        session = context.request_context.session
    except (ValueError, AttributeError):
        return  # not inside a request — nothing to notify
    for uri in uris:
        try:
            await session.send_resource_updated(uri)
        except Exception:  # noqa: BLE001
            pass  # best effort; unsubscribed clients ignore


def _register_write_tool(server: FastMCP, name: str, fn, description: str,
                         param_spec: dict) -> None:
    """Register a write tool that emits FR-020 resource-updated notifications.

    Like :func:`_register_tool` but the wrapper is async and declares a
    ``context: Context`` parameter (FastMCP injects the live request context and
    ``find_context_parameter`` detects the annotation). After the wrapped
    service call succeeds, the changed resource URIs are notified.
    FR-021/D-10 boundary validation applies exactly as in :func:`_register_tool`:
    a MISSING / explicit-null ``...`` sentinel-declared parameter is refused with
    the §2.1 VALIDATION_ERROR before the service call AND before any resource
    notification (a refused write changes nothing, so there is nothing to notify).
    """
    defaults = {k: v[1] for k, v in param_spec.items()}
    types_ = {k: v[0] for k, v in param_spec.items()}
    wrapped = _wrap(fn)

    async def dynamic(context: Context, **kwargs):
        refusal = _boundary_refusal(kwargs, defaults)  # FR-021 boundary: BEFORE service logic + notifications
        if refusal is not None:
            return refusal
        kwargs = {k: v for k, v in kwargs.items() if k in types_}
        for k in types_:
            if defaults[k] is ...:
                continue  # sentinel param: present + non-null already guaranteed by the boundary check
            if k not in kwargs or kwargs[k] is None:
                kwargs[k] = defaults.get(k)  # declared default (None/False) — unchanged from pre-T055
        result = wrapped(**kwargs)
        if getattr(result, "isError", False):
            return result
        await _notify_resources(context, result)
        return result

    dynamic.__name__ = name
    dynamic.__doc__ = description
    # Pin the boundary signature (Context + param_spec params) so the wire schema is
    # correct and FastMCP injects the Context; ``find_context_parameter`` keeps
    # detecting the annotated ``context`` parameter via the function's own
    # annotations. See _tool_signature for the FR-021/D-10 sentinel-param
    # relaxation. Without a pinned signature the schema collapses to a single
    # required ``kwargs: dict`` field.
    dynamic.__signature__ = _tool_signature(param_spec, with_context=True)
    server.add_tool(dynamic, name=name, description=description,
                    structured_output=False)


def build_server(config: Config | None = None) -> FastMCP:
    config = config or load_config()
    service = SkillsService(config, make_backend(config))
    # 004/T011 (plan D-03): the workflow service is constructed BESIDE
    # SkillsService, sharing the frozen canonical root (config.workflow_root,
    # T001/data-model §8). Construction is side-effect-free (D-16 hermeticity
    # pin — creates NO directory/file, touches NO store) and the workflow/
    # package never imports store/ (FR-024), so behavior is identical under
    # local and sqlite configs. ONE instance is shared by every concurrent
    # tool call; thread-safety rides the ledger boundary itself (workflow/
    # service.py module docstring).
    workflow_service = WorkflowService(config.workflow_root)

    server = FastMCP("skills", instructions=INSTRUCTIONS)

    # --- resources (read-only directory, design §4.2 / draft-3) ----------
    @server.resource("skills://index", title="Skills Index",
                     description="兩 scope 合併的輕量索引（任務開始先讀此）")
    def read_index() -> str:
        return service.index_markdown()

    @server.resource("skills://template", title="Skill Template",
                     description="新建 skill 的骨架（抄寫後走 propose 兩段式）")
    def read_template() -> str:
        try:
            return TEMPLATE_PATH.read_text(encoding="utf-8")
        except FileNotFoundError:
            return "# skill\n\n（模板遺失）\n"

    @server.resource("skills://skill/{scope}/{name}",
                     description="單一 skill 的當前全文（含 frontmatter）")
    def read_skill(scope: str, name: str) -> str:
        row = service._read_skill(scope, name)
        return row if row is not None else f"SKILL_NOT_FOUND: {scope}/{name}"

    @server.resource("skills://skill/{scope}/{name}/history",
                     description="版本列表（version / 時間 / reason / source / action）")
    def read_history(scope: str, name: str) -> str:
        rows = service._history(scope, name)
        if rows is None:
            return f"SKILL_NOT_FOUND: {scope}/{name} 不存在"
        lines = ["| version | ts | action | reason | source | session |",
                 "|---|---|---|---|---|---|"]
        for h in rows:
            lines.append(
                f"| {_md_cell(h['version'])} | {_md_cell(h.get('ts',''))} "
                f"| {_md_cell(h.get('action',''))} "
                f"| {_md_cell(h.get('reason',''))} | "
                f"{_md_cell(h.get('source',''))} | {_md_cell(h.get('session',''))} |"
            )
        return "\n".join(lines)

    @server.resource("skills://skill/{scope}/{name}/version/{version}",
                     description="指定版本的全文")
    def read_version(scope: str, name: str, version: int) -> str:
        text = service._version(scope, name, version)
        return text if text is not None else f"VERSION_NOT_FOUND: {scope}/{name} v{version}"

    @server.resource("skills://proposal/{proposal_id}",
                     description="提案詳情（action / reason / diff / warnings / 過期）")
    def read_proposal(proposal_id: str) -> str:
        p = service.get_proposal(proposal_id)
        if p is None:
            return "PROPOSAL_NOT_FOUND"
        return json.dumps(p, ensure_ascii=False, indent=2)

    # --- tools ----------------------------------------------------------
    _register_tool(server, "search_skills", service.search_skills,
                   "搜尋既有 skill（create/update 前去重、對 index 做精確過濾）。"
                   " query 對 name+description+tags 做大小寫不敏感 substring；tags 為精確多值過濾。",
                   {"query": (str | None, None), "scope": (str | None, None),
                    "tags": (list[str] | None, None)})
    _register_tool(server, "propose_skill_change", service.propose,
                   "提議一次寫入（create/update/rollback/delete/move/restore）。校驗 + 容量檢查 + 生成 diff/hash，不寫入任何文件。"
                   "必須先把 diff 完整展示給用戶取得同意後才 apply。force（僅 delete 生效）：強制刪除仍被依賴的其他 skill 阻擋時，"
                   "回傳 delete proposal 並為每個依賴該 skill 的 skill 產生移除該依賴的 update proposal。",
                   {"action": (str, ...), "scope": (str, ...),
                    "skill_id": (str | None, None), "content": (str | None, None),
                    "reason": (str, ...), "target_version": (int | None, None),
                    "target_scope": (str | None, None), "session": (str | None, None),
                    "force": (bool | None, False)})
    _register_write_tool(server, "apply_skill_change", service.apply,
                   "僅在用戶已看到 diff 並明確同意後調用；PROPOSAL_STALE 時向用戶說明並重新 propose。",
                   {"proposal_id": (str, ...), "session": (str | None, None)})
    _register_tool(server, "discard_proposal", service.discard,
                   "用戶拒絕或決定不採用；status -> discarded。",
                   {"proposal_id": (str, ...), "reason": (str | None, None),
                    "session": (str | None, None)})
    _register_tool(server, "list_proposals", service.list_proposals,
                   "列出 pending/終態提案（不含 diff 全文）。",
                   {"scope": (str | None, None)})
    _register_tool(server, "record_skill_run", service.record_skill_run,
                   "記錄一次依 skill 執行的結果（success/failure/partial）與偏離觀察；回傳 stats + recent 3 條。",
                   {"scope": (str, ...), "skill_id": (str, ...),
                    "outcome": (str, ...), "notes": (str | None, None),
                    "session": (str | None, None)})

    # 004/T011 (plan D-01/D-02; FR-001/FR-021/FR-022/FR-023): the first of
    # the three additive workflow tools. Registered through the SAME
    # _register_tool + param_spec machinery — the envelope (_ok/_fail/_wrap)
    # is reused verbatim, so FR-021's blanket INTERNAL_ERROR containment
    # applies unchanged; no new resources, no changed_uris (workflow writes
    # touch no MCP resource — _register_write_tool's notification path is
    # NOT used). Wire params per contracts/ledger-contract.md §1:
    # ``run_id`` is deliberately NON-sentinel ``(str | None, None)`` —
    # ``run_dispatched`` legitimately omits/nulls it (auto-allocation, §4),
    # and the "non-dispatch types require run_id" validation is owned by the
    # ledger layer (WORKFLOW_VALIDATION_ERROR), which a boundary sentinel
    # cannot express conditionally. There is NO wire channel for
    # ``event_id``/``at`` (US1-AS10 — envelope identity is server-assigned;
    # extra kwargs are dropped by the existing FastMCP kwargs filter).
    _register_tool(server, "workflow_record_event", workflow_service.record_event,
                   "記錄一次 workflow 生命週期事件到 feature 目錄的權威事件帳本（events.jsonl）。"
                   "type 七種：run_dispatched / session_bound / state_transition / metrics_backfilled / "
                   "commit_landed / recovery_scan / ledger_migrated。"
                   "feature 為 workflow root 下的 feature 目錄（相對路徑或 root 內絕對路徑；約束不得逃逸 root）。"
                   "run_id 僅 run_dispatched 可省略（自動分配 r###），其他型別必附既有 run_id。"
                   "event_id/at 由 server 端指派（無 wire 通道）。"
                   "冪等鍵命中回傳既有記錄（appended: false）；拒絕回傳 WORKFLOW_* 代碼，message 指明違規欄位/行/值與修復路徑。",
                   {"feature": (str, ...), "run_id": (str | None, None),
                    "stage": (str, ...), "type": (str, ...),
                    "payload": (dict, ...)})

    # 004/T015 (plan D-01/D-02; FR-013/FR-015/FR-021/FR-022): the second of
    # the three additive workflow tools — kind "read (pure)" per the README
    # tool table (zero writes; the parser is a pure function). Registered
    # through the SAME _register_tool + param_spec machinery — the envelope
    # (_ok/_fail/_wrap) is reused verbatim, so FR-021's blanket INTERNAL_ERROR
    # containment applies unchanged. No new resources, no changed_uris, no
    # notifications (_register_write_tool's path NOT used — a pure read
    # touches no MCP resource, and workflow tools touch none either).
    # ``report`` is sentinel-required (str, ...): UNCONDITIONALLY required per
    # gate-verdict-contract.md §1 L9 — no legitimate-omission path (contrast
    # record_event's run_id, whose nullable omission is ledger-contract §4),
    # so a missing/null argument arrives at the FR-021 boundary and is refused
    # with the named §2.1 VALIDATION_ERROR before any service logic. Zero
    # routing logic anywhere (FR-015): the tool only CLASSIFIES the verdict;
    # the policy/advancement/halting stays with the orchestrator.
    _register_tool(server, "workflow_parse_gate", workflow_service.parse_gate,
                   "解析 validator report 中唯一的 ```gate-json 裁決塊（純函數、零寫入、零路由）。"
                   "report 為完整 report 文本（上限 256 KB；超限回傳 WORKFLOW_VALIDATION_ERROR 工具錯誤——非裁決）。"
                   "結果鍵：valid / gate / blocking / findings / reason / reason_code / raw_fragment / warnings。"
                   "界限內輸入 ok 恆為 true：畸形裁決是成功解析後的 FAIL-equivalent 結果而非工具錯誤，"
                   "路由端 MUST branch on valid 而非 ok——本工具只分類，policy/路由留在 orchestrator（FR-015）。",
                   {"report": (str, ...)})

    # 004/T019 (plan D-01/D-02; FR-016–FR-021): the third of the three
    # additive workflow tools — kind "read" per workflow-surface-contracts
    # §1 (fold + aggregation; STRICTLY read-only, FR-018). Registered
    # through the SAME _register_tool + param_spec machinery — the envelope
    # (_ok/_fail/_wrap) is reused verbatim, so FR-021's blanket INTERNAL_ERROR
    # containment applies unchanged. No new resources, no changed_uris, no
    # notifications. Wire params per surface §1 L13: ``feature`` is
    # sentinel-required (str, ...) — UNCONDITIONALLY required (there is no
    # ledger to query without a feature identity; the record_event/parse_gate
    # precedent — missing/null arrive at the FR-021 boundary and are refused
    # with the named §2.1 VALIDATION_ERROR before any service logic).
    # ``top_n`` is a TRUE optional with DECLARED default 3: (int | None, 3)
    # rides the (bool | None, False) force-param precedent — a declared
    # non-None default — so omission AND explicit null both resolve to 3
    # (the boundary's existing null-fill), matching the contract's "int|null,
    # default 3" wire semantics and advertising default 3 in the inputSchema.
    # The r055 (str | None, None) run_id form does NOT apply: run_id had NO
    # wire default (the ledger layer decides its omission semantics), while
    # top_n's default 3 is contract-pinned and must be advertised as such.
    # The 1..100 bound itself is fold's single validation source
    # (WORKFLOW_VALIDATION_ERROR — surface §2.2 L84); out-of-bound values
    # are NOT sentinel-enforced at the boundary (the bound is a service/fold
    # concern, like record_event's run_id format check).
    _register_tool(server, "workflow_query_metrics", workflow_service.query_metrics,
                   "查詢 feature 事件帳本的折疊指標視圖（read-only、零寫入——FR-018：query 全程不建檔、不改檔、不刪檔）。"
                   "per-run fold（status=最後 state_transition.to、session 來自 session_bound、"
                   "ended_at/duration_s/tokens=最後 metrics_backfilled——last wins）"
                   "+ per-stage 與 feature-wide aggregates（states 計數、failure_rate、"
                   "tokens 四欄位總和 input/output/reasoning/cache_read——pass-through 不轉換、"
                   "duration 總和、top_consumers 排名——token_sum_reported 明確標註）。"
                   "feature 為 workflow root 下的 feature 目錄（相對路徑或 root 內絕對路徑；約束不得逃逸 root——WORKFLOW_ROOT_ESCAPE）。"
                   "top_n 為 top-N 排名大小（預設 3、界限 1..100；省略或 null 取預設；超限回傳 WORKFLOW_VALIDATION_ERROR）。"
                   "events.jsonl 不存在 ⇒ 空結果 {ok:true, ledger_present:false, runs:[], unresolved:[], aggregates 歸零}——"
                   "非錯誤（P5：首次查詢可合法先於任何 dispatch；containment 仍驗）。"
                   "任何損毀行 ⇒ WORKFLOW_LEDGER_CORRUPT fail-closed（FR-020）——message 指明行號/位元組偏移/摘錄，絕不靜默跳過。"
                   "結果鍵：feature / ledger_present / runs / unresolved / aggregates（by_stage + by_feature）/ "
                   "degraded_backfills / warnings（查詢成功恆為空——損毀行是工具錯誤而非 warning）。",
                   {"feature": (str, ...), "top_n": (int | None, 3)})

    return server


def main() -> None:
    import argparse
    import asyncio
    parser = argparse.ArgumentParser()
    # Documented transport form (design §4.5 / §9, contracts/transport.md):
    # ``python -m mcp_skills <stdio|http>``.
    parser.add_argument("transport", nargs="?", choices=["stdio", "http"],
                        default="stdio", help="transport: stdio (local) or http")
    args = parser.parse_args()
    server = build_server()
    if args.transport == "http":
        from .web import run_http
        run_http(server)
    else:
        asyncio.run(server.run_stdio_async())


if __name__ == "__main__":
    main()

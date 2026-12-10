"""FastMCP server assembly: instructions, resources, tools (design §4)."""
from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import CallToolResult, TextContent

from .config import Config, load_config
from .service import ServiceError, SkillsService
from .store import make_backend

HERE = Path(__file__).parent
TEMPLATE_PATH = HERE.parent / "templates" / "skill.md"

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
    """Wrap a service fn so ServiceError -> JSON + isError, else JSON + ok."""
    def wrapper(*args, **kwargs):
        try:
            return _ok(fn(*args, **kwargs))
        except ServiceError as e:
            return _fail(e.code, e.message)
        except Exception as e:  # noqa: BLE001
            return _fail("INTERNAL_ERROR", f"{type(e).__name__}: {e}")
    wrapper.__name__ = getattr(fn, "__name__", "tool")
    wrapper.__doc__ = getattr(fn, "__doc__", None)
    return wrapper


def _register_tool(server: FastMCP, name: str, fn, description: str,
                   param_spec: dict) -> None:
    """Register a tool whose signature derives from ``param_spec``.

    ``param_spec`` maps param name -> (type, default). A dynamic function is
    built and registered; the wrapped version guarantees the JSON isError shape.
    """
    defaults = {k: v[1] for k, v in param_spec.items()}
    types_ = {k: v[0] for k, v in param_spec.items()}
    wrapped = _wrap(fn)

    def dynamic(**kwargs):
        kwargs = {k: v for k, v in kwargs.items() if k in types_}
        for k, t in types_.items():
            if k not in kwargs or kwargs[k] is None:
                kwargs[k] = defaults.get(k)
        return wrapped(**kwargs)

    dynamic.__name__ = name
    dynamic.__doc__ = description
    # FastMCP builds its argument-validation model from ``inspect.signature``.
    # ``dynamic`` only declares ``**kwargs``, so we pin the real signature here;
    # without it the wire schema collapses to a single required ``kwargs: dict``
    # field and every tool call fails validation over the transport.
    dynamic.__signature__ = inspect.signature(fn)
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
    """
    defaults = {k: v[1] for k, v in param_spec.items()}
    types_ = {k: v[0] for k, v in param_spec.items()}
    wrapped = _wrap(fn)

    async def dynamic(context: Context, **kwargs):
        kwargs = {k: v for k, v in kwargs.items() if k in types_}
        for k, t in types_.items():
            if k not in kwargs or kwargs[k] is None:
                kwargs[k] = defaults.get(k)
        result = wrapped(**kwargs)
        if getattr(result, "isError", False):
            return result
        await _notify_resources(context, result)
        return result

    dynamic.__name__ = name
    dynamic.__doc__ = description
    # Pin the real signature (Context + params) so the wire schema is correct
    # and FastMCP injects the Context; without it the schema collapses to a
    # single required ``kwargs: dict`` field.
    sig_params = [
        inspect.Parameter("context", inspect.Parameter.POSITIONAL_OR_KEYWORD,
                          annotation=Context),
    ]
    for k, t in types_.items():
        sig_params.append(
            inspect.Parameter(k, inspect.Parameter.POSITIONAL_OR_KEYWORD,
                              annotation=t, default=defaults.get(k)))
    dynamic.__signature__ = inspect.Signature(sig_params)
    server.add_tool(dynamic, name=name, description=description,
                    structured_output=False)


def build_server(config: Config | None = None) -> FastMCP:
    config = config or load_config()
    service = SkillsService(config, make_backend(config))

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

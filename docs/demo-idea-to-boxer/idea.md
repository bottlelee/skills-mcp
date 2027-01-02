# Idea — HTTP `GET /version` endpoint

## 背景

运维需要快速探测 mcp-skills HTTP 服务的存活状态与当前版本，且不想为此配置 MCP
客户端或 bearer token。目前只有 `/health`（返回 `{"status":"ok"}`），不带版本号——
每次升级后要进容器查包元数据才能确认部署的是哪个版本。

## 需求

1. HTTP 入口新增 `GET /version`：
   - 与 `/health` 一样免认证；
   - 返回 JSON：`{"version": "<当前安装的 mcp-skills 包版本>"}`；
   - 版本号在运行时从实际安装包读取（importlib.metadata），不允许手写常量，
     升级后不得漂移。
2. 不改变 `/health`、`/mcp`、`/sse` 的现有行为。
3. 范围保持最小：一个路由分支 + 测试即可。

## 未定义项

- 验收验证方式待定（TBD）。

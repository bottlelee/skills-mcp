一個 skills MCP 服務, 具備以下功能:

- skills 作為 resources 暴露給 agent
- 分 project 和 global 存儲
- 有 index.md 索引, agent 第一次接入時只返回 index 目錄
- agent 可以讀取, 新建, 更新 skill
- MCP description 裡要告知 agent 如何判斷是否需要新建/更新 skill.
- 更新 skill 需要 agent 告知用戶, 列出差異, 用戶同意才能寫入
- 要有歷史版本記錄, 默認只保留最近的 10 個版本記錄.
- 其它你能考慮到的功能, 一併列出.

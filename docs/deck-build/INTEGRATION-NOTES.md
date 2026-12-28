# 整合清單（assemble → QA → deliver）

所有 slide modules 到位後，按序執行：

## A. 源碼級統一修正
- [x] `grep -rn "业主" slides/*.js` → 全部改「業主」（sed 批次完成，含 notes）
- [x] grep 其他已知簡體污染 → 全片源码扫描：可見文案零命中；notes 已正文化（s05/s07/s08/s09 重寫、s10 agent 自行補完）
- [x] kit.js `mix/tint/glow` 語義已修正（t = accent 比例）；s03 workaround `tint(AMBER,0.92)` 還原為 `0.08`；S5 橫幅自動變正確
- [x] S1/S10 glow 喺新 kit 下重渲確認含蓄

## B. 已知版面待辦（subagent 回報）
- [x] s02：五階段卡說明框 w1.9→2.06 ＋ 卡②③④⑤ 描述改喺語意斷點手動換行（消除「引」孤字同「筆/記」「對/應」「立/新」拆詞）——重渲確認
- [x] s04：標題全形逗號於 LO 預覽帶空隙 —— preview-only 字形特性，無需改

## C. 合成與檔案 QA
- [x] `node build.js` → docs/mcp-skills-intro.pptx ＋ render/ 全片 JPG（10 頁）
- [x] validate.py：All validations PASSED
- [x] check_text.py：VISIBLE simplified hits = 0；notes 零簡體；佔位符殘留檢查 0

## D. 視覺 QA（全片）
- [x] 整合者逐頁人手 review 10 張 render JPG —— 唯一實質缺陷（s02 拆詞）已修
- [x] redboy adversarial QA 完成：**無 HIGH，適合交付**；3 MED/LOW 打磨項 → 已處理：
  - [x] S4 note panel 貼頁腳（MED）→ 派返原 subagent ses_d4241cb59ffei9KHIW49SrtdQ7（進行中）
  - [x] S7「二十四」數字折行（MED）→ 派返原 subagent ses_d4241cb59ffb0jAg8V35A7g89I（進行中）
  - [x] S1 chip「本地·中央雙後端」加空格對齊全片寫法 ✓（重渲核驗）
  - [x] S5 頓號→逗號 ＋ 其餘漏洞 chip 列統一做 GREEN（語義＝已修復，呼應卡底 chip）✓（重渲核驗）
  - [x] S6「137」label「次施工日誌提交」→「次代碼提交（git）」——避免同 S8 record_skill_run 施工日誌撞名 ✓（重渲核驗）
  - [x] S10 footer U+30FB「・」→U+00B7「·」統一分隔符 ✓（重渲核驗）
- [x] 兩個 subagent 交工（幾何/換行修正＋數值約束核對全過）
- [x] `node build.js` 終版合成 → validate.py PASSED ＋ check_text.py VISIBLE hits = 0 → render 覆核 s04/s07 ✓
- [x] docs/mcp-skills-intro.pptx（69KB，10 頁）＋ docs/mcp-skills-intro.pdf（快速預覽）

## E. 交付狀態：✅ DONE

## SessionID 備忘（follow-up 用）
- S1 ses_d4241cb65ffd8VtPBSODjlbbDQ · S2 ses_d4241cb65ffcMuHkYVmAZRZskk · S3 ses_d4241cb64ffdvyLCTdGMdYwakj
- S4 ses_d4241cb59ffei9KHIW49SrtdQ7 · S5 ses_d4241cb59ffdjuZ0sD80kCUGgv · S6 ses_d4241cb59ffc6142NL6MOuNkKS
- S7 ses_d4241cb59ffb0jAg8V35A7g89I · S8 ses_d4241cb59ffahc5ru4GgclWXWz · S9 ses_d4241cb55ffdgztbWSHTect2Sa
- S10 ses_d4241cb55ffcifImIqlScX4GAf
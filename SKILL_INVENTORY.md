# Skill Inventory

盤點日期：2026-08-25

## 本機使用者 Skill

本機 `C:\Users\<user>\.codex\skills` 共有 15 個使用者自建 Skill，本次同步全部納入：

1. `台灣現代訓詁名家補充`
2. `我的文體潤稿`
3. `研究史寫作`
4. `訓詁學論著分類與年鑑模板回填`
5. `畢業論文格式審查`
6. `畢業論文答辯提問`
7. `期刊摘要與PDF工作流`
8. `學生論文整合入專書初稿`
9. `學術書稿協作工作流`（內部目錄：`academic-manuscript-collaboration-workflow`）
10. `manuscript-comprehensive-audit`
11. `napcat-qq-group-downloader`
12. `notebooklm-windows-workflow`
13. `problem-research-table-writing`
14. `shangbo-chu-slips-knowledge-base`
15. `yearbook-citation-formatting`

本機另有 6 個 Codex 預裝 `.system` Skill，以及一個沒有 `SKILL.md` 的空目錄 `codex-primary-runtime`；兩者均不屬於本次使用者 Skill 同步範圍。

## GitHub main 原有情況

同步前，`main` 已有 11 個 Skill：

- 與本機共同：`台灣現代訓詁名家補充`、`我的文體潤稿`、`研究史寫作`、`畢業論文答辯提問`、`期刊摘要與PDF工作流`、`學生論文整合入專書初稿`、`畢業論文格式審查`、`academic-manuscript-collaboration-workflow`
- GitHub 既有、本機沒有：`qwen-manuscript-to-word`、`research-sync`、`windows-ocr-book-workflow`

本機版本覆蓋共同的 8 個 Skill；GitHub 僅有的 3 個 Skill 保留不刪除。另有既存的 NapCat Draft PR 分支，本同步分支直接納入本機可移植版本。

## 本次同步結果

- 同步後分支包含 18 個 Skill 根目錄、18 個 `SKILL.md`、51 個非 Git 管理檔案。
- 本機使用者 Skill 的參考資料、腳本、`agents/openai.yaml` 與 `requirements.txt` 均一併保留。
- 已排除本機 Skill 內意外存在的 `.git` 目錄。
- 已將已知個人 Windows 絕對路徑改為 `%USERPROFILE%`；不包含本機 token、cookie、`storage_state.json` 實體或其他憑證檔。

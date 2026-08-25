# Skill 盤點與同步目錄

更新日期：2026-08-25

本目錄是本機 Skill 與 GitHub 雲端 Skill 的盤點結果。本次同步分支以本機「個人維護」Skill 為來源，更新共享倉庫中的同名目錄，並保留原有雲端 Skill。

## 本機 Skill

本機 `<CODEX_HOME>\skills` 目前有 21 個 `SKILL.md`：

- 個人維護 Skill：15 個，已同步到本分支。
- `.system` 內置 Skill：6 個，屬於 Codex 系統管理內容，不複製到個人共享倉庫。
- `codex-primary-runtime` 目前沒有 `SKILL.md`，不列為 Skill。

已同步的 15 個個人 Skill：

1. `academic-manuscript-collaboration-workflow`
2. `manuscript-comprehensive-audit`
3. `napcat-qq-group-downloader`
4. `notebooklm-windows-workflow`
5. `problem-research-table-writing`
6. `shangbo-chu-slips-knowledge-base`
7. `yearbook-citation-formatting`
8. `台灣現代訓詁名家補充`
9. `學生論文整合入專書初稿`
10. `我的文體潤稿`
11. `期刊摘要與PDF工作流`
12. `畢業論文格式審查`
13. `畢業論文答辯提問`
14. `研究史寫作`
15. `訓詁學論著分類與年鑑模板回填`

其中，`manuscript-comprehensive-audit` 與共享倉庫既有的 `書稿引文與腳註綜合核查` 是同一工作流的不同目錄／顯示名稱；本分支保留本機目錄，避免本機全量同步時遺漏。

另外，本機插件快取中發現 61 個 `SKILL.md`。它們來自版本化的系統或第三方插件快取，不屬於本次使用者維護原始碼同步範圍；需要時應由插件重新安裝或更新。

## GitHub 雲端 Skill

以下是目前帳號 `d8911801` 可見的 Skill 來源；數量按倉庫中的 `SKILL.md` 位置統計，重複工作流不強行合併：

| 仓库 | 可见性／分支 | Skill 数量 | 状态 |
|---|---|---:|---|
| `d8911801/workbuddy-skills` | 公开／`main` | 12 | 共享主仓库；本分支更新本机版本 |
| `d8911801/workbuddy-skills` | 公开／`agent/napcat-qq-group-downloader` | 1 | Draft PR #1，尚未合并 |
| `d8911801/shangbo-rujia-project-memory` | 私有／`main` | 6 | 项目专用 Skill |
| `d8911801/notebooklm-windows-workflow` | 私有／`master` | 1 | 独立 Skill 仓库 |
| `d8911801/codex-multi-agent-workflow` | 私有／`main` | 5 | 多 Agent 工作流仓库 |

雲端共計 25 個 Skill 位置；其中存在跨倉庫重複或同一工作流的不同目錄名稱，不能把位置總數直接當作獨立能力總數。

## 本次同步邊界

- 目標倉庫：`https://github.com/d8911801/workbuddy-skills`
- 目標分支：`agent/sync-local-skills-20260825`
- 本機原始 Skill 檔案沒有被修改。
- 本機路徑已在同步副本中替換為 `<USER_HOME>`、`<LOCAL_RESEARCH_ROOT>`、`<LOCAL_BOOK_ROOT>` 等佔位符；令牌、Cookie、帳號密碼和真實群號不寫入倉庫。
- `.system` 內置 Skill、插件快取和本機臨時檔案不上传。
- 主分支不直接改動，待 Draft PR 檢查通過後再合併。

## 其他電腦安裝

從本倉庫取用某一 Skill 時，只需將該 Skill 目錄複製到目標機的 `~/.codex/skills/`；Windows 下對應 `%USERPROFILE%\.codex\skills\`。如 Skill 中出現 `<LOCAL_...>` 佔位符，先按目標機的實際目錄補齊，再執行其腳本或工作流。

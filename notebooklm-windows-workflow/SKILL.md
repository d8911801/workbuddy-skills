---
name: notebooklm-windows-workflow
description: 在這台 Windows 機器上處理 NotebookLM CLI 授權失效、刷新 `storage_state.json`、驗證 `list` / `source list` / `ask`、或將本機 PDF 匯入 NotebookLM 筆記本時使用。優先走 WorkBuddy 的 `notebooklm-py` 與 `browser-cookie3` 路線；只有在需要歷史兼容資訊時才提舊 `nlm.exe`，不要把舊 `nlm.exe` 當主流程。
---

# NotebookLM工具鏈工作流

## Overview

用這個 skill 的目標不是炫技修環境，而是用最低打擾把 NotebookLM CLI 恢復到可工作狀態，並固定成可重複使用的流程。

## 主流程

### 1. 先選對工具

優先使用 WorkBuddy 的 `notebooklm-py` 路線，但不要假設每台機器的安裝路徑完全相同。

先找出這三樣：

- `notebooklm.exe`
- 對應的 `python.exe`
- `storage_state.json`

建議順序：

- 先用 `Get-Command notebooklm*` 或 `Get-Command *notebooklm*` 找 CLI
- 再用 `python.exe -m pip show notebooklm-py browser-cookie3` 確認是否在同一環境
- `storage_state.json` 預設通常在 `~/.notebooklm/storage_state.json`

這台已驗證可用的參考路徑是：

- CLI: `%USERPROFILE%\.workbuddy\binaries\python\versions\3.13.12\Scripts\notebooklm.exe`
- Python: `%USERPROFILE%\.workbuddy\binaries\python\versions\3.13.12\python.exe`
- storage state: `%USERPROFILE%\.notebooklm\storage_state.json`

不要把以下舊路線當主流程：

- `%USERPROFILE%\AppData\Local\hermes\hermes-agent\venv\Scripts\nlm.exe`

原因：

- 舊 `nlm.exe` 沒有穩定的 `ask` 主流程，也不適合本機檔直傳。
- WorkBuddy 的 `notebooklm-py` 已驗證支援 `ask` 與 `source add --type file`。

### 2. 先檢查，不要先亂修

先跑這三種健康檢查：

- `notebooklm.exe auth check`
- `notebooklm.exe auth check --test`
- `notebooklm.exe list --json`

判讀原則：

- 如果 `auth check` 過、但 `auth check --test` 或 `list --json` 報 `Authentication expired or invalid`，視為 cookie/token 已失效，走刷新流程。
- 如果只剩舊 `nlm.exe` 可用，不要倒退回去；先說明風險，再問是否真的要碰舊路線。

### 3. 刷新授權

`notebooklm-py` 的登入關鍵是 `storage_state.json`，這份檔要從 Chrome 的 `.google.com` cookies 生成。

先處理 Chrome：

- 若使用者尚未授權，不要直接關閉 Chrome，先明確詢問。
- 若使用者已明確授權你代關 Chrome，可以直接關閉所有 Chrome 視窗再刷新。
- 不要假設 Chrome 開著也能穩定讀到 cookies；這台機器的已知經驗是開著時常被鎖住。

刷新方式：

- 用本 skill 內的 `scripts/refresh_storage_state_from_chrome.py`
- 執行時使用與 `notebooklm.exe` 同一套 Python，不要改用其他環境

### 4. 驗證是否真的修通

只要以下任一項失敗，就不算修通：

- `notebooklm.exe list --json`
- `notebooklm.exe source list -n <NOTEBOOK_ID> --json`
- `notebooklm.exe ask -n <NOTEBOOK_ID> "測試問題"`

補充：

- `doctor` 或 `auth check` 單獨通過，不代表已可用。
- `ask --new` 是破壞性操作，除非使用者明確要求重開對話，否則不要用。

### 5. 匯入本機檔

匯入本機 PDF 時，直接走本機檔路線，不要先上傳 Google Drive：

- `notebooklm.exe source add --type file -n <NOTEBOOK_ID> <FILE_PATH>`

批次匯入時：

- 逐一依序執行，不要並行
- 遇到單檔網路中斷，只重試那一檔
- 注意免費版單筆記本來源上限約 50，超過可能被拒

## 何時止損

遇到以下情況，不要一路擴張施工範圍：

- 為了刷新授權，開始需要安裝 MSVC Build Tools、`link.exe`、或額外本機建置鏈
- 開始回頭修舊 `nlm.exe`
- 開始要求使用者做多步手工瀏覽器操作，而不是只配合關 Chrome

此時先回報：目前已超出最小修法，除非後續是長期高頻使用 NotebookLM CLI，否則不划算。

## 備註

- 若使用者只偶爾問答，網頁端人工操作仍是穩妥備案。
- 若後續高頻做文獻盤點、來源巡檢、批次匯入、研究問答，優先維持這條 skill 內的 WorkBuddy 路線。

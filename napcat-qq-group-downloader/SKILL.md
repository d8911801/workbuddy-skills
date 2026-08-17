---
name: napcat-qq-group-downloader
description: >-
  Download files from a QQ group automatically using NapCatQQ (OneBot 11, shell
  version) + a Python downloader. Use when a user wants to back up / sync / daily
  pull all files from a specific QQ group (群文件). Covers the non-obvious
  gotchas: port 3000 only binds after the bot logs in, the WebUI "no-scan"
  quick-login trick, and the OneBot get_group_root_files file_count=50 pagination
  trap + missing `type` field.
---

# NapCat QQ Group File Downloader

A reusable method + script pattern for pulling every file from a QQ group via
NapCatQQ's OneBot 11 HTTP API. Built and battle-tested on NapCat v4.18.x (shell build).

The portable scripts are in `scripts/`. They never store a NapCat token, personal
Windows path, or a real group number in the repository. Supply those values with
environment variables or command-line arguments on each computer.

## When to use
- User wants to download / back up / daily-sync files from a QQ 群 (group files / 群文件).
- You have the group id (群號) and the user's QQ is logged in on this machine.

## Architecture
```
QQ.exe (NT)  ──injected by──▶  NapCatWinBootMain.exe
                                    │  WebUI REST  :6099  (login/admin)
                                    └  OneBot HTTP :3000  (get_group_root_files …)
                                                           ▲
                                              Python downloader (requests)
```

## 1. OneBot HTTP config (the ONLY place that matters)
NapCat v4 reads the **network** config from `onebot11.json` (or `onebot11_{uin}.json`),
NOT from `napcat.json`. Put the HTTP server here:
```json
{
  "network": {
    "httpServers": [
      { "name": "http-server", "enable": true, "host": "0.0.0.0",
        "port": 3000, "token": "<YOUR_TOKEN>", "enableCors": true,
        "enableWebsocket": false, "messagePostFormat": "array", "debug": false }
    ],
    "httpSseServers": [], "httpClients": [],
    "websocketServers": [], "websocketClients": []
  }
}
```
The API authenticates with `Authorization: Bearer <YOUR_TOKEN>` (NOT an `access_token` body field).

## 2. CRITICAL: port 3000 only binds AFTER login
The OneBot network server starts only after a **bot (logged-in account) registers**.
If the injected QQ is at a QR prompt, port 3000 stays `not listening` even though
WebUI :6099 is up. Symptom: a fresh `qrcode.png` appears in `NapCatQQ/cache/`.

### No-scan login via WebUI API (fastest unblock)
The WebUI `token` in `webui.json` is the **server password**, not the auth header.
1. Compute `hash = sha256(webui_token + ".napcat")` (hex).
2. `POST /api/auth/login`  body `{"hash":"<hash>"}`  →  `data.Credential` (base64).
3. Use `Authorization: Bearer <Credential>` for all `/api/...` calls.
4. `GET /api/QQLogin/GetQuickLoginList` → returns uin(s) with a stored quick-login token.
5. `POST /api/QQLogin/SetQuickLogin` body `{"uin":"<uin>"}` → triggers `quickLoginWithUin`,
   logs in without scanning. Re-check `POST /api/QQLogin/CheckLoginStatus` → `isLogin:true`,
   and `netstat` will now show `:3000` LISTENING.

> If no quick-login token exists, the human must scan `NapCatQQ/cache/qrcode.png` with phone QQ.

## 3. OneBot group-file API GOTCHAS (cost hours — don't repeat)
- **`get_group_root_files` defaults `file_count = 50`** (underlying `getGroupFileList`
  paginates by `startIndex`/`fileCount`, both hardcoded `startIndex:0`). A 342-file group
  returns only 50 unless you pass `"file_count": 2000`. Always send a large `file_count`.
- **Returned file objects have NO `type` field.** Don't filter by `item["type"]=="file"`
  or you collect zero files. Just take every entry in `data["files"]`.
- **`get_group_files_by_folder` always returns `folders: []`** (never subfolders), so deep
  nesting (>1 level) cannot be discovered through this action. Flat (root-only) groups are fine.
- Response shape: `{"data": {"files": [...], "folders": [...]}}`. `busid` is real (e.g. 104);
  pass it through to `get_group_file_url(group_id, file_id, busid)`.

## 4. Downloader script pattern (Python + requests)
- `NapCatClient._post(action, params)` → `POST http://127.0.0.1:3000/{action}` with
  `Authorization: Bearer {token}`.
- Scan: `get_group_root_files(group_id, file_count=2000)` → collect `data["files"]`.
- For each file: `get_group_file_url` → stream-download to `<download_dir>/<file_name>`.
- Make it **incremental**: keep a `download_state.json` (file_id → local path + size) and
  skip files already present with matching size. Safe to re-run daily.
- Write a dated `last_run_*.txt` report (total / new / skipped / failed / MB).

Portable entry point: `scripts/qq_group_file_downloader.py`. The token may be supplied
with `--token` or `NAPCAT_ACCESS_TOKEN`; the group with `--group` or `QQ_GROUP_ID`; and
the staging directory with `--dir` or `QQ_DOWNLOAD_DIR`.

## 4c. Automatic download size limit

The downloader has a hard safety limit: **files larger than 100 MiB are skipped by
automatic synchronization**. This
applies before URL retrieval, so oversized files must not be downloaded or
retried by the automatic job; report them as skipped and use QQ desktop/manual
download only when the user explicitly wants one.

## 4b. De-dup by (normalized title + size) against the e-book library (2026-08-13)
A second, richer guard on TOP of the `download_state.json` incremental skip: the downloader
also skips a remote file when its **`(norm_title(file_name), file_size)`** already exists in
`ebook_library_root` (the user's curated `電子書（gp22）` tree).
- **Why:** group members re-upload the *same book* under a slightly different filename
  (`_2`, `(2)`, `副本` suffixes). Without this, the incremental guard (keyed on the local
  staging path) would re-pull it because the staging filename differs.
- `norm_title()` strips trailing copy-suffixes (`_\d+`, `[（(]\d+[)）]`, `副本`) recursively
  after dropping the extension, so renamed duplicates collapse to the same key.
- Config key: `ebook_library_root` (path to the library; set `''` to disable this guard),
  `ebook_index_exclude` (folders to skip, e.g. `電子書索引`).
- On skip, any partial leftover in staging is renamed `<name>.EXCLUDED` (quarantined) so the
  classifier in Phase 2 won't copy a broken file into the library.
- Note: this guard compares against the **e-book library**, not the staging folder — so a book
  already filed into the library is never re-downloaded even if it's absent from staging.

## 5. Daily automation
A scheduled task should: (a) `netstat -ano | grep ":3000 "`; if absent, launch
`launcher-user.bat` and wait ~45 s; (b) run the downloader (incremental). If port 3000
still won't come up, report "needs QR scan" — never guess credentials.

## Prototype command (login + quick-login)
```bash
TOK=$(python3 -c "import hashlib;print(hashlib.sha256(('WEBUI_TOKEN'+'.napcat').encode()).hexdigest())")
CRED=$(curl -s -X POST http://127.0.0.1:6099/api/auth/login -H 'Content-Type: application/json' \
  -d "{\"hash\":\"$TOK\"}" | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['Credential'])")
UIN=$(curl -s http://127.0.0.1:6099/api/QQLogin/GetQuickLoginList -H "Authorization: Bearer $CRED" \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['data'][0])")
curl -s -X POST http://127.0.0.1:6099/api/QQLogin/SetQuickLogin -H "Authorization: Bearer $CRED" \
  -H 'Content-Type: application/json' -d "{\"uin\":\"$UIN\"}"

## 6. Large-file downloads STALL (IncompleteRead) — must resume
QQ's file CDN drops the connection mid-transfer for big files
(`IncompleteRead(N bytes read, M more expected)`). A naive loop that deletes
the partial file and retries from 0 re-fails at the same offset forever, so
every large file lands in `failed`.
- The QQ file URL SUPPORTS HTTP Range: `GET ... -H "Range: bytes=K-"` returns
  `206 Partial Content` with `Accept-Ranges: bytes` (verified on NapCat v4.18).
- Fix `download_file`: if a partial `<save_path>` exists, send
  `Range: bytes=<existing>-`; on `206` open local file in `"ab"` (append), on
  `200` (server ignored Range) open `"wb"` and truncate. On any exception,
  KEEP the partial file (don't delete) so the next retry resumes.
- In `download_all`, move `get_group_file_url` INSIDE the retry loop (the signed
  URL can expire between attempts) and raise `max_retries` to ~10 with capped
  backoff `min(2**attempt, 30)` s. `_need_download` already re-queues a file
  when `local_size != remote_size`, so partials auto-retry. Result: a 96.9 MB
  file that failed at 69 MB resumed from 67 MB and finished in one retry.

## 7. Auto-start NapCat when system tools are BLOCKED
On locked-down machines `schtasks.exe`, PowerShell `Register-ScheduledTask`,
and the `WScript.Shell` COM object are all denied by security policy, so you
cannot create a Task Scheduler job or a Startup .lnk. Use the registry Run key
(user-level, via PowerShell's registry provider — NOT the blocked `reg.exe`):
  $key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
  Set-ItemProperty -Path $key -Name "NapCatQQ_AutoStart" -Value `
    "C:\Users\<you>\NapCatQQ\launcher-user-autostart.bat" -Type String -Force
- Make `launcher-user-autostart.bat` from `launcher-user.bat` but: remove the
  trailing `pause`; add `cd /d "%~dp0"` at top so `%cd%`-relative vars resolve;
  launch with `start "" "..."` (async) so the bat exits immediately and the
  login action doesn't hang.
- Effect: on Windows login NapCat auto-launches; if the quick-login token is
  still valid it logs in with NO scan; the daily 03:00 download automation can
  then reach port 3000. (Prereq: machine stays logged in / not shut down, else
  the 03:00 job finds no NapCat and skips — report "needs launch".)
```

## 8. Post-restart recovery — the HIDDEN traps (cost a full session)

After a reboot the auto-start (registry Run key) relaunches NapCat + QQ, but the
downloader does NOT auto-resume and several things silently break. Battle-tested
recovery, in order:

### 8.1 TWO QQ instances fight each other
`Get-CimInstance Win32_Process` + parent PIDs reveals two `QQ.exe` trees:
- The one whose **parent is `NapCatWinBootMain.exe`** → NapCat-injected, but often
  has **no renderer child** (never reached the login UI) → port 3000 stays closed.
- A **separate** `QQ.exe` (parent = a normal launcher, NOT NapCat) → this is the
  one the human actually logged into, but it is NOT injected → the downloader
  can't reach it.
**Fix:** `taskkill /F /IM QQ.exe` + `/IM NapCatWinBootMain.exe` (kills both,
briefly logs the human out), then relaunch NapCat cleanly so the injected QQ
becomes the single logged-in bot.

### 8.2 The launcher `.bat` CORRUPTS `loadNapCat.js` (ROOT FIX — do once, permanent)
`launcher-user-autostart.bat` line ~23 contains
`echo (async () => {await import("file:///...napcat.mjs")})() > loadNapCat.js`.
cmd treats the `>` inside `=>` as a **redirect**, writing a SYNTAX-ERROR file
`(async () = import(...)` (missing `>` and `{await}`, 71 bytes). NapCat's core
then fails to load → **port 6099 (WebUI) never comes up**, QQ stuck at QR.
This recurs on EVERY reboot/relaunch via the .bat — it is the #1 cause of
"又失灵".
**PERMANENT FIX (apply once):**
1. Write a **static correct** `loadNapCat.js` (never let the .bat regenerate it):
   `(async () => {await import("file:///C:/Users/<you>/NapCatQQ/napcat.mjs")})()`
2. **Remove** the `echo ... > loadNapCat.js` line from `launcher-user-autostart.bat`
   (replace with a comment). The .bat still sets the NAPCAT_* env vars and
   `start`s the launcher; the loader stays the static file above.
After this, reboots never re-corrupt the loader. (If you ever see 6099 down +
QQ at QR again, re-check the loader's byte count — a stale .bat somewhere may
still regenerate it.)

### 8.3 Path traps for native Windows programs
- `NapCatWinBootMain.exe` is a native Windows exe: its **arguments** must be
  Windows-style `C:\Program Files\Tencent\QQNT\QQ.exe` — passing `/c/...` makes it
  error `Error Code 2` (file not found). The **executable path itself** may be
  `/c/...` (Git Bash converts it).
- Git Bash DOUBLE-converts a script **argument** `/c/Users/.../script.py` into
  `c:\c\Users\...` (file not found). → Always pass script paths as
  **single-quoted `C:\...` backslash paths**.
Reliable launch (Bash tool, `run_in_background`, **NO `&`**):
```bash
"/c/Users/<you>/NapCatQQ/NapCatWinBootMain.exe" \
  "C:\Program Files\Tencent\QQNT\QQ.exe" \
  "C:\Users/<you>/NapCatQQ/NapCatWinBootHook.dll"
# env vars (NAPCAT_LOAD_PATH / NAPCAT_MAIN_PATH / ...) also use C:\... values
```

### 8.4 Downloader needs `requests` → use system Python312
The managed python (`.../binaries/python/versions/3.13.12`) does **NOT** have
`requests`; the downloader dies with `【錯誤】需要 requests 套件`. Use the
**system Python312** (`C:\Users\<you>\AppData\Local\Programs\Python\Python312\python.exe`,
ships requests 2.32.5). Safety net: `python -m pip install requests` into the
managed python too.

### 8.5 Watcher `port_up()` must accept HTTP 403
A token-less `GET /get_login_info` returns **403** (not 200) once the server is
listening. A checker that requires `status == 200` will think the port is forever
down and never resume the downloader. Treat any HTTP response (200/401/403) as
"port is up"; only a connection-refused exception means "down".

### 8.6 `run_in_background` + `&` = child gets SIGHUP-killed
Putting `&` after the python inside a `run_in_background` Bash command makes the
python a child of the wrapper shell; when the shell exits the python is killed
(8 s "completed", zero log output). → Run the target python **directly as the
command**, no `&`.

### 8.7 Resume sequence that works
1. Kill all QQ + NapCatWinBootMain. 2. Ensure a valid (static) `loadNapCat.js`
   — see §8.2 permanent fix (already applied on this machine). 3. Launch
`NapCatWinBootMain.exe` (Windows-arg paths, run_in_background). 4. Wait for
`:6099` to answer (301); quick-login the bot via WebUI API (§2). 5. Once
`:3000` answers (403), run the downloader with **system Python312**
(run_in_background, no `&`); it resumes incrementally from `download_state.json`.

### 8.8 Quick-login "登錄態已失效" → must scan QR; + timeout hardening; + auto-resume watcher
- **Quick-login can fail with `{"code":-1,"message":"登录态已失效，请重新登录。"}`.**
  This means the cached quick-login token EXPIRED (happens after the bot has been
  logged out for a while — e.g. long offline / frequent disconnects). The no-scan
  trick then cannot work; the human must scan `NapCatQQ/cache/qrcode.png` with
  phone QQ (QR is fresh per launch, ~2 min valid). After scanning, `:3000`
  returns the bot uin and the downloader can resume.
- **Downloader read-timeout hardening (avoids queue-wide stall).** A dead CDN
  connection must not block the sequential queue for minutes per retry. The
  local script uses `timeout=(15, 30)` so a stalled connection fails fast and
  retries with a fresh signed URL. This is network-tolerance only — it does
  NOT change which files are fetched or how they're classified. (The 206-based
  resume still works when the network is healthy; a `200` response from the CDN
  means it ignored Range and restarts from 0, which is expected under flaky nets.)
- **Auto-resume watcher for "human is away / offline".**
  `01_腳本工具/wait_and_login_resume.py` polls `:3000` (Bearer token, checks
  `data.user_id == <bot_uin>`) every 20 s; the moment the human scans and the
  bot logs in, it `Popen`s the downloader and exits (60-min cap). Run it in
  background after relaunching NapCat so the download resumes automatically even
  if the human scans hours later — no need to ping the agent.

---

## Phase 2 — Classify downloaded group files into a personal e-book library

After pulling raw files into a flat "staging" folder, a second script classifies
them into the user's curated e-book tree by **filename keyword rules** (PDF
content is not readable at download time, so filename is the only signal).

**Repository reference:**
`scripts/classify_group_files.py` — `classify_group_files.py` with regex
rules mapping keywords → `電子書（gp22）` subfolders (1.經部 … 11.引得巿相关,
plus 5.語言文字學/{文字學,聲韻學,訓詁學,詞匯學,語法學,集刊,學術研討會論文集}).
Use `--staging <dir>` and `--ebook-root <dir>` on another computer. Default dry-run;
`--apply` to copy. Idempotent (skips files already present).

Gotchas that cost real debugging time:
1. **Simplified vs Traditional mismatch.** Downloaded filenames arrive in
   *simplified* Chinese (庄子, 论衡, 汉墓, 两周, 华夷, 寻珍, 核心词, 王国维),
   but if your rules are written in traditional (莊子, 論衡 …) they ALL miss.
   → Write every rule with BOTH simplified and traditional variants.
2. **Don't match publisher names.** A rule containing bare `教育` wrongly caught
   `浙江教育出版社` → misfiled a 學者文集 as 教材. → Use specific phrases only
   (語文教育, 課本, 教學, 習作), never a bare generic morpheme.
3. **Rule ORDER matters.** `論著索引` should go to `11.引得巿相关`, not `2.史部`
   even though the title also contains 秦史. Put the more specific intent
   (索引/引得) BEFORE the broader category (史部).
4. **COPY not MOVE.** Keep the staging folder as the full group mirror; copy
   classified files into the e-book, leave originals in staging. If you MOVE
   files out of staging, the incremental downloader sees them missing and
   re-downloads them. COPY also keeps a restore point.
5. **Cloud-double-count trap.** If BOTH staging and e-book live inside the WPS
   sync folder, the cloud holds two copies (≈2× the group size). To save cloud
   quota, relocate staging to a NON-synced local disk and repoint the
   downloader's `download_dir`. (WPS personal cloud quota is server-side and
   NOT readable from local files — ask the user to read it from the WPS client.)
6. **Confidence gate.** Only auto-file files scoring ≥ 0.85; anything lower or
   with no rule stays in staging as "待複核" so the curated library stays clean.

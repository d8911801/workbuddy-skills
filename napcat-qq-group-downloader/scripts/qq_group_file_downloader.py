#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QQ 群文件自動下載器（基於 NapCatQQ OneBot 11 HTTP API）
==========================================================

功能：
  - 掃描指定 QQ 群的所有群檔案（含子資料夾遞迴）
  - 增量下載：只下載本地不存在或大小不同的新檔案
  - 支援大檔案下載（透過 get_group_file_url 取得直連）
  - 完整日誌記錄與錯誤處理

前置需求：
  1. 安裝並運行 NapCatQQ（https://github.com/NapNeko/NapCatQQ）
  2. 在 NapCat WebUI 中開啟 HTTP API（預設端口 3000）
  3. 用你的 QQ 號碼登入，且已加入目標群

使用方式：
  python qq_group_file_downloader.py              # 使用預設配置
  python qq_group_file_downloader.py --group 12345 # 指定群號
  python qq_group_file_downloader.py --full-sync   # 全量重新下載

作者：WorkBuddy / Codex
日期：2026-07-22（可攜版）
"""

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

# 自動同步的硬安全上限：大於 100 MiB 的檔案永不由此腳本下載。
# 這是故意寫成常數，不提供「關閉限制」的設定，避免跨電腦部署時誤抓超大檔。
MAX_AUTO_DOWNLOAD_MIB = 100

try:
    import requests
except ImportError:
    print("【錯誤】需要 requests 套件，請執行：pip install requests")
    sys.exit(1)

# ============================================================
# 題名正規化（用於「避免重複下載同題名」防護，2026-08-13 新增）
# ============================================================
# 剝除尾部由複製產生的重複標記：_2 / _3 / (2) / （2） / 副本
_SUFFIX_RE = re.compile(r'(?:_\d+|[（(]\d+[)）]|副本)$')

def norm_title(name: str) -> str:
    """檔名去副檔名後，遞迴剝除尾部重複數字尾碼，得到基準題名。"""
    base = os.path.splitext(name)[0]
    prev = None
    while prev != base:
        prev = base
        base = _SUFFIX_RE.sub('', base)
    return base.strip().lower()

# ============================================================
# 配置區 —— 請根據你的實際情況修改
# ============================================================

DEFAULT_CONFIG = {
    # --- NapCat HTTP API 設定 ---
    "napcat_host": "http://127.0.0.1:3000",  # NapCat HTTP API 地址
    # 安全起見，不把 token 寫進版本庫；可用 --token 或 NAPCAT_ACCESS_TOKEN 提供。
    "access_token": os.environ.get("NAPCAT_ACCESS_TOKEN", ""),

    # --- 目標群 ---
    "group_id": os.environ.get("QQ_GROUP_ID", ""),

    # --- 本地儲存 ---
    "download_dir": os.environ.get("QQ_DOWNLOAD_DIR", str(Path.cwd() / "qq_group_files")),

    # --- 同步模式 ---
    "full_sync": False,       # True=每次全量重新下載 / False=增量（只下載新檔案）

    # --- 下載參數 ---
    "chunk_size": 8 * 1024 * 1024,   # 下載區塊大小（8 MB）
    "max_retries": 10,               # 失敗重試次數（大檔斷流時靠斷點續傳多次累積下完）
    "timeout": 60,                   # API 請求超時（秒）
    "download_timeout": 3600,        # 檔案下載超時（秒，大檔案需要長一點）
    "download_read_timeout": 30,     # 單次無資料讀取超時（秒），避免整批隊列卡死

    # --- 狀態檔案（記錄已下載的檔案，用於增量同步）---
    "state_file": "download_state.json",

    # --- 自動同步排除（避免單一大檔卡死每日同步）---
    # 精確檔名排除：下列檔不納入自動下載，請改用桌面 QQ 手動下載。
    # 要恢復自動下載，把檔名從此清單移除即可。
    "exclude_file_names": [],

    # --- 避免重複下載同題名（2026-08-13 新增）---
    # 若群檔案的「正規化題名 + 大小」已存在於電子書庫，則跳過不下載，
    # 防止同一本書被群友用不同檔名上傳多次而重複抓回。
    # 設為空字串 '' 可關閉此防護（例如要全量重建時）。
    "ebook_library_root": os.environ.get("EBOOK_LIBRARY_ROOT", ""),
    "ebook_index_exclude": ["電子書索引"],

    # --- 掃描容錯（後端 getGroupFileList 暫時逾時時自動重試）---
    # 群檔案清單 API 偶爾會因 QQ/NapCat 後端暫時退化而逾時（EventRet:6 / EventRet:61），
    # 但登入與 port 3000 都正常，只是那一瞬間讀不到清單。下列設定讓下載器自動重試，
    # 通常幾分鐘內後端就會自己恢復，免去每日手動重跑（2026-08-09 新增）。
    "scan_max_retries": 3,        # 掃描失敗（逾時）時的最大重試次數
    "scan_retry_interval": 120,   # 每次重試間隔（秒，預設 2 分鐘）
}

# ============================================================
# 日誌系統
# ============================================================

class Logger:
    """簡易日誌器，同時輸出到控制台和檔案"""

    def __init__(self, log_dir: str = None):
        if log_dir is None:
            log_dir = os.path.dirname(os.path.abspath(__file__))
        self.log_file = os.path.join(log_dir, f"qq_download_{datetime.now():%Y%m%d}.log")
        Path(log_dir).mkdir(parents=True, exist_ok=True)

    def _write(self, level: str, msg: str):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] [{level}] {msg}"
        print(line)
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def info(self, msg: str): self._write("INFO ", msg)
    def warn(self, msg: str): self._write("WARN ", msg)
    def error(self, msg: str): self._write("ERROR", msg)
    def success(self, msg: str): self._write("OK   ", msg)


# ============================================================
# NapCat API 客戶端
# ============================================================

class NapCatClient:
    """NapCatQQ OneBot 11 HTTP API 客戶端"""

    def __init__(self, config: dict, logger: Logger):
        self.config = config
        self.host = config["napcat_host"].rstrip("/")
        self.token = config.get("access_token", "")
        self.timeout = config.get("timeout", 60)
        self.download_timeout = config.get("download_timeout", 3600)
        self.logger = logger
        self._session = requests.Session()

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _post(self, action: str, params: dict = None) -> dict:
        """呼叫 OneBot 11 API"""
        url = f"{self.host}/{action}"
        payload = {}
        if params:
            payload = params
        try:
            resp = self._session.post(
                url, json=payload, headers=self._headers(), timeout=self.timeout
            )
            data = resp.json()
            if data.get("retcode") != 0:
                self.logger.error(f"API 錯誤 [{action}]: {data.get('message', '未知錯誤')} (retcode={data.get('retcode')})")
            return data
        except requests.exceptions.ConnectionError:
            self.logger.error(f"無法連接 NapCat API ({url})。請確認 NapCatQQ 已啟動且 HTTP API 已開啟。")
            sys.exit(1)
        except Exception as e:
            self.logger.error(f"API 請求異常 [{action}]: {e}")
            return {"retcode": -1, "error": str(e)}

    def get_login_info(self) -> dict:
        """取得 Bot 登入資訊（用於驗證連線）"""
        return self._post("get_login_info")

    def get_group_root_files(self, group_id: str, file_count: int = 2000) -> dict:
        """取得群檔案根目錄列表

        NapCat 的 get_group_root_files 預設 file_count=50，會造成大群只回傳前 50 筆。
        這裡預設拉大到 2000，一次取回全部檔案（本群 342 筆）。
        """
        return self._post("get_group_root_files", {"group_id": group_id, "file_count": file_count})

    def get_group_files_by_folder(self, group_id: str, folder_id: str, file_count: int = 2000) -> dict:
        """取得指定資料夾內的檔案列表

        同樣拉大 file_count，避免子資料夾分頁遺漏。
        """
        return self._post("get_group_files_by_folder", {
            "group_id": group_id,
            "folder_id": folder_id,
            "file_count": file_count,
        })

    def get_group_file_url(self, group_id: str, file_id: str, busid: int = 102) -> str:
        """取得群檔案下載連結"""
        result = self._post("get_group_file_url", {
            "group_id": group_id,
            "file_id": file_id,
            "busid": busid,
        })
        if result.get("retcode") == 0 and result.get("data"):
            return result["data"].get("url", "")
        self.logger.error(f"取得檔案 URL 失敗: file_id={file_id}, 回應={result}")
        return ""

    def get_file(self, file_id: str) -> dict:
        """取得通用檔案資訊"""
        return self._post("get_file", {"file_id": file_id})

    def download_file(self, url: str, save_path: str, expected_size: int = 0) -> bool:
        """從 URL 下載檔案到本地，支援斷點續傳。

        若本地殘檔已大於遠端大小，不能對其發 Range，否則 QQ CDN 會回 416；
        這種殘檔先重置，再由新的簽名 URL 從頭下載。
        """
        try:
            headers = {}
            existing = 0
            if os.path.exists(save_path):
                existing = os.path.getsize(save_path)
                if expected_size > 0 and existing > expected_size:
                    self.logger.warn(
                        f"本地殘檔大於遠端大小，重置後重新下載: "
                        f"{os.path.basename(save_path)} (本地={existing}, 遠端={expected_size})"
                    )
                    os.remove(save_path)
                    existing = 0
                elif existing > 0:
                    headers["Range"] = f"bytes={existing}-"
            # timeout=(connect, read)；read 設短一點避免連線假死卡住整條佇列。
            read_timeout = self.config.get("download_read_timeout", 30)
            resp = self._session.get(url, stream=True, timeout=(15, read_timeout), headers=headers)
            if resp.status_code == 206:
                mode = "ab"          # 伺服器支援續傳，附加寫入殘檔之後
            elif resp.status_code == 200:
                mode = "wb"          # 伺服器忽略 Range，從頭下（先清殘檔）
                existing = 0
            else:
                resp.raise_for_status()
                mode = "wb"
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            if mode == "wb" and os.path.exists(save_path):
                os.remove(save_path)
            with open(save_path, mode) as f:
                for chunk in resp.iter_content(chunk_size=DEFAULT_CONFIG["chunk_size"]):
                    if chunk:
                        f.write(chunk)
            return True
        except Exception as e:
            self.logger.error(f"下載失敗 [{save_path}]: {e}")
            # 保留殘檔以便下次斷點續傳，不在此刪除
            return False


# ============================================================
# 群檔案掃描器
# ============================================================

class ScanError(Exception):
    """群檔案掃描失敗（通常為後端 getGroupFileList 暫時逾時），供上層重試。"""
    pass


class GroupFileScanner:
    """遞迴掃描群所有檔案"""

    def __init__(self, client: NapCatClient, group_id: str, logger: Logger):
        self.client = client
        self.group_id = group_id
        self.logger = logger
        self.all_files = []   # 所有收集到的檔案清單
        self.root_failed = False  # 根目錄是否讀取失敗（逾時）

    def scan(self) -> list:
        """開始掃描，返回完整檔案列表"""
        self.logger.info(f"開始掃描群檔案: group_id={self.group_id}")
        self.all_files = []
        self.root_failed = False
        self._scan_folder(folder_id="", path="/")
        if self.root_failed:
            # 根目錄讀取失敗（推測後端 getGroupFileList 暫時逾時），交由上層重試
            raise ScanError("根目錄掃描失敗（推測為後端 getGroupFileList 暫時逾時）")
        self.logger.info(f"掃描完成，共發現 {len(self.all_files)} 個檔案")
        return self.all_files

    def _scan_folder(self, folder_id: str, path: str):
        """遞迴掃描某個資料夾"""
        if folder_id == "":
            result = self.client.get_group_root_files(self.group_id)
        else:
            result = self.client.get_group_files_by_folder(self.group_id, folder_id)

        if result.get("retcode") != 0 or not result.get("data"):
            self.logger.warn(f"無法讀取資料夾 [{path}]: {result.get('message', '')}")
            if folder_id == "":
                self.root_failed = True
            return

        data = result["data"]
        # NapCat 返回格式可能有兩種：
        #  A) dict 含 files / folders 陣列（get_group_root_files 與 get_group_files_by_folder）
        #     注意：NapCat 回傳的檔案物件「沒有 type 欄位」，不能靠 type=="file" 判斷
        #  B) list 扁平結構，每個 item 含 type 欄位（部分 OneBot 實作）
        if isinstance(data, dict):
            files = data.get("files", []) or []
            folders = data.get("folders", []) or []
            for folder in folders:
                if not isinstance(folder, dict):
                    continue
                fid = folder.get("folder_id", folder.get("id", ""))
                fname = folder.get("folder_name", "未命名資料夾")
                new_path = f"{path}{fname}/"
                self.logger.info(f"進入子資料夾: {new_path}")
                self._scan_folder(folder_id=fid, path=new_path)
            for item in files:
                if not isinstance(item, dict):
                    continue
                self._add_file(item, path)
        elif isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "folder" or "folder_id" in item:
                    fid = item.get("folder_id", item.get("id", ""))
                    fname = item.get("folder_name", item.get("name", "未命名"))
                    new_path = f"{path}{fname}/"
                    self.logger.info(f"進入子資料夾: {new_path}")
                    self._scan_folder(folder_id=fid, path=new_path)
                else:
                    self._add_file(item, path)
        else:
            self.logger.warn(f"未知的回應格式: {type(data)}")
            return

    def _add_file(self, item: dict, path: str):
        """將單一檔案加入收集清單（NapCat 回傳的檔案物件無 type 欄位）"""
        file_info = {
            "file_id": item.get("file_id", item.get("id", "")),
            "file_name": item.get("file_name", item.get("name", "未命名")),
            "file_size": item.get("file_size", item.get("size", 0)),
            "busid": item.get("busid", 102),
            "upload_time": item.get("upload_time", item.get("modify_time", "")),
            "uploader": item.get("uploader_name", item.get("uploader", "未知")),
            "path": path,
        }
        self.all_files.append(file_info)


# ============================================================
# 下載管理器
# ============================================================

class DownloadManager:
    """負責增量下載邏輯"""

    def __init__(self, config: dict, client: NapCatClient, logger: Logger):
        self.config = config
        self.client = client
        self.logger = logger
        self.download_dir = config["download_dir"]
        self.state_file = os.path.join(self.download_dir, config["state_file"])
        self.full_sync = config.get("full_sync", False)
        # 載入之前的下載狀態
        self.downloaded_state = self._load_state()

    def _load_state(self) -> dict:
        """載入已下載的檔案狀態"""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_state(self):
        """儲存下載狀態"""
        os.makedirs(self.download_dir, exist_ok=True)
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(self.downloaded_state, f, ensure_ascii=False, indent=2)

    def _need_download(self, file_info: dict) -> bool:
        """判斷是否需要下載該檔案"""
        if self.full_sync:
            return True

        file_id = file_info["file_id"]
        local_path = self._get_local_path(file_info)

        # 本地不存在 → 需要下載
        if not os.path.exists(local_path):
            return True

        # 本地存在但大小不同 → 重新下載
        local_size = os.path.getsize(local_path)
        remote_size = int(file_info.get("file_size", 0))
        if remote_size > 0 and local_size != remote_size:
            self.logger.info(f"檔案大小變更，重新下載: {file_info['file_name']} "
                           f"(本地={local_size}, 遠端={remote_size})")
            return True

        # 已存在且大小一致 → 跳過
        return False

    def _get_local_path(self, file_info: dict) -> str:
        """計算本地儲存路徑"""
        # 將群裡的路徑對應到本地目錄
        relative_path = file_info["path"].lstrip("/")
        safe_name = file_info["file_name"]
        # 移除檔名中的非法字元（Windows）
        for ch in '<>:"|?*':
            safe_name = safe_name.replace(ch, "_")
        return os.path.join(self.download_dir, relative_path, safe_name)

    def _quarantine_partial(self, local_path: str):
        """把被排除檔案可能殘留的不完整副本改名隔離（加 .EXCLUDED 後綴），
        避免斷點續傳殘檔被分類器誤判為完整檔而複製進電子書。冪等。"""
        if not local_path:
            return
        if os.path.exists(local_path) and not local_path.endswith(".EXCLUDED"):
            quarantined = local_path + ".EXCLUDED"
            try:
                os.rename(local_path, quarantined)
                self.logger.info(f"  已將不完整殘檔隔離: {os.path.basename(quarantined)}")
            except Exception as e:
                self.logger.warn(f"  隔離殘檔失敗（可忽略）: {e}")

    def _build_library_index(self) -> set:
        """掃描電子書庫，建立 {(正規化題名, 大小)} 集合，供下載前去重。
        排除索引/中繼資料夾，僅納入常見電子書格式。庫不存在時回傳空集合。"""
        root = self.config.get("ebook_library_root", "")
        if not root or not os.path.isdir(root):
            self.logger.warn(f"電子書庫路徑無效，跳過題名去重防護: {root}")
            return set()
        book_ext = {'.pdf', '.epub', '.djvu', '.mobi', '.azw', '.azw3',
                    '.caj', '.pdg', '.chm'}
        exclude = set(self.config.get("ebook_index_exclude", []) or [])
        idx = set()
        for dp, dns, fns in os.walk(root):
            top = os.path.relpath(dp, root).split(os.sep)[0] \
                if os.path.relpath(dp, root) != '.' else ''
            if top in exclude:
                dns[:] = []
                continue
            for fn in fns:
                if os.path.splitext(fn)[1].lower() not in book_ext:
                    continue
                try:
                    sz = os.path.getsize(os.path.join(dp, fn))
                except Exception:
                    continue
                idx.add((norm_title(fn), sz))
        self.logger.info(f"電子書庫題名索引建立完成：{len(idx)} 筆（用於避免重複下載）")
        return idx

    def download_all(self, file_list: list) -> dict:
        """批量下載，返回統計資訊"""
        stats = {
            "total": len(file_list),
            "skipped": 0,
            "downloaded": 0,
            "failed": 0,
            "total_bytes": 0,
            "failed_files": [],
        }

        # 建立電子書庫題名索引（題名去重防護）
        lib_index = self._build_library_index()

        self.logger.info(f"開始下載流程（全量模式={self.full_sync}），共 {len(file_list)} 個遠端檔案")

        for i, file_info in enumerate(file_list, 1):
            fname = file_info["file_name"]
            fsize = file_info.get("file_size", 0)
            fsize_mb = fsize / (1024 * 1024) if fsize else 0
            local_path = self._get_local_path(file_info)

            self.logger.info(f"[{i}/{stats['total']}] 檢查: {fname} ({fsize_mb:.1f} MB)")

            # —— 題名去重防護：同題名+同大小已存在電子書庫 → 跳過 ——
            if lib_index and (norm_title(fname), fsize) in lib_index:
                self.logger.info(f"  跳過（題名已存在電子書庫，避免重複）: {fname}")
                self._quarantine_partial(local_path)
                stats["skipped"] += 1
                continue

            # —— 排除清單 / 大小上限：跳過，不納入自動同步 ——
            excl = set(self.config.get("exclude_file_names", []) or [])
            if fname in excl:
                self.logger.info(f"  跳過（排除清單，改由桌面 QQ 手動下載）: {fname}")
                self._quarantine_partial(local_path)
                stats["skipped"] += 1
                continue
            if fsize > MAX_AUTO_DOWNLOAD_MIB * 1024 * 1024:
                self.logger.info(
                    f"  跳過（超過 {MAX_AUTO_DOWNLOAD_MIB} MiB 自動下載上限）: "
                    f"{fname} ({fsize_mb:.1f} MiB)"
                )
                self._quarantine_partial(local_path)
                stats["skipped"] += 1
                continue

            if not self._need_download(file_info):
                stats["skipped"] += 1
                continue

            # 下載（每次重試重新取得連結，避免簽章過期；download_file 自動斷點續傳）
            success = False
            max_retries = self.config.get("max_retries", 3)
            for attempt in range(max_retries):
                url = self.client.get_group_file_url(
                    self.config["group_id"],
                    file_info["file_id"],
                    file_info.get("busid", 102),
                )
                if not url:
                    stats["failed"] += 1
                    stats["failed_files"].append(fname)
                    break
                self.logger.info(f"  下載中... (嘗試 {attempt + 1}/{max_retries})")
                if self.client.download_file(url, local_path, fsize):
                    success = True
                    break
                time.sleep(min(2 ** attempt, 30))  # 指數退避，上限 30 秒

            if success:
                actual_size = os.path.getsize(local_path)
                stats["downloaded"] += 1
                stats["total_bytes"] += actual_size
                # 更新狀態
                self.downloaded_state[file_info["file_id"]] = {
                    "file_name": fname,
                    "local_path": local_path,
                    "file_size": actual_size,
                    "download_time": datetime.now().isoformat(),
                    "remote_file_size": fsize,
                }
                self.logger.success(f"  ✓ 下載完成: {fname} ({actual_size / (1024*1024):.1f} MB)")
            else:
                stats["failed"] += 1
                stats["failed_files"].append(fname)
                self.logger.error(f"  ✗ 下載失敗: {fname}")

        # 儲存狀態
        self._save_state()
        return stats


# ============================================================
# 主程式
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="QQ 群文件自動下載器（基於 NapCatQQ）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例:
  python qq_group_file_downloader.py                          # 使用預設配置
  python qq_group_file_downloader.py --group 12345             # 指定群號
  python qq_group_file_downloader.py --full-sync               # 全量同步
  python qq_group_file_downloader.py --dir D:\\QQFiles         # 指定下載目錄
        """,
    )
    parser.add_argument("--group", type=str, default=None, help="QQ 群號（覆寫預設值）")
    parser.add_argument("--dir", type=str, default=None, help="本地下載目錄（覆寫預設值）")
    parser.add_argument("--host", type=str, default=None, help="NapCat API 地址（覆寫預設值）")
    parser.add_argument("--token", type=str, default=None, help="API 鑑權 token")
    parser.add_argument("--full-sync", action="store_true", help="全量重新下載（忽略已有檔案）")
    parser.add_argument("--dry-run", action="store_true", help="只掃描不下載，顯示檔案列表")
    parser.add_argument("--scan-retries", type=int, default=None, help="掃描逾時重試次數（覆寫預設 3）")
    parser.add_argument("--scan-interval", type=int, default=None, help="掃描重試間隔秒數（覆寫預設 120）")
    args = parser.parse_args()

    # 合併配置
    config = DEFAULT_CONFIG.copy()
    if args.group: config["group_id"] = args.group
    if args.dir: config["download_dir"] = args.dir
    if args.host: config["napcat_host"] = args.host
    if args.token: config["access_token"] = args.token
    if args.full_sync: config["full_sync"] = True
    if args.scan_retries is not None: config["scan_max_retries"] = args.scan_retries
    if args.scan_interval is not None: config["scan_retry_interval"] = args.scan_interval

    if not config["group_id"]:
        parser.error("請用 --group 或環境變數 QQ_GROUP_ID 指定 QQ 群號")

    # 初始化
    download_dir = config["download_dir"]
    os.makedirs(download_dir, exist_ok=True)
    logger = Logger(log_dir=download_dir)

    logger.info("=" * 60)
    logger.info("QQ 群文件自動下載器 啟動")
    logger.info(f"目標群: {config['group_id']}")
    logger.info(f"下載目錄: {download_dir}")
    logger.info(f"全量模式: {config['full_sync']}")
    logger.info(f"NapCat API: {config['napcat_host']}")
    logger.info("=" * 60)

    # 連接 NapCat
    client = NapCatClient(config, logger)
    login_info = client.get_login_info()
    if login_info.get("retcode") == 0 and login_info.get("data"):
        user_id = login_info["data"].get("user_id", "未知")
        nickname = login_info["data"].get("nickname", "未知")
        logger.info(f"✓ NapCat 連線成功! 登入帳號: {nickname} ({user_id})")
    else:
        logger.warn(f"NapCat 連線異常: {login_info}")

    # 掃描群檔案（遇後端暫時逾時自動重試，2026-08-09 新增）
    scan_max_retries = config.get("scan_max_retries", 3)
    scan_retry_interval = config.get("scan_retry_interval", 120)
    all_files = []
    scan_ok = False
    for attempt in range(1, scan_max_retries + 1):
        scanner = GroupFileScanner(client, config["group_id"], logger)
        try:
            all_files = scanner.scan()
            scan_ok = True
            break
        except ScanError as e:
            if attempt < scan_max_retries:
                logger.warn(f"群檔案掃描失敗（第 {attempt}/{scan_max_retries} 次，推測後端暫時逾時）：{e}；"
                            f"將於 {scan_retry_interval}s 後重試…")
                time.sleep(scan_retry_interval)
            else:
                logger.error(f"群檔案掃描失敗（已重試 {scan_max_retries} 次仍失敗）：{e}")

    if not scan_ok:
        logger.warn("無法取得群檔案清單，跳過本次下載。請稍後手動重跑，或檢查 NapCat 後端是否恢復。")
        return

    if args.dry_run:
        # 只顯示不清單不下載
        logger.info("\n=== Dry Run 模式 — 以下為遠端檔案清單 ===\n")
        total_size = 0
        for fi in all_files:
            sz = fi.get("file_size", 0)
            total_size += sz
            sz_mb = sz / (1024 * 1024)
            logger.info(f"  {fi['path']}{fi['file_name']}  ({sz_mb:.1f} MB) | 上傳者: {fi.get('uploader','?')}")
        logger.info(f"\n合計: {len(all_files)} 個檔案, {total_size / (1024**3):.2f} GB")
        logger.info("=" * 60)
        return

    if not all_files:
        logger.warn("未找到任何群檔案，可能：1) 群沒有群檔案 2) Bot 權限不足 3) 群號錯誤")
        return

    # 下載
    manager = DownloadManager(config, client, logger)
    stats = manager.download_all(all_files)

    # 匯報
    logger.info("\n" + "=" * 60)
    logger.info("下載任務完成！統計如下：")
    logger.info(f"  遠端總檔案數: {stats['total']}")
    logger.info(f"  新下載:        {stats['downloaded']}")
    logger.info(f"  已跳過（已有）: {stats['skipped']}")
    logger.info(f"  失敗:          {stats['failed']}")
    logger.info(f"  總下載量:      {stats['total_bytes'] / (1024**2):.1f} MB")
    if stats["failed_files"]:
        logger.info(f"  失敗清單:      {stats['failed_files']}")
    logger.info("=" * 60)

    # 寫入最後匯報
    report_path = os.path.join(download_dir, f"last_run_{datetime.now():%Y%m%d_%H%M%S}.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"QQ 群文件下載匯報\n")
        f.write(f"時間: {datetime.now():%Y-%m-%d %H:%M:%S}\n")
        f.write(f"群號: {config['group_id']}\n")
        f.write(f"{'='*40}\n")
        f.write(f"遠端總檔案數: {stats['total']}\n")
        f.write(f"新下載: {stats['downloaded']}\n")
        f.write(f"已跳過: {stats['skipped']}\n")
        f.write(f"失敗: {stats['failed']}\n")
        f.write(f"總下載量: {stats['total_bytes'] / (1024**2):.1f} MB\n")
        if stats["failed_files"]:
            f.write(f"\n失敗檔案:\n")
            for fn in stats["failed_files"]:
                f.write(f"  - {fn}\n")


if __name__ == "__main__":
    main()

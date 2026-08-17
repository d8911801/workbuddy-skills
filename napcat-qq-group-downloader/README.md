# NapCat QQ 群文件下載與分類

這個目錄提供可跨 Windows 電腦使用的 WorkBuddy/Codex Skill 與 Python 腳本：

- `SKILL.md`：NapCatQQ / OneBot 11 的登入、分頁、斷點續傳與分類注意事項。
- `scripts/qq_group_file_downloader.py`：增量下載群文件。
- `scripts/classify_group_files.py`：依檔名規則把 staging 檔案複製到電子書庫。

## 安全與固定規則

- Repo 不保存 NapCat token、QQ 群號或任何個人 Windows 路徑。
- 自動下載對單檔設有不可關閉的 100 MiB 上限；大於 100 MiB 的檔案在取得下載 URL 前就跳過。
- 分類預設是 dry-run；確認提案後才使用 `--apply`，而且只複製、不移除 staging 原檔。
- NapCat 的 HTTP API 必須已登入並監聽 `127.0.0.1:3000`。

## 安裝

```powershell
py -m pip install -r requirements.txt
```

## 下載

```powershell
$env:NAPCAT_ACCESS_TOKEN = '<與 NapCat onebot11.json 相同的 token>'
python .\scripts\qq_group_file_downloader.py `
  --group '<QQ 群號>' `
  --dir 'D:\QQ\群文件'
```

也可以使用 `QQ_GROUP_ID`、`QQ_DOWNLOAD_DIR` 環境變數；token 不要提交到 Git。

## 分類

先預覽：

```powershell
python .\scripts\classify_group_files.py `
  --staging 'D:\QQ\群文件' `
  --ebook-root 'D:\電子書庫'
```

確認結果後才正式複製：

```powershell
python .\scripts\classify_group_files.py `
  --staging 'D:\QQ\群文件' `
  --ebook-root 'D:\電子書庫' `
  --apply
```

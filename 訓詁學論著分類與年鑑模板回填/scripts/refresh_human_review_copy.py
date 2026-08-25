#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

from openpyxl import load_workbook


SPECIAL_TITLE_FIXES = {
    272: "《爾雅•釋訓》",
    276: "八十年代的中國訓詁學",
    280: "汲古閣毛氏景鈔本《類篇》",
}


SEQ_273_282_UPDATES = {
    273: {
        "codex": "二（二）2(3) 专书专题",
        "reason": "圍繞《孟子章句》與〈孟子題辭〉作箋釋，屬專書/專篇研究，非版本校勘。",
    },
    274: {
        "codex": "待定",
        "reason": "現僅知題名涉及青銅器「利簋」，未檢得摘要，不硬判。",
        "excerpt": "【補記】整合備註僅能確認題名涉及「利簋」；未檢得正式摘要或可支撐穩定分類的內容介紹。",
    },
    275: {
        "codex": "一（二）总结文献现象，提炼条例或思想",
        "reason": "重點在從訓詁資料歸納音韻現象，並提出對新訓詁學方向的理論性說明。",
    },
    276: {
        "codex": "一（一）董理前人成果，宏观评介理论",
        "reason": "屬「八十年代中國訓詁學」之階段性回顧與綜述，宜入宏觀評介。",
        "excerpt": "【補記】未檢得摘要；依題名判斷，本文應屬八十年代中國訓詁學的回顧性綜述。",
    },
    277: {
        "codex": "一（二）总结文献现象，提炼条例或思想",
        "reason": "題名聚焦「訓詁與句讀」的關係，偏方法/理論辨析。",
        "excerpt": "【補記】未檢得摘要；依題名可判斷為討論訓詁與句讀關係的理論性文章。",
    },
    278: {
        "codex": "待定",
        "reason": "題名過短且疑有截斷，現有線索不足以穩定落槽。",
        "excerpt": "【補記】題名僅見「類稿」，且與來源資訊組合後仍無法確認實際研究主題，待再核。",
        "note": "題名疑不全，待再核。",
    },
    279: {
        "codex": "二（二）2(3) 专书专题",
        "reason": "《類篇》字義研究，依專書優先規則入專書專題。",
    },
    280: {
        "codex": "三（一）1 版本校勘",
        "reason": "題名核心是《類篇》的特定版本「汲古閣毛氏景鈔本」，屬版本研究。",
        "excerpt": "【補記】未檢得摘要；但題名已顯示本文核心在《類篇》版本「汲古閣毛氏景鈔本」。",
        "note": "題名曾截斷，本版按現有線索補足書名號。",
    },
    281: {
        "codex": "一（二）总结文献现象，提炼条例或思想",
        "reason": "核心在「反訓」觀念、舉例與是否存在，屬術語/理論辨析。",
    },
    282: {
        "codex": "五（一）1(1) 辞书出版与编纂理论",
        "reason": "重點落在兩岸詞彙比較與詞典編纂，屬辭書編纂應用。",
        "excerpt": "【補記】與序號253同篇；依題名可直接判斷焦點是詞彙比較如何服務詞典編纂。",
    },
}


def load_trial1_map(path: Path) -> dict[int, dict[str, str]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    result: dict[int, dict[str, str]] = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        try:
            seq = int(row[0])
        except Exception:
            continue
        entry = str(row[1] or "")
        parts = [p.strip() for p in entry.split(" / ")]
        year = parts[0] if len(parts) >= 1 else ""
        author = parts[1] if len(parts) >= 2 else ""
        title = parts[2] if len(parts) >= 3 else ""
        source = parts[3] if len(parts) >= 4 else ""
        issue = parts[4] if len(parts) >= 5 else ""
        pages = parts[5] if len(parts) >= 6 else ""
        result[seq] = {
            "year": year,
            "author": author,
            "title": title,
            "source": source,
            "issue": issue,
            "pages": pages,
        }
    return result


def load_trial2_source_map(path: Path) -> dict[int, dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    result: dict[int, dict[str, str]] = {}
    for item in data:
        seq = int(item["序號"])
        year = str(item.get("年份") or "")
        author = str(item.get("作者") or "")
        title = str(item.get("題名") or "")
        source = str(item.get("來源") or "")
        issue_parts = []
        if item.get("卷期"):
            issue_parts.append(str(item["卷期"]))
        if item.get("月份"):
            issue_parts.append(str(item["月份"]))
        issue = " / ".join(issue_parts)
        pages = str(item.get("頁碼") or "")
        result[seq] = {
            "year": year,
            "author": author,
            "title": title,
            "source": source,
            "issue": issue,
            "pages": pages,
        }
    return result


def is_suspicious_title(title: str) -> bool:
    title = (title or "").strip()
    if not title:
        return True
    if len(title) <= 2:
        return True
    if title.count("《") > title.count("》"):
        return True
    if title.count("〈") > title.count("〉"):
        return True
    return False


def apply_title_fix(seq: int, title: str) -> str:
    if seq in SPECIAL_TITLE_FIXES:
        return SPECIAL_TITLE_FIXES[seq]
    title = (title or "").strip()
    if title.startswith("《《") and "》" in title:
        title = title.replace("《《", "《", 1)
    if title.startswith("〈〈") and "〉" in title:
        title = title.replace("〈〈", "〈", 1)
    return title


def parse_inline_entry(entry: str) -> dict[str, str]:
    entry = (entry or "").strip()
    if not entry:
        return {"year": "", "author": "", "title": "", "source": ""}

    m = re.match(
        r"^(?P<year>\d{4})\s+(?P<author>\S+?)\s+(?P<title>.+?)(?:\s+\((?P<source>[^()]*)\))?$",
        entry,
    )
    if not m:
        return {"year": "", "author": "", "title": entry, "source": ""}

    title = (m.group("title") or "").strip()
    source = (m.group("source") or "").strip()
    title = apply_title_fix(-1, title)
    return {
        "year": (m.group("year") or "").strip(),
        "author": (m.group("author") or "").strip(),
        "title": title,
        "source": source,
    }


def should_delete_row(seq: int, row_values: list[object]) -> bool:
    title = str(row_values[3] or "")
    source = str(row_values[4] or "")
    final_cls = str(row_values[9] or "")
    reason = str(row_values[10] or "")
    note = str(row_values[11] or "")
    raw_entry = str(row_values[16] or "")
    text = " | ".join([title, source, final_cls, reason, note, raw_entry])
    if "本條刪除" in text or "删除" in text:
        return True
    if "香港" in text:
        return True
    return False


def refresh_workbook(
    original_xlsx: Path,
    output_xlsx: Path,
    trial1_xlsx: Path,
    trial2_source_json: Path,
) -> None:
    trial1_map = load_trial1_map(trial1_xlsx)
    trial2_map = load_trial2_source_map(trial2_source_json)
    meta_map = {**trial1_map, **trial2_map}

    shutil.copy2(original_xlsx, output_xlsx)
    wb = load_workbook(output_xlsx)
    ws = wb["分類覆核表"]

    delete_rows: list[int] = []

    for row_idx in range(2, ws.max_row + 1):
        seq_value = ws.cell(row_idx, 1).value
        try:
            seq = int(seq_value)
        except Exception:
            continue

        raw_entry_cell = str(ws.cell(row_idx, 17).value or "").strip()
        inline = parse_inline_entry(raw_entry_cell)

        if seq in meta_map:
            meta = meta_map[seq]
            ws.cell(row_idx, 2).value = meta["year"] or inline["year"] or ws.cell(row_idx, 2).value
            ws.cell(row_idx, 3).value = meta["author"] or inline["author"] or ws.cell(row_idx, 3).value
            ws.cell(row_idx, 4).value = apply_title_fix(seq, meta["title"] or inline["title"] or ws.cell(row_idx, 4).value)
            ws.cell(row_idx, 5).value = meta["source"] or inline["source"] or ws.cell(row_idx, 5).value
            if meta["issue"]:
                ws.cell(row_idx, 6).value = meta["issue"]
            if meta["pages"]:
                ws.cell(row_idx, 7).value = meta["pages"]
        else:
            if inline["year"]:
                ws.cell(row_idx, 2).value = inline["year"]
            if inline["author"]:
                ws.cell(row_idx, 3).value = inline["author"]
            if inline["title"]:
                ws.cell(row_idx, 4).value = apply_title_fix(seq, inline["title"])
            if inline["source"]:
                ws.cell(row_idx, 5).value = inline["source"]

        corrected_title = str(ws.cell(row_idx, 4).value or "").strip()
        if is_suspicious_title(corrected_title):
            current_note = str(ws.cell(row_idx, 12).value or "").strip()
            if "題名疑不全" not in current_note:
                ws.cell(row_idx, 12).value = (
                    f"{current_note}；題名疑不全，待再核。".strip("；")
                    if current_note
                    else "題名疑不全，待再核。"
                )

        if seq in SEQ_273_282_UPDATES:
            update = SEQ_273_282_UPDATES[seq]
            ws.cell(row_idx, 9).value = update["codex"]
            ws.cell(row_idx, 11).value = update["reason"]
            if update.get("excerpt") and not ws.cell(row_idx, 8).value:
                ws.cell(row_idx, 8).value = update["excerpt"]
            if update.get("note"):
                current_note = str(ws.cell(row_idx, 12).value or "").strip()
                if update["note"] not in current_note:
                    ws.cell(row_idx, 12).value = (
                        f"{current_note}；{update['note']}".strip("；")
                        if current_note
                        else update["note"]
                    )

        row_values = [ws.cell(row_idx, c).value for c in range(1, 22)]
        if should_delete_row(seq, row_values):
            delete_rows.append(row_idx)

    for row_idx in reversed(delete_rows):
        ws.delete_rows(row_idx, 1)

    wb.save(output_xlsx)


def main() -> None:
    parser = argparse.ArgumentParser(description="從最新人類判讀版生成整理後副本。")
    parser.add_argument("original_xlsx", type=Path)
    parser.add_argument("output_xlsx", type=Path)
    parser.add_argument("trial1_xlsx", type=Path)
    parser.add_argument("trial2_source_json", type=Path)
    args = parser.parse_args()

    refresh_workbook(
        original_xlsx=args.original_xlsx,
        output_xlsx=args.output_xlsx,
        trial1_xlsx=args.trial1_xlsx,
        trial2_source_json=args.trial2_source_json,
    )


if __name__ == "__main__":
    main()

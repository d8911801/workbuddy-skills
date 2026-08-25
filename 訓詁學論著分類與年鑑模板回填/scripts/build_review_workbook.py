#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""從訓詁學整合主表生成較適合人工判讀的分類覆核表。

用法:
  python build_review_workbook.py <輸入xlsx> <輸出xlsx>

說明:
  - 讀取資料庫基礎表第一張工作表
  - 將原始條目拆成獨立欄位：年份、作者、題名、刊名/出版者、期卷/日期、頁碼
  - 產生 Codex 建議分類與人工最終分類下拉欄
  - 將補充性欄位預設隱藏，讓人類先看最需要判斷的資訊
  - 不覆寫來源檔
"""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation


SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
SLOT_FILE = SKILL_DIR / "assets" / "slot_options.txt"


FALLBACK_SLOTS = [
    "一（一）董理前人成果，宏观评介理论",
    "一（二）总结文献现象，提炼条例或思想",
    "二（一）1(1) 疑难词训释",
    "二（一）1(2) 俗写词或俗语词训释等",
    "二（一）2(1) 系统性的词义演变",
    "二（一）2(2) 具体词语的形义演变",
    "二（一）3(1) 方言词整理研究",
    "二（一）3(2) 新词、常用词溯源或辨正",
    "二（一）4 传世文献与出土文献互参训释",
    "二（二）1(1) 疑难字训释考辨",
    "二（二）1(2) 俗字、俗体字",
    "二（二）2(1) 句段篇章",
    "二（二）2(2) 综合训释",
    "二（二）2(3) 专书专题",
    "二（二）3(1) 考察分布法或交叉学科视角",
    "二（二）3(2) 词类研究",
    "二（二）3(3) 词语结构或句子结构",
    "二（二）4 传世文献与出土文献结合训释",
    "三（一）1 版本校勘",
    "三（一）2 勘误研究",
    "三（一）3 异文研究",
    "三（二）1 古籍整理",
    "三（二）2 名物考辨",
    "三（三）1 古代汉语教学",
    "三（三）2 中小学语文教学",
    "三（三）3 汉语国际教育",
    "三（三）4 通识科普",
    "四（一）1 经学与训诂学",
    "四（一）2 哲学与训诂学",
    "四（二）1 佛经类",
    "四（二）2 道经类",
    "四（二）3 伊经类",
    "四（二）4 域外汉籍类",
    "四（三）1 中医文献",
    "四（三）2 文学文献",
    "五（一）1(1) 辞书出版与编纂理论",
    "五（一）1(2) 《汉语大字典》",
    "五（一）1(3) 《汉语大词典》",
    "五（一）2(1) 历代辞书",
    "五（一）2(2) 辞书评述",
    "五（一）2(3) 数字人文",
    "五（二）1 时人书评",
    "五（二）2 商榷争鸣",
]


TRAD_MAP = str.maketrans(
    {
        "訓": "训",
        "詁": "诂",
        "學": "学",
        "論": "论",
        "書": "书",
        "經": "经",
        "傳": "传",
        "說": "说",
        "釋": "释",
        "詞": "词",
        "義": "义",
        "聲": "声",
        "註": "注",
        "類": "类",
        "體": "体",
        "綜": "综",
        "變": "变",
        "廣": "广",
        "爾": "尔",
        "禮": "礼",
        "語": "语",
        "辭": "辞",
        "醫": "医",
        "異": "异",
        "點": "点",
        "標": "标",
        "際": "际",
        "簡": "简",
        "莊": "庄",
        "儀": "仪",
        "漢": "汉",
        "錄": "录",
        "讀": "读",
        "評": "评",
        "後": "后",
        "複": "复",
        "關": "关",
    }
)


CLASSIC_KEYWORDS = [
    "尔雅",
    "说文解字",
    "说文",
    "方言",
    "释名",
    "广雅",
    "左传",
    "诗经",
    "尚书",
    "周礼",
    "仪礼",
    "礼记",
    "论语",
    "孟子",
    "老子",
    "庄子",
    "荀子",
    "韩非子",
    "楚辞",
    "文选",
    "玉篇",
    "经典释文",
    "史记",
    "汉书",
    "水经注",
    "毛诗",
]


OUTPUT_HEADERS = [
    "序號",
    "出版年份",
    "作者",
    "題名",
    "刊名/出版者",
    "期卷/日期",
    "頁碼",
    "可用內容摘錄",
    "Codex建議分類",
    "人工最終分類",
    "建議依據",
    "人工覆核註記",
    "是否找到PDF",
    "主要材料類型",
    "公開補錄_材料類型",
    "原資料_材料類型",
    "原始條目",
    "資料來源批次",
    "來源網址",
    "PDF絕對路徑",
    "原資料_備註",
]


HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FILL = PatternFill("solid", fgColor="FCE4D6")
EXCERPT_FILL = PatternFill("solid", fgColor="FFF2CC")
SUGGEST_FILL = PatternFill("solid", fgColor="DDEBF7")
FINAL_FILL = PatternFill("solid", fgColor="E2F0D9")
META_FILL = PatternFill("solid", fgColor="F2F2F2")
WRAP_TOP = Alignment(wrap_text=True, vertical="top")
HEADER_ALIGN = Alignment(horizontal="center", vertical="center")


def load_slots() -> list[str]:
    if SLOT_FILE.exists():
        return [line.strip() for line in SLOT_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    return FALLBACK_SLOTS


def normalize_text(text: str | None) -> str:
    if not text:
        return ""
    text = str(text).translate(TRAD_MAP)
    text = text.replace("〈", "《").replace("〉", "》")
    text = text.replace("“", "\"").replace("”", "\"")
    text = re.sub(r"\s+", "", text.lower())
    return text


def parse_entry(entry: str | None) -> dict[str, str]:
    if not entry:
        return {
            "year": "",
            "author": "",
            "title": "",
            "source": "",
            "issue_date": "",
            "pages": "",
        }

    parts = [p.strip() for p in str(entry).split(" / ")]
    year = parts[0] if len(parts) >= 1 else ""
    author = parts[1] if len(parts) >= 2 else ""
    title = parts[2] if len(parts) >= 3 else str(entry)
    rest = parts[3:] if len(parts) >= 4 else []

    pages = ""
    issue_date = ""

    if rest and re.search(r"(?:^p?\d+[-–—~]\d+$|^p?\d+$|頁|pp?\.)", rest[-1], re.I):
        pages = rest.pop()

    if rest and re.search(r"(期|卷|號|月|年|No\.?|第.+期|\d{4}[./-]\d{1,2})", rest[-1], re.I):
        issue_date = rest.pop()

    source = " / ".join(rest)
    return {
        "year": year,
        "author": author,
        "title": title,
        "source": source,
        "issue_date": issue_date,
        "pages": pages,
    }


def best_excerpt(row_map: dict[str, object]) -> str:
    for key in (
        "公開補錄_正式摘要原文",
        "公開補錄_疑似同文異版可參照摘要",
        "原資料_內容原文",
    ):
        value = row_map.get(key)
        if value:
            return str(value).strip()
    return ""


def best_url(row_map: dict[str, object]) -> str:
    for key in ("公開補錄_來源網址", "原資料_來源網址", "PDF來源網址"):
        value = row_map.get(key)
        if value:
            return str(value).strip()
    return ""


def primary_material_type(row_map: dict[str, object]) -> str:
    return str(
        row_map.get("公開補錄_材料類型")
        or row_map.get("原資料_材料類型")
        or ""
    ).strip()


def has_any(text: str, keywords: list[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def classify(title: str, excerpt: str, raw_entry: str) -> tuple[str, str]:
    text = normalize_text(" ".join([title, excerpt, raw_entry]))

    if not text:
        return "待定", "無可用題名或內容線索"

    if re.search(r"(读|讀).{0,8}(后记|後記)", title) or re.search(r"[评評][《<]", title):
        return "五（二）1 时人书评", "書評優先規則"

    if has_any(text, ["汉语大字典"]):
        return "五（一）1(2) 《汉语大字典》", "辭書專項：漢語大字典"
    if has_any(text, ["汉语大词典"]):
        return "五（一）1(3) 《汉语大词典》", "辭書專項：漢語大詞典"
    if has_any(text, ["辞书", "词典", "字典", "辞典"]):
        if has_any(text, ["数字", "数据库", "语料库"]):
            return "五（一）2(3) 数字人文", "辭書/資料庫/數位人文"
        if has_any(text, ["编纂", "编写", "出版", "编修"]):
            return "五（一）1(1) 辞书出版与编纂理论", "辭書編纂或出版"
        if has_any(text, ["评述", "评介", "评论", "考评"]):
            return "五（一）2(2) 辞书评述", "辭書評述"
        return "五（一）2(1) 历代辞书", "辭書研究"

    if has_any(text, ["古代汉语教学", "中小学语文", "汉语国际教育", "对外汉语", "语文教学", "教学", "教材", "课程", "通识", "科普"]):
        if has_any(text, ["中小学", "语文教学"]):
            return "三（三）2 中小学语文教学", "教學關鍵詞"
        if has_any(text, ["国际教育", "对外汉语"]):
            return "三（三）3 汉语国际教育", "教學關鍵詞"
        if has_any(text, ["通识", "科普"]):
            return "三（三）4 通识科普", "教學關鍵詞"
        return "三（三）1 古代汉语教学", "教學關鍵詞"

    if has_any(text, ["版本", "版刻", "校勘", "勘误", "勘誤", "异文", "異文", "点校", "點校", "辑佚", "輯佚", "古籍整理", "整理"]):
        if has_any(text, ["版本", "版刻", "校勘"]):
            return "三（一）1 版本校勘", "版本/校勘關鍵詞"
        if has_any(text, ["勘误", "勘誤"]):
            return "三（一）2 勘误研究", "勘誤關鍵詞"
        if has_any(text, ["异文", "異文"]):
            return "三（一）3 异文研究", "異文關鍵詞"
        return "三（二）1 古籍整理", "古籍整理關鍵詞"

    if has_any(text, ["名物", "制度", "礼制", "禮制", "器物", "典章", "服饰", "服飾", "车马", "車馬"]):
        return "三（二）2 名物考辨", "名物/制度考辨"

    if has_any(text, ["佛经", "佛典", "梵文", "僧", "佛教"]):
        return "四（二）1 佛经类", "佛經或佛典關鍵詞"
    if has_any(text, ["道经", "道藏", "道教"]):
        return "四（二）2 道经类", "道經或道藏關鍵詞"
    if has_any(text, ["伊经", "伊斯兰", "回回", "阿拉伯文"]):
        return "四（二）3 伊经类", "伊斯蘭文獻關鍵詞"
    if has_any(text, ["域外汉籍", "日本汉籍", "朝鲜汉籍", "韩国汉籍", "越南汉籍"]):
        return "四（二）4 域外汉籍类", "域外漢籍關鍵詞"
    if has_any(text, ["中医", "医籍", "本草", "伤寒", "内经", "脉经"]):
        return "四（三）1 中医文献", "中醫文獻關鍵詞"

    if has_any(text, CLASSIC_KEYWORDS):
        return "二（二）2(3) 专书专题", "專書優先規則"

    if has_any(text, ["经学", "经义", "经注", "章句", "小学与经学"]):
        return "四（一）1 经学与训诂学", "經學關鍵詞"
    if has_any(text, ["哲学", "义理", "玄学", "儒家", "道家", "诠释传统", "詮釋傳統"]):
        return "四（一）2 哲学与训诂学", "哲學/義理關鍵詞"
    if has_any(text, ["文学", "诗学", "词学", "小说", "戏曲", "賦", "詩話"]):
        return "四（三）2 文学文献", "文學文獻關鍵詞"

    if has_any(text, ["训诂述略", "训诂简论", "训诂概论", "训诂学", "新训诂", "訓詁與翻譯", "思维形式", "思維形式"]):
        return "一（二）总结文献现象，提炼条例或思想", "訓詁理論/方法題名"
    if has_any(text, ["训诂学史", "训诂史", "学术史", "學術史", "名家", "概况", "概況", "综论", "綜論", "通论", "通論", "回顾", "回顧", "评介", "評介"]):
        return "一（一）董理前人成果，宏观评介理论", "通論/學史綜述"
    if has_any(text, ["理论", "理論", "方法", "条例", "條例", "术语", "術語", "体式", "體式", "凡例", "因声求义", "因聲求義", "右文说", "右文說", "声训", "聲訓"]):
        return "一（二）总结文献现象，提炼条例或思想", "理論/方法關鍵詞"

    if has_any(text, ["代词", "代詞", "虚词", "虛詞", "介词", "介詞", "助词", "助詞", "否定词", "否定詞", "疑问代词", "疑問代詞", "询问代词", "詢問代詞"]):
        return "二（二）3(2) 词类研究", "代詞/虛詞/詞類關鍵詞"
    if has_any(text, ["俗字", "俗体字", "俗體字", "古今字"]):
        return "二（二）1(2) 俗字、俗体字", "俗字/古今字關鍵詞"
    if has_any(text, ["别字", "別字", "错字", "錯字", "古字", "孳乳", "六书", "六書", "文字构造", "文字構造"]):
        return "二（二）1(1) 疑难字训释考辨", "文字/別字/六書關鍵詞"
    if has_any(text, ["通假", "假借", "异体字", "異體字", "字形", "字义", "字義", "文字考释", "文字考釋", "考字", "释字", "釋字"]):
        return "二（二）1(1) 疑难字训释考辨", "疑難字/通假/字義關鍵詞"

    if has_any(text, ["句法", "句式", "句子结构", "句子結構", "词语结构", "詞語結構"]):
        return "二（二）3(3) 词语结构或句子结构", "句法或結構關鍵詞"
    if has_any(text, ["语法", "語法", "词类", "詞類", "虚词", "虛詞", "介词", "介詞", "连词", "連詞", "助词", "助詞"]):
        return "二（二）3(2) 词类研究", "語法/詞類關鍵詞"
    if has_any(text, ["语境", "語境", "篇章", "句段", "断句", "斷句", "标点", "標點", "文例"]):
        return "二（二）2(1) 句段篇章", "句段/篇章/語境關鍵詞"
    if has_any(text, ["综合训释", "綜合訓釋", "综合释义", "綜合釋義"]):
        return "二（二）2(2) 综合训释", "綜合訓釋關鍵詞"

    if has_any(text, ["传世文献", "出土文献", "简帛", "簡帛", "互参", "互參"]):
        return "二（二）4 传世文献与出土文献结合训释", "出土/傳世互參關鍵詞"
    if has_any(text, ["方言"]):
        return "二（一）3(1) 方言词整理研究", "方言關鍵詞"
    if has_any(text, ["新词", "新詞", "常用词", "常用詞", "溯源", "辨正"]):
        return "二（一）3(2) 新词、常用词溯源或辨正", "溯源/辨正關鍵詞"
    if has_any(text, ["系统", "系統", "词义演变", "詞義演變", "词义史", "詞義史"]):
        return "二（一）2(1) 系统性的词义演变", "系統性詞義演變"
    if has_any(text, ["引申", "义变", "義變", "形义演变", "形義演變"]):
        return "二（一）2(2) 具体词语的形义演变", "具體詞義/形義演變"
    if has_any(text, ["语词", "語詞", "询问", "詢問"]) and has_any(text, ["词", "詞"]):
        return "二（一）1(1) 疑难词训释", "語詞/詢問詞關鍵詞"
    if has_any(text, ["同义词", "同義詞", "反义词", "反義詞", "词义", "詞義", "辨义", "辨義", "释义", "釋義", "义界", "義界", "联绵词", "聯綿詞", "成语", "成語", "俗语", "俗語", "谚语", "諺語"]):
        return "二（一）1(1) 疑难词训释", "詞義/同反義/俗語關鍵詞"
    if has_any(text, ["词源", "詞源", "语源", "語源", "声训", "聲訓", "因声求义", "因聲求義", "同源词", "同源詞"]):
        if has_any(text, ["方法", "理论", "理論", "考论", "考論"]):
            return "一（二）总结文献现象，提炼条例或思想", "語源/聲訓方法論"
        return "二（一）3(1) 方言词整理研究", "語源/聲訓詞源線索"

    if has_any(text, ["文字", "中國文字", "中国文字"]):
        return "二（二）1(1) 疑难字训释考辨", "文字學題名線索"

    return "待定", "題名與摘要線索不足，保留人工判斷"


def estimate_lines(text: object, approx_chars_per_line: int) -> int:
    if not text:
        return 1
    content = str(text).splitlines() or [""]
    total = 0
    for chunk in content:
        total += max(1, math.ceil(len(chunk) / max(1, approx_chars_per_line)))
    return total


def set_row_heights(ws) -> None:
    approx = {
        4: 18,   # 題名
        5: 18,   # 刊名/出版者
        8: 30,   # 摘錄
        9: 16,   # Codex建議
        10: 16,  # 人工最終
        11: 18,  # 建議依據
    }
    for row_idx in range(2, ws.max_row + 1):
        lines = 1
        for col_idx, chars in approx.items():
            lines = max(lines, estimate_lines(ws.cell(row_idx, col_idx).value, chars))
        ws.row_dimensions[row_idx].height = min(96, max(24, 18 * lines))
    ws.row_dimensions[1].height = 30


def style_sheet(ws) -> None:
    widths = {
        1: 7,    # 序號
        2: 8,    # 年份
        3: 12,   # 作者
        4: 34,   # 題名
        5: 24,   # 刊名/出版者
        6: 12,   # 期卷/日期
        7: 10,   # 頁碼
        8: 54,   # 摘錄
        9: 24,   # Codex 建議
        10: 24,  # 人工最終
        11: 20,  # 依據
        12: 20,  # 覆核註記
        13: 9,   # PDF
        14: 12,  # 主要材料類型
        15: 12,
        16: 12,
        17: 48,
        18: 12,
        19: 26,
        20: 26,
        21: 40,
    }

    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = HEADER_ALIGN

    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP_TOP

    # 主要判讀欄位上色
    for col in ("D", "E"):
        for cell in ws[col][1:]:
            cell.fill = TITLE_FILL
    for cell in ws["H"][1:]:
        cell.fill = EXCERPT_FILL
    for col in ("I", "K"):
        for cell in ws[col][1:]:
            cell.fill = SUGGEST_FILL
    for col in ("J", "L"):
        for cell in ws[col][1:]:
            cell.fill = FINAL_FILL
    for col in ("M", "N", "O", "P"):
        for cell in ws[col][1:]:
            cell.fill = META_FILL

    # 隱藏次要欄位，保留主要判讀面板
    for col_idx in range(15, 22):
        ws.column_dimensions[get_column_letter(col_idx)].hidden = True

    set_row_heights(ws)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ws.max_column)}{ws.max_row}"
    ws.sheet_view.zoomScale = 90
    ws.sheet_view.zoomScaleNormal = 90


def build_workbook(input_xlsx: Path, output_xlsx: Path) -> None:
    slots = load_slots()
    src_wb = load_workbook(input_xlsx, read_only=True)
    src_ws = src_wb[src_wb.sheetnames[0]]
    headers = [c.value for c in next(src_ws.iter_rows(min_row=1, max_row=1))]
    index = {h: i for i, h in enumerate(headers)}

    wb = Workbook()
    ws = wb.active
    ws.title = "分類覆核表"
    ws.append(OUTPUT_HEADERS)

    for row in src_ws.iter_rows(min_row=2, values_only=True):
        row_map = {h: row[i] if i < len(row) else None for h, i in index.items()}
        raw_entry = row_map.get("原始條目")
        details = parse_entry(raw_entry)

        try:
            year_num = int(str(details["year"]))
        except Exception:
            year_num = None

        if year_num is not None and year_num >= 2000:
            continue

        excerpt = best_excerpt(row_map)
        suggestion, reason = classify(details["title"], excerpt, str(raw_entry or ""))

        output_row = [
            row_map.get("序號"),
            details["year"],
            details["author"],
            details["title"],
            details["source"],
            details["issue_date"],
            details["pages"],
            excerpt,
            suggestion,
            suggestion if suggestion != "待定" else "",
            reason,
            "",
            row_map.get("是否找到PDF"),
            primary_material_type(row_map),
            row_map.get("公開補錄_材料類型"),
            row_map.get("原資料_材料類型"),
            raw_entry,
            row_map.get("資料來源批次"),
            best_url(row_map),
            row_map.get("PDF絕對路徑"),
            row_map.get("原資料_備註"),
        ]
        ws.append(output_row)

    style_sheet(ws)

    option_sheet = wb.create_sheet("Slot選項")
    for idx, slot in enumerate(slots, start=1):
        option_sheet.cell(row=idx, column=1, value=slot)
    option_sheet.sheet_state = "hidden"

    guide = wb.create_sheet("使用說明")
    guide["A1"] = "此檔為人類判讀版分類覆核表，不是資料庫基礎表。"
    guide["A2"] = "已把原始條目拆成獨立欄位：年份、作者、題名、刊名/出版者、期卷/日期、頁碼。"
    guide["A3"] = "請優先看：題名、可用內容摘錄、Codex建議分類，再在「人工最終分類」欄修改。"
    guide["A4"] = "第 O 欄之後為補充欄，已預設隱藏；需要時再取消隱藏即可。"
    guide["A5"] = f"來源檔：{input_xlsx}"
    guide["A6"] = "分類體系：中國訓詁學研究年鑑 43 槽"
    guide["A7"] = "skill：C:\\Users\\d8911\\.codex\\skills\\訓詁學論著分類與年鑑模板回填"
    guide.column_dimensions["A"].width = 120
    for cell in guide["A"]:
        cell.alignment = WRAP_TOP

    last_row = ws.max_row
    dv = DataValidation(
        type="list",
        formula1=f"=Slot選項!$A$1:$A${len(slots)}",
        allow_blank=True,
    )
    dv.error = "請從下拉選單中選擇分類。"
    dv.errorTitle = "分類錯誤"
    dv.prompt = "可保留 Codex 建議，或改選更合適的分類。"
    dv.promptTitle = "人工最終分類"
    ws.add_data_validation(dv)
    dv.add(f"$J$2:$J${last_row}")

    output_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_xlsx)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_xlsx", help="整合主表 xlsx")
    parser.add_argument("output_xlsx", help="輸出的分類覆核表 xlsx")
    args = parser.parse_args()
    build_workbook(Path(args.input_xlsx), Path(args.output_xlsx))


if __name__ == "__main__":
    main()

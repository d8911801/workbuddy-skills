#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""给对应表的「最终槽」栏加 43 选项 Excel 下拉选单。

用法:
  python make_dropdown.py <输入xlsx> <输出xlsx> [列字母=G] [slot_options.txt]

- 列字母: 默认 G（第 7 栏），即「最终槽」栏。
- slot_options.txt: 默认读取本技能 assets/slot_options.txt；也可自指定。
"""
import sys, os
from openpyxl import load_workbook
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OPT = os.path.join(HERE, "..", "assets", "slot_options.txt")

# 内联兜底（万一 slot_options.txt 不存在）
FALLBACK = [
    "一（一）董理前人成果，宏观评介理论",
    "一（二）总结文献现象，提炼条例或思想",
    "二（一）1(1) 疑难词训释", "二（一）1(2) 俗写词或俗语词训释等",
    "二（一）2(1) 系统性的词义演变", "二（一）2(2) 具体词语的形义演变",
    "二（一）3(1) 方言词整理研究", "二（一）3(2) 新词、常用词溯源或辨正",
    "二（一）4 传世文献与出土文献互参训释",
    "二（二）1(1) 疑难字训释考辨", "二（二）1(2) 俗字、俗体字",
    "二（二）2(1) 句段篇章", "二（二）2(2) 综合训释", "二（二）2(3) 专书专题",
    "二（二）3(1) 考察分布法或交叉学科视角", "二（二）3(2) 词类研究", "二（二）3(3) 词语结构或句子结构",
    "二（二）4 传世文献与出土文献结合训释",
    "三（一）1 版本校勘", "三（一）2 勘误研究", "三（一）3 异文研究",
    "三（二）1 古籍整理", "三（二）2 名物考辨",
    "三（三）1 古代汉语教学", "三（三）2 中小学语文教学", "三（三）3 汉语国际教育", "三（三）4 通识科普",
    "四（一）1 经学与训诂学", "四（一）2 哲学与训诂学",
    "四（二）1 佛经类", "四（二）2 道经类", "四（二）3 伊经类", "四（二）4 域外汉籍类",
    "四（三）1 中医文献", "四（三）2 文学文献",
    "五（一）1(1) 辞书出版与编纂理论", "五（一）1(2) 《汉语大字典》", "五（一）1(3) 《汉语大词典》",
    "五（一）2(1) 历代辞书", "五（一）2(2) 辞书评述", "五（一）2(3) 数字人文",
    "五（二）1 时人书评", "五（二）2 商榷争鸣",
]

def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    src = sys.argv[1]
    dst = sys.argv[2]
    col = sys.argv[3] if len(sys.argv) > 3 else "G"
    opt_file = sys.argv[4] if len(sys.argv) > 4 else DEFAULT_OPT

    if os.path.exists(opt_file):
        with open(opt_file, encoding="utf-8") as f:
            options = [l.strip() for l in f if l.strip()]
    else:
        options = FALLBACK
    print(f"Slot options loaded: {len(options)}")

    wb = load_workbook(src)
    opt_name = "Slot選項"
    if opt_name in wb.sheetnames:
        del wb[opt_name]
    ws_opt = wb.create_sheet(opt_name)
    for i, opt in enumerate(options, 1):
        ws_opt.cell(row=i, column=1, value=opt)
    ws_opt.column_dimensions["A"].width = 42

    ws = wb.active
    last_row = ws.max_row
    dv_range = f"${col}$2:${col}${last_row}"

    # 清掉旧 DV 再挂新的
    ws.data_validations.dataValidation.clear()
    dv = DataValidation(type="list", formula1=f"={opt_name}!$A$1:$A${len(options)}", allow_blank=True)
    dv.error = "请从下拉列表中选择模板 slot"
    dv.errorTitle = "分类错误"
    dv.prompt = "请在下拉列表中选择该条目应归入的模板 slot"
    dv.promptTitle = "模板分类选择"
    ws.add_data_validation(dv)
    dv.add(dv_range)

    wb.save(dst)
    print(f"Saved: {dst}")
    print(f"Dropdown applied to: {dv_range}")

if __name__ == "__main__":
    main()

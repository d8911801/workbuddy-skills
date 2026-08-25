# -*- coding: utf-8 -*-
"""
死亡書社1群 群檔 -> 電子書（gp22）自動分類器

設計：
- 只對照「檔名關鍵字」做分類（下載當下無法讀 PDF 內容）。
- COPY 模式：把 staging 裡的群檔「複製」進電子書對應子類；
  原始鏡像留在 staging 不動，以確保每日增量下載機制不受影響、且可還原。
- 信心 >= CONF_THRESHOLD 的檔 -> 複製進電子書；否則留在 staging（紀錄為待複核）。
- dry-run（預設）只印出歸類提案，不動任何檔；--apply 才真的複製。

用法：
  python classify_group_files.py            # dry-run，印提案
  python classify_group_files.py --apply    # 正式複製
"""

import os
import re
import shutil
import sys
import argparse

# 題名正規化（與下載器一致）：剝除尾部複製尾碼 _2 / (2) / 副本
_SUFFIX_RE = re.compile(r'(?:_\d+|[（(]\d+[)）]|副本)$')

def norm_title(name: str) -> str:
    base = os.path.splitext(name)[0]
    prev = None
    while prev != base:
        prev = base
        base = _SUFFIX_RE.sub('', base)
    return base.strip().lower()

STAGING = os.environ.get("QQ_STAGING_DIR", os.path.join(os.getcwd(), "qq_group_files"))
EBOOK_ROOT = os.environ.get("EBOOK_LIBRARY_ROOT", os.path.join(os.getcwd(), "ebook_library"))

# 低於此信心值的檔留在 staging（待複核），不進電子書
CONF_THRESHOLD = 0.85

# 內部檔案（永遠跳過，不參與分類）
SKIP_NAMES = {"download_state.json"}
SKIP_SUFFIX = (".log", ".txt", ".excluded")
# 自動同步排除清單（與下載器 exclude_file_names 對應）：這些檔不進電子書，改桌面 QQ 手動處理
EXCLUDE_NAMES = {
    "2022-上博楚竹书哲学文献研究(文字版).pdf",
}
# last_run_*.txt 是下載器產生的紀錄，跳過
SKIP_RE = re.compile(r"^(last_run_|qq_download_).*")

# 分類規則：(正則, 電子書相對路徑, 信心值)
# 順序即優先級（前面的先命中即採用），因此把「更專特指涉」的放前面。
RULES = [
    (r"金文",                       r"5.語言文字學\文字學\金文",                0.95),
    (r"甲骨",                       r"5.語言文字學\文字學\甲骨文",              0.95),
    (r"戰國文字|戰國楚|楚簡|楚竹書", r"5.語言文字學\文字學\戰國文字",            0.90),
    (r"說文",                       r"5.語言文字學\文字學\說文相關",            0.90),
    (r"篆",                         r"5.語言文字學\文字學\文字學理論",          0.70),
    (r"文字學|文字理論|構形",        r"5.語言文字學\文字學\文字學理論",          0.85),
    (r"通假",                       r"5.語言文字學\訓詁學",                    0.90),
    (r"訓詁",                       r"5.語言文字學\訓詁學",                    0.90),
    (r"同源詞大典|漢語同源詞大典|汉语同源词大典", r"5.語言文字學\詞匯學",        0.90),
    (r"同源",                       r"5.語言文字學\訓詁學",                    0.80),
    (r"聲韻|音韻|上古音|古音|音系|語音|讀音", r"5.語言文字學\聲韻學",          0.90),
    (r"詞匯|詞彙|核心詞|核心词|詞典|詞典|同義詞|類義", r"5.語言文字學\詞匯學",    0.90),
    (r"語法",                       r"5.語言文字學\語法學",                    0.90),
    (r"出土文獻|出土文献",           r"6.出土文獻",                             0.90),
    (r"出土文献综合研究集刊|古文字研究|中国文字|文献语言学|战国文字研究|研究集刊",
                                  r"5.語言文字學\集刊",                        0.85),
    (r"研討會|會議論文集|學術研討會|國際學術研討會|研讨会|学术研讨会",
                                  r"5.語言文字學\學術研討會論文集",            0.80),
    (r"文物|青銅|畫像|画像|考古|尋珍|寻珍|墓葬|漢墓|汉墓|金石", r"8.文物收藏",    0.85),
    (r"秦漢文字|秦文字|漢文字|秦以後文字|秦汉文字",
                                  r"5.語言文字學\文字學\秦以後文字研究",        0.85),
    (r"索引|引得|論著索引|论著索引",  r"11.引得巿相关",                          0.85),
    (r"秦史|先秦|漢史|華夷|华夷|民族|戎族|兩周|两周|周史|秦漢|秦汉|秦文化",
                                  r"2.史部",                                  0.85),
    (r"春秋|左傳|左氏|詩經|易經|周易|尚書|書經|禮記|論語|爾雅|孝經|公羊|穀梁",
                                  r"1.經部",                                  0.85),
    (r"論衡|论衡|莊子|庄子|老子|列子|子部|荀子|韓非", r"3.子部",                0.85),
    (r"教材|課本|語文教育|语文教育|教學|教学|習作", r"9.教材",                  0.85),
    (r"王國維|王国维|容庚|學者全集|學術著作全集|学术著作全集",
                                  r"5.語言文字學\文字學\學者文集",              0.85),
    # —— 擴充規則（簡繁對應 + 補足常見關鍵字，2026-07-26）——
    # 經部（含簡體對應）
    (r"詩經|诗经|詩經研究|诗经研究|詩旨|诗旨|變雅|变雅|韓詩|韩诗|詩考|诗考|詩地理考|诗地理考",
        r"1.經部", 0.90),
    (r"尚書|尚书|書經|书经|尚書覈詁|尚书覈诂|尚書核诂|尚书核诂", r"1.經部", 0.90),
    (r"禮記|礼记|周禮|周礼|儀禮|仪礼|大戴禮|大戴礼", r"1.經部", 0.90),
    (r"易經|易经|周易|易傳|易传", r"1.經部", 0.90),
    (r"春秋|左傳|左传|穀梁|谷梁|公羊|春秋左傳|春秋左传", r"1.經部", 0.90),
    (r"論語|论语|論語疏證|论语疏证|論語集解|论语集解", r"1.經部", 0.90),
    (r"孟子|孟軻|孟轲", r"1.經部", 0.88),
    (r"爾雅|尔雅|孝經|孝经|七緯|七纬", r"1.經部", 0.90),
    # 集部（文學總集 / 楚辭類）
    (r"楚辭|楚辞|楚辞補注|楚辞补注|離騷|离骚|楚辞詞典|楚辞辞典|玉台新詠|玉台新咏|文選|文选|詩詞曲語辭|诗词曲语辞|神話與詩|神话与诗|南華雪心編|南华雪心编|中國婦女文學史|中国妇女文学史|中國大文學史|中国大文学史|詩學指南|诗学指南|詞學指南|词学指南|中國文學史|中国文学史|文學史|文学史",
        r"4.集部", 0.90),
    # 史部
    (r"史記|史记|漢書|汉书|後漢書|后汉书|三國志|三国志|資治通鑑|资治通鉴|二十五史|二十五史補編|二十五史补编|史通|文史|歷史語言研究所集刊|历史语言研究所集刊|中國通史|中国通史|中國史稿|中国史稿|中國古代史|中国古代史|簡明中國通史|简明中国通史|中國封建|中国封建|中國奴隸|中国奴隶|中國社會|中国社会|遼史|辽史|華陽國志|华阳国志|兩漢|两汉|漢魏|汉魏|秦漢|秦汉|先漢|先汉|漢代|汉代|周史|周代|兩周|两周|先秦|秦史|秦文化|華夷|华夷|史官|史稿|通鉴",
        r"2.史部", 0.88),
    # 子部（諸子 / 學者文集）
    (r"老子|莊子|庄子|列子|荀子|韓非|韩非|墨子|管子|淮南子|呂氏春秋|吕氏春秋|論衡|论衡|山海經|山海经|孔子家語|孔子家语|孔子|朱子|陽明|阳明|王充|謝無量文集|谢无量文集|劉師培全集|刘师培全集|魏建功文集|張清常文集|张清常文集|趙元任|孙作云|姚際恆|姚际恒|洪頤煊集|洪颐煊集|鄭珍全集|郑珍全集|國學基本典籍|国学基本典籍|四庫存目標注|四库存目标注|古書句讀|古书句读|馬氏文通|马氏文通|諸子|诸子|子部|子書|子书|韓非子|韩非子",
        r"3.子部", 0.88),
    # 語言文字學（訓詁 / 文字學 / 聲韻 / 語法 / 詞匯）
    (r"說文解字|說文|说文解字|说文|文字學|文字学|文字理論|文字理论|構形|构形|古文字|古文字學|古文字学|古文字考釋|古文字考释|文字編|文字编|文字表|宋本玉篇|玉篇|廣韻|广韵|集韻|集韵|經典釋文|经典释文|釋文|释文|訓詁|训诂|訓诂學|训诂学|注釋|注释|校讀|校读|校釋|校释|集釋|集释|考釋|考释|箋證|笺证|箋注|笺注|疏證|疏证|義疏|义疏|通假|同源|聲韻|声韵|音韻|音韵|上古音|古音|語法|语法|詞匯|词汇|詞典|词典|方言|漢語史|汉语史|古漢語|古汉语|漢字|汉字|漢語|汉语|語言學|语言学|文字學概要|文字学概要",
        r"5.語言文字學\文字學", 0.88),
    # 出土文獻（簡牘 / 古文字材料）
    (r"戰國文字|戰國楚|楚簡|楚竹書|秦簡|秦文字|秦以後文字|秦汉文字|秦漢文字|先秦文字|簡帛|简帛|睡虎地|包山|郭店|上博|清華簡|清华简|里耶|居延|敦煌|馬王堆|马王堆|銀雀山|银雀山|岳麓|放馬灘|放马滩|新蔡|侯馬盟書|侯马盟书|殷墟|甲骨|金文|青銅|石刻|璽印|玺印|古璽|古玺|戰國簡|战国简|漢簡|汉简|出土文獻|出土文献|簡牘|简牍",
        r"6.出土文獻", 0.88),
    # 文物收藏（考古 / 金石 / 書法）
    (r"文物|青銅|印章|畫像|画像|考古|墓葬|漢墓|汉墓|金石|印譜|印谱|書法|书法|三星堆|遺址|遗址|墓群|拓本|碑",
        r"8.文物收藏", 0.85),
    # —— 擴充規則（第二波：補簡繁對應與漏網關鍵字，2026-07-26）——
    (r"戰國文字|战国文字|戰國楚|楚簡|楚简|楚系文字|楚文字|楚竹書|楚竹书",
        r"5.語言文字學\文字學\戰國文字", 0.90),
    (r"青銅器|青铜器|銅器|铜器|楚墓", r"8.文物收藏", 0.85),
    (r"印學|印学|秦印|汉印|古印", r"8.文物收藏", 0.85),
    (r"古韻|古韵|牙喉音|諧聲|谐声", r"5.語言文字學\聲韻學", 0.88),
    (r"常用詞|常用词", r"5.語言文字學\詞匯學", 0.88),
    (r"奴隸制|奴隶制|封建制|封建社會|封建社会|東漢|东汉|史學|史学|文化史|物質文化史|物质文化史|科技文獻史|科技文献史|中國古代|中国古代|政治制度|魏晉墓|魏晋墓",
        r"2.史部", 0.88),
    (r"出土", r"6.出土文獻", 0.85),
    (r"大學|大学|經書|经书|注疏|經學|经学", r"1.經部", 0.88),
    (r"鬻子|偽書|伪书|續偽書|续伪书|儒學|儒学|思想史|稷下|逸周書|逸周书|醫學|医学|類書|类书",
        r"3.子部", 0.85),
    (r"論文集|论文集|祝壽|祝寿|慶祝|庆祝|論叢|论丛|日記|日记|札記|札记|文集",
        r"4.集部", 0.85),
    (r"文字研究|文字考釋|文字考释|書寫|书写|古文異體|古文异体|札樸|札朴|漢藏語|汉藏语",
        r"5.語言文字學\文字學", 0.85),
    # —— 擴充規則（第三波：收尾明顯可歸類者，2026-07-26）——
    (r"銘文", r"5.語言文字學\文字學\金文", 0.85),
    (r"拾遺記|拾遗记", r"3.子部", 0.85),
    (r"漢官|汉官|官制|職官|职官", r"2.史部", 0.85),
    (r"圖書集成|图书集成", r"3.子部", 0.85),
    (r"問字堂|问字堂", r"1.經部", 0.85),
    (r"文明|服飾|服饰", r"2.史部", 0.85),
]

COMPILED = [(re.compile(p, re.IGNORECASE), tgt, conf) for p, tgt, conf in RULES]


def build_library_index(root: str) -> set:
    """掃描電子書庫，建立 {(正規化題名, 大小)} 集合，避免同一本書因分類到不同類目而重複複製。"""
    if not os.path.isdir(root):
        return set()
    book_ext = {'.pdf', '.epub', '.djvu', '.mobi', '.azw', '.azw3', '.caj', '.pdg', '.chm'}
    idx = set()
    for dp, _dns, fns in os.walk(root):
        for fn in fns:
            if os.path.splitext(fn)[1].lower() not in book_ext:
                continue
            try:
                sz = os.path.getsize(os.path.join(dp, fn))
            except Exception:
                continue
            idx.add((norm_title(fn), sz))
    return idx


def classify(name: str):
    """回傳 (target_rel, confidence) 或 (None, 0)"""
    best_tgt, best_conf = None, 0.0
    for rx, tgt, conf in COMPILED:
        if rx.search(name):
            if conf > best_conf:
                best_tgt, best_conf = tgt, conf
    # 無任何規則命中 → 一律歸入「待整理」，避免留在 staging 需人工複核
    if best_tgt is None:
        return "0.待整理（未分類）", CONF_THRESHOLD
    return best_tgt, best_conf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="正式複製（預設為 dry-run）")
    ap.add_argument("--staging", default=None, help="群檔 staging 目錄（覆寫 QQ_STAGING_DIR）")
    ap.add_argument("--ebook-root", default=None, help="電子書庫根目錄（覆寫 EBOOK_LIBRARY_ROOT）")
    args = ap.parse_args()

    staging = os.path.abspath(args.staging or STAGING)
    ebook_root = os.path.abspath(args.ebook_root or EBOOK_ROOT)

    files = []
    if not os.path.isdir(staging):
        ap.error(f"staging 目錄不存在：{staging}")

    for entry in sorted(os.listdir(staging)):
        full = os.path.join(staging, entry)
        if not os.path.isfile(full):
            continue
        if entry in SKIP_NAMES:
            continue
        if entry.lower().endswith(SKIP_SUFFIX):
            continue
        if entry in EXCLUDE_NAMES:
            continue
        if SKIP_RE.match(entry):
            continue
        files.append(entry)

    print(f"staging: {staging}")
    print(f"ebook : {ebook_root}")
    print(f"mode   : {'APPLY(複製)' if args.apply else 'DRY-RUN(只顯示)'}")
    print(f"規則數 : {len(RULES)}  信心門檻: {CONF_THRESHOLD}")
    print("=" * 78)

    # 建立電子書庫題名索引（避免同題名因分類到不同類目而重複複製）
    lib_index = build_library_index(ebook_root)

    copied = 0
    skipped_dup = 0
    review = 0
    plan = []

    for f in files:
        tgt, conf = classify(f)
        if tgt and conf >= CONF_THRESHOLD:
            src = os.path.join(staging, f)
            # —— 全局題名去重：同題名+同大小已存在電子書庫 → 跳過（不論分到哪個類目）——
            try:
                fsize = os.path.getsize(src)
            except Exception:
                fsize = -1
            if lib_index and (norm_title(f), fsize) in lib_index:
                plan.append((f, tgt, conf, "題名已存在庫(跳過)"))
                skipped_dup += 1
                continue
            dest_dir = os.path.join(ebook_root, tgt)
            dest = os.path.join(dest_dir, f)
            if os.path.exists(dest) and os.path.getsize(dest) == fsize:
                plan.append((f, tgt, conf, "已存在(跳過)"))
                skipped_dup += 1
                continue
            plan.append((f, tgt, conf, "→ 複製" if args.apply else "→ 擬複製"))
            if args.apply:
                os.makedirs(dest_dir, exist_ok=True)
                shutil.copy2(src, dest)
            copied += 1
        else:
            plan.append((f, tgt or "(無規則)", conf, "待複核(留 staging)"))
            review += 1

    # 印出提案
    for f, tgt, conf, act in plan:
        print(f"  [{conf:.2f}] {act:14s} {f}")
        print(f"          -> {tgt}")
    print("=" * 78)
    print(f"總檔案: {len(files)} | 擬/已複製: {copied} | 已存在跳過: {skipped_dup} | 待複核: {review}")
    if not args.apply:
        print("(這是 dry-run，未實際複製。加 --apply 才執行。)")


if __name__ == "__main__":
    main()

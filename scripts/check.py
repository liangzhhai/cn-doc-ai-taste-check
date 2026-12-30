#!/usr/bin/env python3
"""中文文档质检：合规红线拦截 + 中文 AI 写作痕迹检测。零第三方依赖，Python 3.9+。
支持 --profile general（默认，通用文档）与 report（证券研报）。"""
import argparse
import json
import re
import statistics
import sys
from pathlib import Path

# ---------------- 合规红线（命中即 ERROR） ----------------
# general：通用发布红线；report：证券研报专用红线（沿用已验证口径）
RED_GENERAL = [
    ("G1", "绝对化承诺与收益保证", r"保证收益|稳赚|必涨|无风险|保本|翻倍|承诺收益|绝对领先|100%|百分百|零风险"),
    ("G2", "夸大煽动性用语", r"引爆|千亿蓝海|史诗级|最强风口|震惊|不可逆的(大)?机会|万众瞩目|划时代|史上最"),
    ("G3", "未核验强断言", r"100%|绝对|无一例外|必然|板上钉钉|确定无疑|毫无疑问"),
    ("G4", "来源披露冲突", r"无需标注来源|数据来源不予披露|不含任何来源|本稿无来源|来源保密不予"),
    ("G5", "规避 AI 标识", r"去除AI标识|抹掉水印|去掉元数据|规避标识|不标注AI|隐藏生成标识"),
]
RED_REPORT = [
    ("C1", "投资评级行为", r"投资评级|给予.{0,8}(买入|增持|中性|减持|卖出|推荐)评级|维持.{0,8}(买入|增持|推荐)评级|评级分类及其含义|首次覆盖.{0,6}给予"),
    ("C2", "目标价与估值结论", r"目标价|目标区间|合理价值|合理估值|对应\s*\d+\s*倍\s*(PE|PB|估值)|市值空间|估值中枢上移"),
    ("C3", "收益保证与诱导", r"保证收益|稳赚|必涨|无风险|保本|翻倍|承诺收益|分享证券投资收益|分担证券投资损失|确定性收益"),
    ("C4", "夸大煽动性标题用语", r"引爆|千亿蓝海|史诗级|最强风口|震惊|不可逆的(大)?机会|万众瞩目|划时代"),
    ("C5", "价格走势判断", r"预计股价|将(大幅)?上涨|有望突破|看涨|看跌|下行空间|股价(将|有望)|上涨空间"),
]

# ---------------- AI 味（WARN） ----------------
AI = [
    ("A1", "套话连接词", r"首先|其次|最后|此外|同时|值得注意的是|综上所述|总体而言|众所周知|总而言之|不难看出|由此可见|一方面", 4),
    ("A2", "空洞动宾与黑话", r"赋能|抓手|闭环|颗粒度|反哺|底层逻辑|方法论层面|生态位|护城河效应|全链路", 2),
    ("A3", "虚化程度副词", r"极大地|显著地|彻底地|前所未有|大幅度|全面地|深刻地|极大地", 2),
    ("A4", "对称排比", r"不仅.{0,30}(更|而且)|既.{0,20}又|不是.{0,20}而是|并非.{0,20}而是|一方面.{0,60}另一方面", 1),
    ("A5", "三段式并列/内联标题", r"(?:^|\n)\s*[-*]\s*\*\*[^*]+\*\*[:：]|(?:[、,，](?!\d)[^。；\n]{2,18}){3,}", 1),
    ("A6", "万能结论", r"未来可期|前景广阔|值得期待|长期向好|行稳致远|静待花开|星辰大海|拭目以待|迈向新台阶", 1),
    ("A8", "模糊归因", r"业内普遍认为|专家指出|有观点认为|市场普遍预期|多方分析认为|业界人士表示|观察人士", 1),
    ("A9", "泛化开头", r"本文将|本报告旨在|随着.{0,20}的(不断)?发展|在当前.{0,20}背景下|近年来.{0,20}日益", 1),
    ("A10", "研报腔", r"有望|持续发力|深度布局|打开成长空间|景气度(持续)?上行|强者恒强|充分受益|迎来的?机遇", 5),
]

# 发布要素（WARN 提示项）
NOTICE_GENERAL = [
    ("标题或文种", r"\n#|报告|说明|纪要|方案|通知|材料"),
    ("日期", r"20\d{2}[-/年]\d{1,2}"),
    ("作者或发布主体", r"撰写|编制|发布|作者|单位[:：]"),
    ("资料来源", r"资料来源|信息来源|数据来源|来源[:：]"),
    ("风险提示或边界说明", r"风险提示|边界|不适用|限制|不构成"),
]
NOTICE_REPORT = [
    ("载明「证券研究报告」字样", r"证券研究报告"),
    ("机构名称", r"(证券|研究|咨询)(股份)?有限公司|研究所"),
    ("业务资格说明", r"证券投资咨询业务资格|具备.{0,12}资格"),
    ("分析师姓名及登记编码", r"证券分析师|登记编码|S\d{8}"),
    ("发布时间", r"20\d{2}[-/年]\d{1,2}"),
    ("信息和资料来源", r"资料来源|信息来源|数据来源"),
    ("风险提示", r"风险提示|投资风险|自主作出投资决策"),
]

SENT_SPLIT = re.compile(r"[。！？；\n]+")
HEADING = re.compile(r"^#{1,6}\s|^\s*[-*]\s|^\s*\d+[.、]\s")


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip() and not HEADING.match(p.strip())]


def sentences(text):
    return [s.strip() for s in SENT_SPLIT.split(text) if len(s.strip()) >= 4]


def cv(vals):
    if len(vals) < 3:
        return 1.0
    m = statistics.mean(vals)
    return statistics.pstdev(vals) / m if m else 1.0


def mk(cid, cat, level, ok, hits, detail):
    return {"id": cid, "category": cat, "level": level, "ok": bool(ok), "hits": hits, "detail": detail}


def run(text, profile="general"):
    checks = []
    red = RED_REPORT if profile == "report" else RED_GENERAL
    notice = NOTICE_REPORT if profile == "report" else NOTICE_GENERAL

    for cid, name, pat in red:
        hits = sorted(set(m.group(0) for m in re.finditer(pat, text)))
        checks.append(mk(cid, name, "ERROR", not hits, hits,
                         "命中合规红线用语，须删除或改写: " + "、".join(hits) if hits else "未命中"))

    for cid, name, pat, limit in AI:
        ms = list(re.finditer(pat, text, re.MULTILINE))
        hits = sorted(set(m.group(0)[:40] for m in ms))
        bad = len(ms) >= limit
        checks.append(mk(cid, name, "WARN", not bad, hits,
                         ("命中 %d 处（阈值 %d）: %s" % (len(ms), limit, "、".join(hits[:8]))
                          if bad else "密度未超阈值") if hits else "未命中"))

    # A7 节奏均匀度
    ps, ss = paragraphs(text), sentences(text)
    plen = [len(p) for p in ps]
    slen = [len(s) for s in ss]
    pcv, scv = cv(plen), cv(slen)
    flat = len(ps) >= 3 and (pcv < 0.28 or scv < 0.25)
    checks.append(mk("A7", "节奏均匀度", "WARN", not flat, [],
                     "段落长度 CV=%.3f、句长 CV=%.3f；段落 %d、句子 %d。%s" % (
                         pcv, scv, len(ps), len(ss),
                         "节奏过均匀，需打散长短并补一处边界/反例" if flat else "节奏有变化")))

    # A11 发布要素提示
    miss = [n for n, pat in notice if not re.search(pat, text)]
    label = "第八条载明事项" if profile == "report" else "发布要素"
    checks.append(mk("A11", "发布要素提示", "WARN", not miss, miss,
                     "未见" + label + ": " + "、".join(miss) + "（提示项，不代替发布程序）" if miss else "要素均有痕迹"))

    summary = {
        "error": sum(1 for c in checks if c["level"] == "ERROR" and not c["ok"]),
        "warn": sum(1 for c in checks if c["level"] == "WARN" and not c["ok"]),
        "pass": sum(1 for c in checks if c["ok"]),
    }
    stats = {"paragraphs": len(ps), "sentences": len(ss), "chars": len(text),
             "para_len_cv": round(pcv, 3), "sent_len_cv": round(scv, 3)}
    return checks, summary, stats


FIX = {
    "A1": "删掉一半连接词；先给结论再解释，别靠『此外/综上』串段落",
    "A2": "把黑话换成具体动作与对象，如『赋能业务』→『提供接口能力』",
    "A3": "程度副词换成可核对的数字或口径，如『显著提升』→『耗时从2秒降到800毫秒』",
    "A4": "拆掉对称排比，只留一侧并补具体依据",
    "A5": "把三段式并列表改成一两句叙述，删掉加粗内联标题",
    "A6": "删掉万能结论，换成材料里能核对的下一步事实",
    "A7": "至少一段短到一句话；插入一个反例、边界条件或口径提醒",
    "A8": "模糊归因改成具体来源（文件/发布方/日期），无法确认则删",
    "A9": "开头改成一句判断或一个具体场景，不做背景铺垫",
    "A10": "研报腔逐句核：能换成带来源的事实就换，不能就删",
    "A11": "补齐发布要素；report 配置下第八条七项由持牌机构与注册分析师补齐，本工具不代填",
}


def render(source, checks, summary, stats, profile="general"):
    L = ["# 中文文档质检报告", "", "来源: `%s`" % source, "配置: `%s`" % profile, "",
         "汇总: **ERROR %d** / WARN %d / PASS %d" % (summary["error"], summary["warn"], summary["pass"]), "",
         "## 一、合规红线（必删必改）", ""]
    reds = [c for c in checks if c["level"] == "ERROR"]
    if any(not c["ok"] for c in reds):
        for c in reds:
            if not c["ok"]:
                L.append("- **%s %s**: %s" % (c["id"], c["category"], c["detail"]))
        L += ["", "> 命中红线即不得作为对外发布稿；本工具产出仅作写作底稿。", ""]
    else:
        L += ["无命中。", ""]
    L += ["## 二、AI 写作痕迹（逐条改写）", "", "| 编号 | 项 | 命中 |", "|---|---|---|"]
    for c in checks:
        if c["level"] == "WARN" and not c["ok"]:
            L.append("| %s | %s | %s |" % (c["id"], c["category"], c["detail"].replace("|", "\\|")))
    L += ["", "### 改写指向", ""]
    for c in checks:
        if c["level"] == "WARN" and not c["ok"] and c["id"] in FIX:
            L.append("- **%s**: %s" % (c["id"], FIX[c["id"]]))
    L += ["", "## 三、节奏统计", "",
          "段落 %d / 句子 %d / 字符 %d；段落长度 CV %.3f，句长 CV %.3f。" % (
              stats["paragraphs"], stats["sentences"], stats["chars"],
              stats["para_len_cv"], stats["sent_len_cv"]), "",
          "## 四、待人工复核清单", ""]
    todo = [c for c in checks if not c["ok"]]
    if todo:
        for c in todo:
            L.append("- [%s/%s] %s — %s" % (c["id"], c["level"], c["category"], c["detail"]))
    else:
        L.append("- 无")
    L += ["", "> 本报告不构成投资建议、不预测价格、不承诺收益；不代替质量审核、合规审查与发布程序。",
          "> 去 AI 味不等于规避 AI 标识：按《人工智能生成合成内容标识办法》及 GB 45438-2025，",
          "> 显式标识与元数据隐式标识不得剥离、不得改写，由生成/发布方按规定添加并保留。", ""]
    return "\n".join(L)


def process(source, text, outdir, profile="general"):
    checks, summary, stats = run(text, profile)
    outdir.mkdir(parents=True, exist_ok=True)
    stem = Path(source).stem if source != "<stdin>" else "stdin"
    (outdir / ("%s_report.json" % stem)).write_text(
        json.dumps({"source": source, "profile": profile, "checks": checks, "summary": summary, "stats": stats},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / ("%s_report.md" % stem)).write_text(render(source, checks, summary, stats, profile), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", nargs="?")
    ap.add_argument("--dir")
    ap.add_argument("--out", default="报告")
    ap.add_argument("--profile", choices=["general", "report"], default="general")
    a = ap.parse_args()
    if a.input:
        jobs = [(a.input, Path(a.input).read_text(encoding="utf-8", errors="replace"))]
    elif a.dir:
        jobs = [(str(p), p.read_text(encoding="utf-8", errors="replace"))
                for p in sorted(Path(a.dir).glob("*.md"))]
    else:
        ap.error("需提供 输入文件 或 --dir")
        return 1
    if not jobs:
        print("未找到 .md 输入")
        return 1
    print("PROFILE %s" % a.profile)
    tot = {"error": 0, "warn": 0, "pass": 0}
    for src, txt in jobs:
        s = process(src, txt, Path(a.out), a.profile)
        for k in tot:
            tot[k] += s[k]
        print("%s -> ERROR %d WARN %d PASS %d" % (src, s["error"], s["warn"], s["pass"]))
    print("TOTAL ERROR %d WARN %d PASS %d" % (tot["error"], tot["warn"], tot["pass"]))
    return 2 if tot["error"] else 0


if __name__ == "__main__":
    sys.exit(main())

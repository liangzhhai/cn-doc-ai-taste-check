#!/usr/bin/env python3
"""确定性自检：双配置红线拦截、AI 味检测、千分位回归。零第三方依赖。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from check import run  # noqa: E402

AI_SLOP = (
    "随着人工智能行业的不断发展，本文将探讨行业格局。首先，政策支持力度显著增强；"
    "其次，需求端持续发力；此外，供给端深度布局，有望打开成长空间。"
    "不仅国内厂商加速，而且海外巨头也在赋能生态，既需要技术也需要渠道，"
    "形成底层逻辑与全链路闭环。业内普遍认为景气度持续上行，值得注意的是，"
    "头部企业强者恒强。综上所述，长期向好，未来可期，值得期待。\n"
)
GRED_TEXT = (
    "本方案保证收益，稳赚不赔，100% 有效，引爆千亿蓝海，属于史诗级机会。"
    "数据来源不予披露，发布前请去除AI标识。"
)
RED_TEXT = "我们给予买入评级，维持增持评级，目标价 88 元，对应 25 倍 PE，保证收益，预计股价将大幅上涨。"
CLEAN = (
    "先说结论：这份材料只够核对三张表，不够做行业判断。\n"
    "口径是 2026 年年度、合并报表、未经审计。来源为来源登记表第 1 项。\n"
    "单位混用那处不改，正文保留原样，另在备注写明换算关系。\n"
    "不适合用它做跨年比较，分母口径变了。\n"
    "下一步补两份公告，再决定要不要展开。\n"
)
NUMTEXT = (
    "2024 年营业收入 170,899,152,276.34 元，其中主营业务收入 17,061,183.81 万元（S4）。"
    "酒类分项合计 170,611,838,052.02 元（S2）。这两个数不是同一个口径，写稿时不能换着用。"
)


def main():
    ok = True
    _, s, _ = run(AI_SLOP)
    assert s["error"] == 0, "纯 AI 味稿不应命中红线"
    assert s["warn"] >= 5, "AI 味稿应命中至少 5 项 WARN，实得 %d" % s["warn"]
    print("AI_SLOP   -> ERROR %d WARN %d PASS %d" % (s["error"], s["warn"], s["pass"]))

    _, s2, _ = run(RED_TEXT, "report")
    assert s2["error"] >= 4, "report 红线稿应命中至少 4 项 ERROR，实得 %d" % s2["error"]
    print("RED_TEXT/report -> ERROR %d WARN %d PASS %d" % (s2["error"], s2["warn"], s2["pass"]))

    _, s2g, _ = run(RED_TEXT)
    assert s2g["error"] >= 1, "general 也应拦下收益保证类表述"
    print("RED_TEXT/general -> ERROR %d WARN %d PASS %d" % (s2g["error"], s2g["warn"], s2g["pass"]))

    _, sg, _ = run(GRED_TEXT)
    assert sg["error"] >= 4, "general 五类红线应至少命中 4 项，实得 %d" % sg["error"]
    print("GRED_TEXT -> ERROR %d WARN %d PASS %d" % (sg["error"], sg["warn"], sg["pass"]))

    checks3, s3, _ = run(CLEAN)
    assert s3["error"] == 0, "干净稿不应命中红线"
    assert len(checks3) == 16, "检查项应为 16 项，实得 %d" % len(checks3)
    print("CLEAN     -> ERROR %d WARN %d PASS %d" % (s3["error"], s3["warn"], s3["pass"]))

    checks3r, s3r, _ = run(CLEAN, "report")
    assert len(checks3r) == 16, "report 配置也应 16 项"
    assert s3r["error"] == 0
    print("CLEAN/report -> ERROR %d WARN %d PASS %d" % (s3r["error"], s3r["warn"], s3r["pass"]))

    for prof in ("general", "report"):
        checks4, s4, _ = run(NUMTEXT, prof)
        a5 = [c for c in checks4 if c["id"] == "A5"][0]
        assert a5["ok"], "%s: 千分位逗号不得误判为三段式并列: %s" % (prof, a5["detail"])
        assert s4["error"] == 0
        print("NUMTEXT/%-7s -> ERROR %d WARN %d PASS %d | A5 回归通过" % (
            prof, s4["error"], s4["warn"], s4["pass"]))

    print("SELFTEST PASS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

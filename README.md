# cn-doc-ai-taste-check

中文文档 AI 写作痕迹质检与合规红线门禁。一个 **SKILL.md 工作流 + 零依赖 Python 质检器**，产出可复跑的 JSON/MD 报告与退出码，可挂交付前或 CI。

## 安装

```bash
npx skills add liangzhhai/cn-doc-ai-taste-check
```

也支持把 `SKILL.md` 文件夹复制到 `~/.claude/skills/`、`.claude/skills/` 或任何支持 Agent Skills 开放格式的环境（Claude Code、Codex、Cursor、Windsurf 等）。无需账号、无需认证、无需付费。

## 用法

```bash
python scripts/check.py 草稿.md --out 报告目录
python scripts/check.py --dir 草稿目录 --out 报告目录
python scripts/check.py 研报草稿.md --profile report --out 报告目录
python scripts/selftest.py
```

零第三方依赖，Python 3.9+。退出码：0 = 无红线，2 = 命中红线被拦截，1 = 参数错误。

## 检查什么

16 项：5 条红线（ERROR，必删必改）+ 10 条中文 AI 写作痕迹模式（WARN，逐条改写指向）+ 1 条发布要素提示。

- `general`（默认）：G1 绝对化承诺与收益保证、G2 夸大煽动、G3 未核验强断言、G4 来源披露冲突、G5 规避 AI 标识。
- `report`：C1 投资评级行为、C2 目标价与估值结论、C3 收益保证与诱导、C4 夸大煽动、C5 价格走势判断；A11 换为《发布证券研究报告暂行规定》第八条七项。

AI 味部分：套话连接词密度、空洞黑话、虚化程度副词、对称排比、三段式并列、万能结论、节奏均匀度（长度变异系数）、模糊归因、泛化开头、研报腔密度。

## 实跑示例

| 输入 | ERROR | WARN | PASS | 退出码 |
|---|---|---|---|---|
| `templates/示例_AI味.md` | 5 | 9 | 2 | 2 |
| `templates/示例_改写后.md` | 0 | 1 | 15 | 0 |

`示例_改写后.md` 残留的唯一 WARN 是 A11 发布要素提示，属设计内留白，工具不代填。

## 边界

- 只读取输入，不修改原文；不联网、不抓取、不上传；不编造数据与来源。
- 不代填验证码、密码、实名信息、支付授权；不代提现、认领、署名或对外发布。
- 正则为启发式检测，有误报与漏报；结论供人工复核，不作为合规审查意见。
- **去 AI 味 ≠ 规避 AI 标识**。按《人工智能生成合成内容标识办法》及 GB 45438-2025，显式标识与元数据隐式标识不得剥离、改写、隐藏；G5 专门拦截此类表述。
- `report` 配置不产出投资评级、目标价、盈利预测、买卖建议、收益承诺或价格走势判断；署名与发布须由持牌机构与注册分析师完成。

MIT License.

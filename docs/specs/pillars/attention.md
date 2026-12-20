# 支柱三 · 注意力经济学（落地）

> 蓝图 §4 的可执行版。Agent 产出量大到**逐条人审不可行**，必须把人的注意力当**预算**分配。
> 门禁实现：`scripts/ai-gates/attention_gate.py`；契约：`.agents/kit/docs/specs/pillars/attention.schema.json`。
> 数据底座：支柱二 `scripts/ai-gates/metrics.py` 的 `trust[].score`（见 `metrics.schema.json`）。

## 分配公式

审查深度 = f(**风险档 L0–L3**, **信任档 T0–T3**)。风险来自需求/改动，信任来自历史门禁表现。

## 信任档：由 metrics.score 分箱

支柱二给每条轨道一个可解释信任评分 `score = (hits - overturns) / (hits + smoothing) ∈ [0,1)`。
门禁把它分箱成四档（**半开区间，自洽、无缝、无重叠**，边界归上一档）：

| 档 | 区间 | 含义 |
| ---- | ---- | ---- |
| T0 | `score < 0.5` | 不可信 / 样本少 / 常被推翻 |
| T1 | `0.5 ≤ score < 0.7` | 偏低信任 |
| T2 | `0.7 ≤ score < 0.9` | 较高信任 |
| T3 | `score ≥ 0.9` | 高信任（命中多、几乎不被推翻） |

冷启动：`--metrics` 里找不到该 `track` → 按 **T0(0.0)** 保守处理，绝不静默当高信任。

## 风险 × 信任 决策矩阵（§4 四象限）

|  | 低风险 L0/L1 | 高风险 L2/L3 |
| ---- | ---- | ---- |
| **高信任 T2/T3** | 自动放行 / 抽样验证 | 人审边界 + 门禁（`light_review`） |
| **低信任 T0/T1** | 门禁 + 轻审（`light_review`） | **深审 + 强制人确认（`deep_review`）** |

象限内细化（门禁精确落子）：

| trust × risk | decision | sample_rate |
| ---- | ---- | ---- |
| T3 + L0 | `auto_pass` | 0.05（漂移抽检基线，非阻塞） |
| T3 + L1 | `sample` | 0.10 |
| T2 + L0/L1 | `sample` | 0.25 |
| T2/T3 + L2 | `light_review` | — |
| T0/T1 + L0/L1 | `light_review` | — |
| T0/T1 + L2 | `deep_review` | — |
| 任意 + L3 | `deep_review`（红线） | — |

## 四象限决策语义

- **auto_pass**：默认合入，不强制人审；仅背景**随机抽检**（5%）反哺信任评分（防漂移）。
- **sample**：合入前对**抽样子集**做阻塞人审（信任越高抽越少：T3 10% / T2 25%）；抽检结果回填信任。
- **light_review**：门禁 + 轻量人审 / **human-on-the-boundary**（只看意图澄清与高歧义边界，不看每个 PR）。
- **deep_review**：深审 + **强制人确认**；红线场景恒走此档。

## 抽样反哺信任（防漂移）

自动放行不是"放任"：`auto_pass` 的 5% 漂移抽检与 `sample` 的抽检结果都回流支柱二 metrics，
若抽检暴露 `overturns` 上升，`score` 自然下滑、轨道降档 → 下次审查自动加深。**信任是动态的，不是一次性发牌。**

## 红线（绝不因高信任降级）

以下情形**无视信任分**，强制 `deep_review`，红线优先于矩阵求值：

1. `risk == L3`（最高风险）。
2. `domain` 含 `finance` / `2fa`（**资金 / 2FA** 类改动——对应 AGENTS.md「资金 / 2FA 高危流程」：提现、转账、对外汇款、红包、提币地址、卡 PIN/冻解、Passkey、`FaBizType`、资金账单 type）。

即便某轨道信任 `score=0.99`（T3），只要命中红线，`decision` 仍是 `deep_review`——高信任只能压缩*非红线*区的人审，**永远动不了资金/2FA 与 L3 的底线**。

## 用法

```bash
# 直接给信任分
python3 scripts/ai-gates/attention_gate.py --risk L0 --trust 0.95 --json
# → auto_pass

# 从支柱二 metrics 产物按 track 取信任
python3 scripts/ai-gates/metrics.py --json --out /tmp/metrics.json
python3 scripts/ai-gates/attention_gate.py --risk L1 --metrics /tmp/metrics.json --track no-magic-color --json

# 红线：资金域，无视高信任
python3 scripts/ai-gates/attention_gate.py --risk L1 --trust 0.99 --domain finance --json
# → deep_review (red_line)
```

退出码：`0` = 已给出决策（含 `deep_review`，决策本身不是失败）；`2` = 输入非法 / 文件解析错。

自测：`python3 -m unittest scripts/ai-gates/tests/test_attention_gate.py -v`

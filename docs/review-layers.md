# Review 三层 + 飞轮（通用）

| 层 | 名称 | 执行者 | 查什么 |
|----|------|--------|--------|
| **A** | 静态确定性 | `constitution_scan.sh` / linter | diff 新增行的可 regex 规则 |
| **B** | Diff-aware CI | `quality_gate.sh` + PR workflow | A + 语言 analyze/lint/test（scoped） |
| **C** | LLM | qa-handoff / ReuseCheck | 架构一致、复用、语义、提测 P0/P1 |

## 飞轮（强制）

1. C 层发现 **可静态判定、可复用** 的违规 → 晋升进 A（constitution_scan 或 custom_lint），并登记。
2. 不可静态化 → 留在 review-checklist / 单测；**禁止**无限加长 C 层当门禁。
3. A 已覆盖项：C 层人工审查可跳过。

## quality_gate 约定

```bash
./scripts/ai-gates/quality_gate.sh
./scripts/ai-gates/quality_gate.sh --base origin/<base>
./scripts/ai-gates/quality_gate.sh --staged
```

编码结束、宣称可交付前 **必须** 跑通；失败 **revise ≤2**，仍失败 → `blocked`。

## CI

提供 `.github/workflows/pr-gate.yml`（或等价）；在平台设为 **required check** 后，B 层才对 merge 硬生效。

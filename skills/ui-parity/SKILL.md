---
name: ui-parity
description: >-
  高保真 UI / 样式 / Canvas / 3D 视觉与交互对拍还原工作流。在需要按参考页面或设计稿做像素/样式/交互量化采集、机器差分对拍与回归验收时触发。
---

# UI 高保真视觉与交互对拍（UI Parity）

> 先量化采集，再建唯一规格，再逐项构建与双轨对拍；不凭肉眼估算字号、颜色或交互行为。阶段细则见 [references/capture-and-spec.md](references/capture-and-spec.md) 与 [references/verify-and-pitfalls.md](references/verify-and-pitfalls.md)。

## 1. 核心红线

1. **禁止肉眼估算与猜交互**：字体、颜色、间距、宽高以全量样式 JSON 为准；每个可交互控件必须实操并记录前后状态差分。
2. **禁止超规格加戏或遮罩规避**：参考目标无的特效/阴影/边框不得擅加；严禁将整块 2D/3D Canvas 写入 `masks.json` 逃避像素差分。
3. **默认量化容差**（可在项目内收紧，不得私自放宽）：
   - DOM 布局 `±0px`、色值/字体/文案逐项匹配；
   - DOM 区域像素差异 `≤ 0.1%`；
   - 2D/3D Canvas 启用 `diff-pixels.mjs --strict-3d`：`structuralSSIM ≥ 0.80`、`edgeGradSSIM ≥ 0.65`、`nonBlackLumDelta ≤ 12`、`nonBlackRgbDiff ≤ 28`、`paletteHistDist ≤ 0.35`、`highlightDelta ≤ 24`；
   - 动效时长 `±16ms`、缓动函数一致。
4. **省 Token 隔离纪律**：严禁主会话直接通读兆级 `exact_styles_audit.json` 或逐张查看大量 PNG；必须先压缩（`compact-styles.mjs`）、拼图（`make-contact-sheet.mjs`），批量审图委派子 Agent 返回文本清单。

## 2. 按阶段按需路由表

| 阶段 | 核心工具与动作 | 按需读取 |
| :--- | :--- | :--- |
| **1. 采集与建档** | 用 `capture-template.mjs` + `browser-snippets.mjs` 采集截图/压缩样式/探针，跑 `coverage-report.mjs` 过 Gate A | [capture-and-spec.md](references/capture-and-spec.md) |
| **2. 打磨与双轨对拍** | 先跑 `--scenes <代表场景>` + `diff-styles.mjs` 根因聚类，再做全量 `diff-pixels.mjs` 与拼图/独立审计 | [verify-and-pitfalls.md](references/verify-and-pitfalls.md) |

# 阶段二：样式隔离、双轨差分对拍与高频防坑

本手册归属 [ui-parity](../SKILL.md)，用于指导构建实现后的回归对拍与问题排查。

## 1. 样式隔离与可追踪标记

- **隔离域**：组件/页面样式挂在独立根容器（如 `.<scope>-root`）下，自定义 class 与 `@keyframes` 加模块前缀，避免污染全局样式或产生跨页样式串台。
- **对拍锚点**：关键 DOM 节点标注稳定的 `data-parity-id`（或约定匹配键），让 `diff-styles.mjs` 逐元素精准对比。
- **真实墙钟动效**：rAF 动效与相机运镜应使用真实时间差 `(now - startMs) / durMs` 计算进度，防止低帧率下按裁剪 `dt` 累加导致卡在半途。

## 2. 高效对拍流程（先探针，再全量）

1. **样式根因聚类**：
   ```bash
   node scripts/parity/diff-styles.mjs --ref <ref.json> --local <local.json> --out style_diff.json
   ```
   先看终端输出的 `topRootCauses` 与 `topProps`（例如字体回退、行高漂移、全局变量缺失），从根因修复而非逐条打补丁。
2. **局部代表场景快拍**（多场景项目前期必用）：
   ```bash
   SCENES="s00_default,s01_mobile" ... # 先拍 1~3 个代表场景
   node scripts/parity/diff-pixels.mjs --ref <ref_dir> --local <local_dir> --out <diff_dir> --scenes s00_default,s01_mobile [--strict-3d]
   ```
3. **全量回归与三联拼图审阅**：
   代表场景达标后跑全量 `diff-pixels.mjs`（终端直接输出 `worstScenes` Top-5），并生成 `orig | exact | diff` 横排拼图：
   ```bash
   node scripts/parity/make-contact-sheet.mjs --ref <ref_dir> --local <local_dir> --diff <diff_dir> --out <sheets_dir> --per-sheet 4
   ```
   多于 2 张拼图时建议由独立只读子 Agent 审阅拼图并返回纯文本缺陷清单，避免主上下文被大量图像撑爆。

## 3. 常见防坑要点

- **WebGL / Canvas**：禁止缺少环境贴图（IBL）直接裸跑 PBR 材质；谨慎将灰度噪点贴图乘入 `albedo/map` 导致亮部整体压暗；背景透明与否需在两端保持一致合成条件。
- **浏览器后台降频**：切到后台的标签页 rAF 会被降频至 1Hz，采集动效、仿真或截屏时需保持目标页在前台。
- **先测再判**：任何构建后复测（如 preview 模式）前必须确认已重新执行构建产物更新。

# 阶段一：确定性采集、压缩样式与完整性门禁

本手册归属 [ui-parity](../SKILL.md)，用于指导对目标页面/参考站执行**确定性、可复现**的前置量化采集（配合 `extensions/ui-parity/scripts/` 或项目 `scripts/parity/`）。

## 1. 确定性截图协议（参考端与本地端严格一致）

每次截图前依次执行：
1. 等待字体就绪（`await document.fonts.ready`）；
2. 等待图片/贴图/模型加载完成，必要时调用 `waitCanvasStableFn()` 确认 Canvas 与相机过渡已完全落位；
3. 冻结动画：`freezeAnimationsFn()` 暂停 CSS/Web 动画；
4. 动态仿真画面须固定到同一预设、同一参数与同一时间点；
5. 无法固定的随机元素（粒子/星空/噪声）写入 `masks.json` 局部遮罩（严禁遮罩整块画布）；
6. 使用同一组场景键：`orig_<scene>.png`（参考端）vs `exact_<scene>.png`（本地端）。

## 2. 采集清单与工具映射

基于 `capture-template.mjs` 复制配置，按项目需要扩展 `captureExtraScenes()`：

- **样式双产物**：
  - `collectStylesFn()` → `exact_styles_audit.json`（供 `diff-styles.mjs` 机器 1:1 逐属性比对，Agent 禁止通读）
  - `collectCompactStylesFn()` / `compact-styles.mjs` → `exact_styles_compact.json`（压缩 90%+，供阅读与生成初版 CSS 骨架 `--emit-css`）
- **交互与控件**：`collectControlsAndBreakpointsFn()`、`collectInteractionsFn()`
- **2D / 3D 画布标定**：`collect3DLookDevFn()`、`collect3DMotionProbeFn()`、`collect2DAndSvgSpecFn()`
- **运行时探针与零报错**：首屏前通过 CDP 注入 `ERROR_COLLECTOR_INIT_SCRIPT` 与 `RUNTIME_ASSET_PROBE_INIT_SCRIPT`，结束调用 `collectRuntimeProbeFn()` 核查零 console/page error 与动态音频/blob 资源。

## 3. 采集完整性自检（Gate A）

编码前执行覆盖率自检：

```bash
node scripts/parity/coverage-report.mjs --ref <ref_detail_dir> [--is-3d]
# 或兼容模式：node scripts/parity/coverage-report.mjs --lab <scopeId>
```

确认可见元素、交互清单、场景截图、字体与画布光学基线（如有 Canvas）均无缺失或为 `0`，通过后再进入实现阶段。

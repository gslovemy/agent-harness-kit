# UI Parity 视觉/样式/3D 对拍扩展

本扩展沉淀自 WebULab 实战的 1:1 视觉与交互还原套件，面向任意需要高保真 UI / Canvas / Three.js / 双语验收的前端仓库，按需在 `project.meta.yaml` 的 `kit.enabled_extensions` 中启用 `ui-parity`。

## 内置脚本（`scripts/`）

- `browser-snippets.mjs`：浏览器端冻结动画、全量/压缩样式导出、运行时资产/音频探针、3D/2D 光学与动效探针
- `capture-template.mjs`：通用一站式采集/对拍模板（支持 `SCOPE`/`OUT_DIR` 与 `--scenes` 复拍）
- `compact-styles.mjs`：巨型样式审计 JSON 压缩（95%+ 省 Token）与 CSS 骨架生成
- `diff-styles.mjs`：全量机器样式对拍与高频根因聚类（`topRootCauses`）
- `diff-pixels.mjs`：DOM + 3D Canvas 双轨像素差分（支持 `--strict-3d` 与 `--scenes`、Top-5 最差汇总）
- `make-contact-sheet.mjs`：`orig | exact | diff` 三联拼图生成（减少多模态看图 Token 85%+）
- `i18n-audit.mjs`：非字典源码硬编码中文静态扫描
- `coverage-report.mjs`：Gate A 参考采集完整性报告（支持 `--ref <dir>` 与兼容 `--lab`）

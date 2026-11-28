# Extensions：可选能力

Extensions 可以按项目选择启用，不属于所有项目都必须依赖的稳定协议。每个扩展的 README 记录能力边界和当前兼容来源，避免把可选逻辑倒灌到 `core/`。

## 扩展清单

- `patrol/`：完全可插拔的周期性巡检与防劣化自升级引擎（支持手动、`github-actions`、`local-launchd`、`git-hook`）
- `ui-parity/`：前端视觉、样式、3D LookDev 与 i18n 双轨对拍套件（沉淀自 WebULab）
- `web-handoff/`：省 Token 网页版接力打包与一键落盘套件（沉淀自 WebULab）
- `sdlc-trace/`、`evolution/`、`benchmarks/`、`metrics/`、`review-orchestration/`：既有 AI-SDLC 可选扩展

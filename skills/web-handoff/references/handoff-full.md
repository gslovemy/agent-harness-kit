# Web Handoff 混合接力操作手册与提示词模板

本手册配合 Kit `extensions/web-handoff/scripts/`（或已安装至目标仓库 `scripts/handoff/` 的副本）使用，适用于任意需要长上下文网页大模型辅助研发或批量修复的项目。

## 1. 五棒分工与交棒线

| 棒次 | 执行方 | 核心动作 |
| :--- | :--- | :--- |
| **第 1 棒** | 本地 Agent | 准备需求规格、基线采集或复现报错 |
| **第 2 棒** | 本地脚本 → 网页模型 | 运行 `pack-for-web.mjs` 生成上下文包与 Prompt，喂给网页端 |
| **第 3 棒** | 本地终端 | 复制网页端输出，运行 `apply-handoff.mjs --dry-run` 与 `--verify` |
| **第 4 棒** | 本地脚本 ↔ 网页模型 | 若报错或差异较多，加 `--mode fix --run-check` 打包喂回，1～3 轮收敛大头 |
| **第 5 棒** | 本地 Agent | 过交棒线后回到本地完成细节打磨、边界测试与最终验收 |

**交棒线（何时切回本地）**：测试全绿、构建通过、主体完成度 ≥ 90%，仅剩少量局部微调。

## 2. 参数化 CLI 用法

### 2.1 `pack-for-web.mjs`

```bash
node scripts/handoff/pack-for-web.mjs \
  --scope <moduleId> \
  --src <srcDir1,srcDir2> \
  --doc <docDir> \
  --allow "<prefix1>,<prefix2>" \
  --check-cmd "npm test && npm run build" \
  [--mode auto|init|fix] [--run-check] [--max-shots 12] [--out tmp/handoff/<scope>]
```

- 若只传入 `--lab <labId>`，脚本自动沿用兼容默认路径（`src/labs/<id>`、`doc/<id>`、`public/labs/<id>`）。
- 产物统一落在 `tmp/handoff/<scope>/`（`00_prompt.md`、`01_context_bundle.md`、`02_screenshots/`）。

### 2.2 `apply-handoff.mjs`

```bash
# 从剪贴板或指定文件解析 === FILE: <path> === ... === END FILE ===
pbpaste | node scripts/handoff/apply-handoff.mjs --allow "src/feature/,docs/feature/" --dry-run
node scripts/handoff/apply-handoff.mjs --input response.md --allow "src/feature/,docs/feature/" --check-cmd "pytest" --verify
```

- **安全拦截**：默认拒绝任何包含 `..`、绝对路径、`.git/`、`.env` 密钥文件或不在 `--allow` 前缀内的路径。

## 3. 通用网页端系统指令模板（可保存为 Gem / Custom GPT）

```text
你是高标准软件工程协作专家。你会收到模块规格、上下文摘要、源码以及可选的错误输出与对比截图。

核心红线：
1. 严格遵循上下文中的接口契约、设计规范与目录隔离要求，禁止未经授权修改全局入口或无关共享文件。
2. 所有注释、文档与提交说明使用简体中文（代码标识符、路径与 CLI 命令除外）。
3. 零省略完整输出：每个新建或修改的文件必须输出完整内容，严禁写 "// ... 其余代码省略" 等占位符。

强制输出格式（供本地脚本一键落盘）：
=== FILE: <相对仓库根目录的正斜杠路径> ===
(完整文件内容)
=== END FILE ===

注意：
- 不要把多个 === FILE: ... === 块嵌套进同一个外层 markdown 代码块中。
- 仅输出被授权允许修改目录内的文件。
```

# 将 Kit 作为独立仓库 / Submodule 使用

独立仓：**https://github.com/gslovemy/agent-harness-kit**（SSH：`git@github.com:gslovemy/agent-harness-kit.git`）。

其它项目只需引入 **kit 本身** 到 `.agents/kit/`；项目专属规则、Skill、宪法与本地密钥统一留在各业务仓的 `.agents/<project-id>/` 项目包中。

## 方式 A：Git Submodule（推荐）

在目标业务仓库根目录执行：

```bash
mkdir -p .agents
git submodule add https://github.com/gslovemy/agent-harness-kit.git .agents/kit
git submodule update --init --recursive
python3 .agents/kit/core/cli/bootstrap.py --root . --auto
```

先只读预览（不写任何文件）：

```bash
python3 .agents/kit/core/cli/bootstrap.py --root . --auto --dry-run
```

Kit 仓根目录即 kit 内容（`README.md`、`core/`、`docs/`、`skills/`…），不要再套一层 `kit/`。

## 方式 B：一键拷贝安装（无需 Submodule）

```bash
git clone --depth 1 https://github.com/gslovemy/agent-harness-kit.git /tmp/ahk
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo --dry-run
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo
rm -rf /tmp/ahk
```

## 方式 C：同 Monorepo 多项目

```text
monorepo/
├── .agents/kit/                # 共享（或 git submodule）
├── apps/web/.agents/web/
└── apps/api/.agents/api/
```

各 app 自有 `project.meta.yaml` + `constitution.rules.json`，共用 `.agents/kit/` 骨架。

## 升级 Kit

1. 拉取最新 submodule：`cd .agents/kit && git pull`
2. 安全增量同步（保留已有业务规则、自定义 Skill 与宪法）：
   ```bash
   .agents/kit/scripts/install_to_project.sh . --update
   ```
3. 运行确定性门禁验收：
   ```bash
   python3 .agents/kit/core/cli/contract_gate.py --root . --json
   python3 .agents/kit/core/cli/token_budget_gate.py --root . --json
   python3 .agents/kit/core/cli/check_adapters.py --root . --json
   ```

## 安全卸载 Submodule

1. 先预览并卸载 Kit 托管薄壳与脚本（默认保留业务包 `.agents/<project-id>/` 与 `AGENTS.md`）：
   ```bash
   .agents/kit/scripts/install_to_project.sh . --uninstall --dry-run
   .agents/kit/scripts/install_to_project.sh . --uninstall
   ```
2. 按标准 Git 流程移除 submodule：
   ```bash
   git submodule deinit -f .agents/kit
   git rm -f .agents/kit
   rm -rf .git/modules/.agents/kit
   ```

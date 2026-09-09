# 将 Kit 作为独立仓库 / Submodule 使用

独立仓：**https://github.com/gslovemy/agent-workflow-kit**（SSH：`git@github.com:gslovemy/agent-workflow-kit.git`）

本 monorepo 仍保留一份 `.agents/kit/` 便于对照；**其它项目请用 submodule，不要复制整份 noah-app**。

## 方式 A：导出 tarball（最快）

在 noah-app 仓：

```bash
./scripts/ai-config/export_kit.sh
# → ../agent-workflow-kit-<version>-<date>.tar.gz
```

目标仓库：

```bash
mkdir -p .agents
tar -xzf agent-workflow-kit-*.tar.gz -C /tmp
cp -R /tmp/agent-workflow-kit/kit .agents/kit
.agents/kit/scripts/install_into_repo.sh
./scripts/ai-config/init_project_pack.sh my-app
```

## 方式 B：Git Submodule（推荐）

新项目：

```bash
mkdir -p .agents
git submodule add git@github.com:gslovemy/agent-workflow-kit.git .agents/kit
git submodule update --init --recursive
.agents/kit/scripts/install_into_repo.sh
./scripts/ai-config/init_project_pack.sh <project-id>
```

kit 仓根目录即 kit 内容（`README.md`、`docs/`、`skills/`…），不是再套一层 `kit/`。

3. 在项目包记录：`project.meta.yaml` → `kit.version` 与 submodule commit 对齐

## 方式 C：同 monorepo 多项目

```
monorepo/
├── .agents/kit/           # 共享（或 submodule）
├── apps/noah-app/.agents/noah-app/
└── apps/other/.agents/other/
```

各 app 自有 `project.meta.yaml` + `constitution.rules.json`，共用 kit 骨架。

## 升级 Kit

1. 独立仓改完 push；业务仓 `cd .agents/kit && git pull`
2. 或更新 noah-app 内 vendor 副本后 `export_kit.sh`
3. 更新 `project.meta.yaml` 的 `kit.version`
4. 检查 `PROJECT-CHECKLIST.md` 附「与 Kit 差异」
5. 跑 `scripts/ai-gates/tests/` + 项目 `quality_gate.sh`

## 不要 submodule 整个 noah-app

只 submodule **kit**；项目包（rules/skills/密钥）留在各业务仓库。

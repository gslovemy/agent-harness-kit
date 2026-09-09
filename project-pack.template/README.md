# 项目 AI 包模板

复制为 `.agents/<project-id>/`，逐项完成 [PROJECT-CHECKLIST.md](PROJECT-CHECKLIST.md)。

```bash
cp -R .agents/kit/project-pack.template .agents/my-app
# 或：./scripts/ai-config/init_project_pack.sh my-app
```

## 目录

| 路径 | 说明 |
|------|------|
| `project.meta.yaml` | 项目元数据（栈、路径、门禁命令） |
| `PROJECT-CHECKLIST.md` | **补全清单（跟着项目走）** |
| `rules/` | 领域细则 |
| `skills/` | 工作流（可从 kit/skills 拷贝后重命名） |
| `agents/` | subagent（可从 kit/agents 拷贝） |
| `secrets.local.env.example` | 本机密钥占位 |

根目录还需：`AGENTS.md`、`scripts/ai-config/link_adapters.sh`（改 `PACK` 路径）。

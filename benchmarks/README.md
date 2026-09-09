# Agent Mini-Benchmark（通用说明）

从 **真实返工 / gate 失败** 抽 case，防 skill 或 constitution 规则回归。

## 目录约定（项目包内）

```text
.agents/<project-id>/benchmarks/
├── README.md
├── cases/
│   └── 01-no-magic-color/
│       ├── prompt.txt          # 给 Agent 的输入（可选）
│       ├── seed.diff           # 故意违规的 diff 片段
│       └── expect.json         # 期望 gate 结果
└── run_local.sh
```

## expect.json 示例

```json
{
  "constitution_scan": "fail",
  "violation_ids": ["no-magic-color"],
  "analyze": "skip"
}
```

## 本地跑（noah-app）

```bash
./.agents/noah-app/benchmarks/run_local.sh
```

## 与 Kit 关系

Kit 只提供本 README + `cases/_template/`；具体 case 跟项目走。

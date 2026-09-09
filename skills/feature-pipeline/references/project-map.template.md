# project-map（模板）

薄索引：模块路径、路由约定、共享组件入口。**禁止**长文复制 AGENTS.md。

项目包内维护，Scout / Planner 必读。

```markdown
## 模块

| feature | 路径 | 路由表 | 邻页范本 |
|---------|------|--------|----------|
| （填）  | lib/features/... | *_routers.dart | ... |

## 共享

| 用途 | 路径 |
|------|------|
| 空态 | ... |
| 弹窗 | ... |
| 网络 | ApiClient → Repository |

## 搜索顺序

1. 本 feature 目录
2. 本表邻页
3. project-map 未列 → 停止扩 scope，开 open_questions
```

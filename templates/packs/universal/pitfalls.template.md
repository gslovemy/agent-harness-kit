# 项目踩坑与防复发台账（结构化，供 supplement / patrol 自动扫描）

> 新增踩坑请保持统一表格格式；`轨道` 可填 `A`（正则静态门禁）、`B`（按需 Rule）、`C`（薄壳 Skill）；`状态` 为 `pending` 时会被 `supplement.py --scan` 自动识别为待晋升项，落盘后改为 `promoted`。

| ID | 模块 | 症状与根因 | 轨道 | 状态 |
| :--- | :--- | :--- | :---: | :---: |
| PIT-001 | example | 示例条目：在主分支直接修改未验收代码导致回滚困难 | B | promoted |

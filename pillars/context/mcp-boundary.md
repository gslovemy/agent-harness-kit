# MCP 清单与适用边界(Context 支柱 · 可迁移)

> 归属:`.agents/kit`。呼应 `doc/ai-sdlc-blueprint.md` §2「MCP 的适用边界」。
> noah-app 的实际 MCP 清单在项目包 `.agents/noah-app/mcp.plugin.json`(本文不改它,
> 只给**判据**与**条目结构示例**)。

## 一条判据:调用方是不是 LLM/Agent

MCP 化与否,不看"能不能",只看**这条边的调用方**:

- **agent ↔ 能力/数据** → 走 **MCP**。
  Scout / 编码 agent 在运行期去够 Figma、抓包代理、Swagger 文档、飞书文档、第三方工具。
  要的是**运行期发现、可插拔、跨工具标准化**(N×M 集成 → N+M)。这条缝天然模糊、
  需要模型按需选择,正是 MCP 的主场。

- **确定性 code ↔ code** → 保持**类型化接口 / CLI**。
  门禁(`constitution_scan`)、飞轮、追溯、**代码索引构建与新鲜度门禁**等基质 plumbing。
  要的是**速度、编译期安全、可测、稳定退出码**。走 MCP 等于把"一次函数调用"退化成
  "让模型猜要不要调、猜参数、解析自然语言回包",把本该确定/毫秒级/可测的机器做重做脆。

一句话:**MCP 只用于 agent-facing 的那条缝,确定性基质件不 MCP 化。**
MCP 底层也是接口(JSON-RPC),它是"为 agent↔工具特化的接口协议",**不是接口的替代品**——
不要因为"MCP 时髦"就把 CLI 门禁包一层 MCP。

## 归类速查

| 能力 | 调用方 | 形态 | 理由 |
| ---- | ---- | ---- | ---- |
| Figma 设计稿读取 | 编码/设计 agent | **MCP** | agent 运行期按需够图 |
| 抓包代理(Proxyman) | 联调 agent | **MCP** | agent↔工具,运行期发现 |
| Swagger / API 文档 | Scout / 联调 agent | **MCP** | agent 探契约 |
| 文档(飞书/Lark) | 写文档 agent | **MCP** | agent↔外部系统 |
| 代码**索引产出的语义检索** | Scout / 复用检测 agent | MCP(可选薄层)| agent 消费;底座仍是 CLI |
| 代码索引**构建 / 新鲜度门禁** | CI / 门禁脚本 | **CLI** | code↔code,退出码语义 |
| `constitution_scan` / 质量门禁 | CI / 脚本 | **CLI** | 确定、可测、毫秒级 |
| 飞轮 / 追溯 / metrics | 脚本 | **CLI / 类型化接口** | 确定性基质 |

> 关键分辨:代码索引在表里出现两行。**构建与新鲜度是 CLI**(见
> `index-interface.md` 与 `scripts/ai-gates/context_index.py`);只有把"检索"暴露给
> agent 时才可能加一层 MCP,而那层之下仍是同一份确定性索引。

## MCP 清单条目结构(占位示例,不含真实密钥)

清单形如 `{ "mcpServers": { "<name>": {…} } }`。密钥**一律走 `${ENV_VAR}` 占位**,
真值放环境/密钥库,**绝不写进清单、代码、文档或 commit**(见用户全局
`secrets-registry`:token 值绝不进代码/文档/commit)。

```jsonc
{
  "mcpServers": {
    // HTTP 型:远端 MCP 服务
    "figma": {
      "type": "http",
      "url": "https://mcp.example.com/mcp"
    },
    // 本地可执行型:桌面工具自带的 MCP server
    "proxyman": {
      "command": "/Applications/Proxyman.app/Contents/MacOS/mcp-server"
    },
    // node 脚本型:参数/基址走占位,密钥从 env 注入
    "swagger-api": {
      "command": "node",
      "args": ["${SWAGGER_MCP_SERVER_JS}"],
      "env": {
        "API_BASE_URL": "http://swagger.example.test",
        "API_DOCS_URL": "http://swagger.example.test/v3/api-docs"
      }
    },
    // npx 型:第三方 MCP 包,appId/secret 用占位
    "docs-mcp": {
      "command": "npx",
      "args": ["-y", "@vendor/docs-mcp", "mcp", "-a", "${APP_ID}", "-s", "${APP_SECRET}", "--oauth"]
    }
  }
}
```

**条目字段约定**:

- `type`(可选):`http` 表远端服务;省略则按 `command` 起本地进程。
- `command` / `args`:本地/npx 型的启动方式。
- `env`:非敏感基址明文可放;**敏感项一律 `${VAR}` 占位**。
- 命名用**能力语义**(`figma` / `swagger-api`),不用厂商内部代号,便于跨项目认。

## 加新条目前自检(防用错 MCP)

1. 调用方是 **LLM/Agent** 吗?否 → 用 CLI/类型化接口,别 MCP 化。
2. 这条能力需要**运行期发现 / 跨工具复用**吗?否 → 一次性确定调用,CLI 更省。
3. 有密钥吗?→ 只放 `${ENV}` 占位,真值进密钥库,永不入库。
4. 已有 CLI 门禁想"顺手 MCP 化"?→ 停。确定性基质件保持 CLI(速度/可测/编译期安全)。

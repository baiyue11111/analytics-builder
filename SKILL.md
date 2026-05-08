---
name: analytics-builder
description: 为任意项目扫描并搭建最合适的统计后台 — 分析项目类型、设计四维指标体系（输入/输出/过程/用户），生成数据采集 SDK、存储层、查询 API 和可视化 Dashboard，同时输出 AI 可直接查询的结构化数据接口。当用户想为项目添加统计、监控、分析、埋点、指标追踪、运营数据、数据看板，或者问"我的项目应该统计什么""帮我搭一个数据后台"时，优先使用此 skill。
---

# Analytics Builder

为任意项目搭建轻量但完整的统计后台。输出物包含四个组件：数据采集 SDK、存储层、查询 API、可视化 Dashboard。数据结构同时满足人工查看和 AI 查询需求。

## 整体流程

```
扫描项目 → 推断类型与指标 → [确认] → 生成代码 → 集成验证
```

---

## 第一步：扫描项目

运行扫描脚本，快速了解项目基本情况：

```bash
python <skill_dir>/scripts/scan_project.py <project_root>
```

脚本会输出 JSON，包含：`detected_stack`、`project_signals`、`existing_deps`、`file_patterns`。

如果脚本无法运行，手动执行以下探测：

```bash
# 检测技术栈
ls package.json requirements.txt go.mod Cargo.toml pom.xml 2>/dev/null
cat package.json 2>/dev/null | grep -E '"dependencies"' -A 50 | head -60

# 检测项目信号
grep -r "openai\|anthropic\|llm\|gpt\|claude" . --include="*.json" --include="*.ts" --include="*.py" -l 2>/dev/null | head -10
grep -r "stripe\|payment\|order\|cart" . --include="*.ts" --include="*.py" -l 2>/dev/null | head -5
grep -r "prisma\|mongoose\|sequelize\|sqlalchemy\|drizzle" . --include="*.ts" --include="*.py" -l 2>/dev/null | head -5
```

**收集关键信息：**
- 主要语言 / 框架
- 是否有 LLM API 调用（anthropic, openai, etc.）
- 是否有支付、电商相关代码
- 是否有用户认证系统
- 数据库类型（已有或缺失）
- 已有的监控/日志方案（如有）

---

## 第二步：推断项目类型与指标

参考 `references/project-types.md` 中的分类框架，根据扫描结果推断最匹配的项目类型。

**项目类型速查（判断主要信号即可）：**

| 类型 | 关键信号 |
|------|---------|
| AI Agent / 智能体 | LLM API 调用、工具调用、多轮对话、prompt |
| SaaS 产品 | 用户订阅、plan、feature flag、工作区 |
| 内容/媒体平台 | 文章、帖子、评论、阅读量、创作者 |
| 电商 | 商品、购物车、订单、支付、库存 |
| 数据/分析工具 | pipeline、数据集、转换、导出 |
| 运营/增长工具 | 活动、渠道、转化、漏斗、归因 |
| 开发者工具/API | API 调用量、延迟、错误率、SDK 使用 |
| 通用 Web 应用 | 用户、会话、页面、表单、操作 |

按四个维度组织待追踪指标（参考 `references/metric-dimensions.md` 获取各类型的默认指标集）：

- **输入（Input）**：进入系统的请求、事件、数据
- **输出（Output）**：系统产生的结果、转化、产物
- **过程（Process）**：中间环节的质量指标（延迟、成本、错误、状态）
- **用户（User）**：使用者的行为、留存、分群

---

## 第三步：与用户确认关键决策

**在此步骤必须调用 AskUserQuestion，不得跳过。** 将推断结论整理清晰后提问。

### 确认问题 1：项目类型与指标

展示你的推断结果，格式如下，然后询问：

```
我的分析：

**项目类型**：[推断类型] — [一句话说明依据]

**建议追踪指标**：
- 输入：[指标1]、[指标2]...
- 输出：[指标1]、[指标2]...
- 过程：[指标1]、[指标2]...
- 用户：[指标1]、[指标2]...

这个判断准确吗？有需要增减的指标？
```

### 确认问题 2：技术方案（如有多选项）

根据项目已有技术栈提供选项，例如：

- 项目已有 Postgres → 直接使用，还是单独建 analytics 库？
- 无数据库 → SQLite（简单本地）还是 Postgres（生产级）？
- 是否接受新增 `better-sqlite3` / `@prisma/client` 等依赖？

### 确认问题 3：数据更新模式

```
数据更新需求是：
A. 实时写入（每次事件即刻记录，适合需要实时 Dashboard）
B. 批量分析（定时聚合，适合离线报表、成本敏感场景）
C. 混合（关键指标实时 + 历史数据批量聚合）
```

### 确认问题 4：Dashboard 访问控制

```
Dashboard 如何访问？
A. 无需鉴权（本地开发 / 内网工具）
B. 简单密钥（环境变量 ANALYTICS_SECRET）
C. 接入已有用户认证系统（告诉我你用的是哪个）
```

---

## 第四步：生成统计后台

根据确认结果，参考 `references/tech-stack-templates.md` 中对应技术栈的模板，生成以下四个组件：

### 组件 1：数据采集 SDK

位置：`lib/analytics.ts`（或 `analytics.py` / `analytics.go`，随项目语言）

职责：提供轻量的事件记录函数，供业务代码埋点调用。

```typescript
// 最小接口示例（实际按项目调整）
track(event: string, properties: Record<string, unknown>): Promise<void>
trackUser(userId: string, traits: Record<string, unknown>): Promise<void>
```

**原则：**
- 异步、非阻塞，失败不影响主业务
- 本地开发时可 console.log，生产时写 DB
- 支持 batch flush（减少 DB 压力）

### 组件 2：存储层

根据选定方案生成：
- **数据库 schema**：至少包含 `events` 表（id, event_name, user_id, properties jsonb, created_at）和按维度建立的聚合表
- **迁移文件**：`migrations/001_analytics_init.sql` 或 Prisma schema
- **索引设计**：`event_name + created_at` 复合索引，`user_id` 索引

### 组件 3：查询 API

位置：`app/api/analytics/` 或独立 API 文件

提供两类端点：

**人工 Dashboard 用：**
```
GET /api/analytics/overview?period=7d
GET /api/analytics/metrics/:name?period=
GET /api/analytics/users/cohorts
```

**AI 查询用（结构化，固定响应格式）：**
```
GET /api/analytics/query
  ?dimension=input|output|process|user
  &metric=<name>
  &from=<iso>&to=<iso>
  &group_by=<field>
```

AI 查询响应格式固定为：
```json
{
  "metric": "string",
  "dimension": "input|output|process|user",
  "period": { "from": "iso", "to": "iso" },
  "data": [{ "timestamp": "iso", "value": number, "labels": {} }],
  "summary": { "total": number, "mean": number, "trend": "+12%" }
}
```

### 组件 4：Dashboard UI

参考 `references/tech-stack-templates.md` 中对应框架的 Dashboard 模板。

**必须包含：**
- 顶部：时间范围选择器（今天/7天/30天/自定义）
- 四个区域分别对应四个维度（输入/输出/过程/用户），每个区域 2-4 个关键指标卡片
- 每个指标：数字 + 环比变化 + 简单折线图
- 底部：原始事件流表格（分页）

**技术选型优先级：**
1. 项目已有图表库 → 直接用
2. Next.js 项目 → 推荐 `recharts` 或 `@tremor/react`
3. 纯 HTML → 用 Chart.js CDN（零依赖）

---

## 第五步：集成与验证

生成代码后执行：

```bash
# 1. 初始化数据库（如需）
npm run db:migrate

# 2. 写一条测试事件
node -e "const { track } = require('./lib/analytics'); track('test_event', { source: 'setup' })"

# 3. 验证 API
curl http://localhost:3000/api/analytics/overview

# 4. 打开 Dashboard
open http://localhost:3000/dashboard
```

如果项目有开发服务器，启动它并截图验证 Dashboard 正常渲染。

---

## 文件输出清单

生成完毕后，向用户展示清单：

```
已生成以下文件：
├── lib/analytics.ts              # 数据采集 SDK
├── migrations/001_analytics.sql  # 数据库迁移
├── app/api/analytics/            # 查询 API
│   ├── overview/route.ts
│   ├── metrics/[name]/route.ts
│   └── query/route.ts
├── app/dashboard/page.tsx        # Dashboard UI
└── app/dashboard/components/
    ├── MetricCard.tsx
    ├── TimeSeriesChart.tsx
    └── EventTable.tsx
```

同时告知用户：
1. 如何在业务代码中调用 `track()`
2. 如何访问 Dashboard（URL + 鉴权方式）
3. AI 如何查询数据（给出示例 curl 命令）

---

## 参考文件说明

- `references/project-types.md` — 各类型项目的详细指标建议（需要时读取）
- `references/metric-dimensions.md` — 四维指标体系详解
- `references/tech-stack-templates.md` — Next.js / FastAPI / Express 代码模板（生成代码时读取）
- `scripts/scan_project.py` — 项目扫描脚本

# analytics-builder

A Claude Code skill that scans any project and builds the most suitable analytics backend — tailored to your project type, with SDK, storage, query API, and dashboard UI.

## Install

**推荐方式（via skills CLI）：**

```bash
npx skills add baiyue11111/analytics-builder
```

**备用方式（直接安装）：**

```bash
npx analytics-builder
```

两种方式都会将 skill 安装到 `~/.claude/skills/analytics-builder/`，重启 Claude Code 后生效。

## Uninstall

```bash
npx analytics-builder --remove
```

## What it does

1. **Scans** your project (stack, dependencies, code signals)
2. **Infers** project type (AI Agent, SaaS, e-commerce, data pipeline, etc.)
3. **Proposes** metrics across 4 dimensions: Input / Output / Process / User
4. **Confirms** key decisions via interactive questions
5. **Generates** 4 components:
   - Data collection SDK (`track()` function)
   - Storage layer (SQL schema + migrations)
   - Query API (human dashboard + AI-queryable structured endpoint)
   - Dashboard UI (charts, metric cards, event table)

## Supported stacks

- **Next.js** (App Router + TypeScript) + SQLite or Postgres
- **FastAPI** (Python) + SQLite
- **Express.js** (Node.js) + Postgres
- **Plain HTML** (zero-dependency, Chart.js CDN)

## AI query format

All `/api/analytics/query` endpoints return a consistent structure that AI agents can parse directly:

```json
{
  "metric": "llm_cost_usd",
  "dimension": "process",
  "period": { "from": "2025-01-01", "to": "2025-01-08" },
  "data": [{ "timestamp": "2025-01-01", "value": 12.45, "labels": {} }],
  "summary": { "total": 87.3, "mean": 12.47, "trend": "+8%" }
}
```

## Project types detected

| Type | Key signals |
|------|-------------|
| AI Agent | openai, anthropic, llm, tool_use |
| SaaS | subscription, billing, trial, plan |
| E-commerce | cart, order, stripe, inventory |
| Data pipeline | pipeline, job, transform, cron |
| Content platform | article, post, comment, creator |
| Developer tools | api_key, rate_limit, webhook, sdk |
| Marketing ops | campaign, funnel, utm_, ab_test |
| Generic web app | (fallback) |

## License

MIT

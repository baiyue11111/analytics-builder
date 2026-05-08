# 技术栈代码模板

按框架分类。生成代码时读取对应章节，其余可跳过。

---

## Next.js（App Router + TypeScript）

### 数据库 Schema（SQLite / Postgres 通用 SQL）

```sql
-- migrations/001_analytics_init.sql
CREATE TABLE IF NOT EXISTS analytics_events (
  id          TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  event_name  TEXT NOT NULL,
  user_id     TEXT,
  session_id  TEXT,
  properties  TEXT NOT NULL DEFAULT '{}',
  created_at  DATETIME NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_events_name_time ON analytics_events(event_name, created_at);
CREATE INDEX idx_events_user ON analytics_events(user_id, created_at);
-- Postgres: 将 TEXT (properties) → JSONB, DATETIME → TIMESTAMPTZ DEFAULT NOW()
```

### 数据采集 SDK（lib/analytics.ts）

```typescript
import Database from "better-sqlite3";
import path from "path";

const DB_PATH = process.env.ANALYTICS_DB_PATH || path.join(process.cwd(), "analytics.db");

function getDb() {
  const db = new Database(DB_PATH);
  db.pragma("journal_mode = WAL");
  return db;
}

export function track(
  eventName: string,
  properties: Record<string, unknown> = {},
  userId?: string
) {
  setImmediate(() => {
    try {
      const db = getDb();
      db.prepare(
        `INSERT INTO analytics_events (event_name, user_id, properties) VALUES (?, ?, ?)`
      ).run(eventName, userId ?? null, JSON.stringify(properties));
      db.close();
    } catch (e) {
      if (process.env.NODE_ENV === "development") console.error("[analytics]", e);
    }
  });
}
```

### 查询 API（app/api/analytics/overview/route.ts）

```typescript
import { NextRequest, NextResponse } from "next/server";
import Database from "better-sqlite3";
import path from "path";

function checkAuth(req: NextRequest) {
  const secret = process.env.ANALYTICS_SECRET;
  if (!secret) return true;
  return req.nextUrl.searchParams.get("secret") === secret;
}

export function GET(req: NextRequest) {
  if (!checkAuth(req)) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  const days = req.nextUrl.searchParams.get("period") === "30d" ? 30 : 7;
  const db = new Database(
    process.env.ANALYTICS_DB_PATH || path.join(process.cwd(), "analytics.db"),
    { readonly: true }
  );
  const total = (db.prepare(`SELECT COUNT(*) as c FROM analytics_events WHERE created_at > datetime('now','-${days} days')`).get() as any).c;
  const users = (db.prepare(`SELECT COUNT(DISTINCT user_id) as c FROM analytics_events WHERE user_id IS NOT NULL AND created_at > datetime('now','-${days} days')`).get() as any).c;
  const top = db.prepare(`SELECT event_name, COUNT(*) as count FROM analytics_events WHERE created_at > datetime('now','-${days} days') GROUP BY event_name ORDER BY count DESC LIMIT 10`).all();
  db.close();
  return NextResponse.json({ total_events: total, unique_users: users, top_events: top });
}
```

### AI 通用查询 API（app/api/analytics/query/route.ts）

```typescript
import { NextRequest, NextResponse } from "next/server";
import Database from "better-sqlite3";
import path from "path";

export function GET(req: NextRequest) {
  const { searchParams } = req.nextUrl;
  const metric = searchParams.get("metric") || "total_events";
  const dimension = searchParams.get("dimension") || "process";
  const from = searchParams.get("from") || new Date(Date.now() - 7 * 86400000).toISOString();
  const to = searchParams.get("to") || new Date().toISOString();
  const db = new Database(
    process.env.ANALYTICS_DB_PATH || path.join(process.cwd(), "analytics.db"),
    { readonly: true }
  );
  const rows = db.prepare(
    `SELECT date(created_at) as timestamp, COUNT(*) as value FROM analytics_events WHERE created_at BETWEEN ? AND ? GROUP BY date(created_at) ORDER BY timestamp`
  ).all(from, to) as Array<{ timestamp: string; value: number }>;
  db.close();
  const data = rows.map(r => ({ ...r, labels: {} }));
  const total = data.reduce((s, r) => s + r.value, 0);
  return NextResponse.json({
    metric, dimension,
    period: { from, to },
    data,
    summary: { total, mean: data.length ? Math.round(total / data.length) : 0, trend: null }
  });
}
```

---

## FastAPI（Python）

### 数据采集 SDK（analytics.py）

```python
import sqlite3, json, threading, os, uuid
from datetime import datetime

DB_PATH = os.environ.get("ANALYTICS_DB_PATH", "analytics.db")

def _init_db(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS analytics_events (
        id TEXT PRIMARY KEY, event_name TEXT NOT NULL, user_id TEXT,
        properties TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_name_time ON analytics_events(event_name, created_at)")
    conn.commit()

def track(event_name: str, properties: dict = None, user_id: str = None):
    def _write():
        try:
            conn = sqlite3.connect(DB_PATH)
            _init_db(conn)
            conn.execute(
                "INSERT INTO analytics_events (id, event_name, user_id, properties, created_at) VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), event_name, user_id, json.dumps(properties or {}), datetime.utcnow().isoformat())
            )
            conn.commit(); conn.close()
        except Exception as e:
            if os.environ.get("DEBUG"): print(f"[analytics] {e}")
    threading.Thread(target=_write, daemon=True).start()
```

### API 路由（routers/analytics.py）

```python
from fastapi import APIRouter, Query, HTTPException, Header
from datetime import datetime, timedelta
import sqlite3, json, os

router = APIRouter(prefix="/api/analytics")
DB_PATH = os.environ.get("ANALYTICS_DB_PATH", "analytics.db")

@router.get("/overview")
def overview(period: str = "7d", x_analytics_secret: str = Header(None)):
    secret = os.environ.get("ANALYTICS_SECRET")
    if secret and x_analytics_secret != secret:
        raise HTTPException(status_code=401)
    days = 30 if period == "30d" else 1 if period == "1d" else 7
    since = (datetime.utcnow() - timedelta(days=days)).isoformat()
    conn = sqlite3.connect(DB_PATH)
    total = conn.execute("SELECT COUNT(*) FROM analytics_events WHERE created_at > ?", (since,)).fetchone()[0]
    users = conn.execute("SELECT COUNT(DISTINCT user_id) FROM analytics_events WHERE user_id IS NOT NULL AND created_at > ?", (since,)).fetchone()[0]
    top = conn.execute("SELECT event_name, COUNT(*) as cnt FROM analytics_events WHERE created_at > ? GROUP BY event_name ORDER BY cnt DESC LIMIT 10", (since,)).fetchall()
    conn.close()
    return {"total_events": total, "unique_users": users, "top_events": [{"event_name": r[0], "count": r[1]} for r in top]}

@router.get("/query")
def query(metric: str = "total_events", dimension: str = "process",
          from_: str = Query(None, alias="from"), to: str = None):
    from_ = from_ or (datetime.utcnow() - timedelta(days=7)).isoformat()
    to = to or datetime.utcnow().isoformat()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT date(created_at) as ts, COUNT(*) as v FROM analytics_events WHERE created_at BETWEEN ? AND ? GROUP BY ts ORDER BY ts",
        (from_, to)
    ).fetchall()
    conn.close()
    data = [{"timestamp": r[0], "value": r[1], "labels": {}} for r in rows]
    total = sum(r["value"] for r in data)
    return {"metric": metric, "dimension": dimension, "period": {"from": from_, "to": to},
            "data": data, "summary": {"total": total, "mean": round(total/len(data)) if data else 0, "trend": None}}
```

---

## Express.js（Node.js）

### 数据采集 SDK（lib/analytics.js）

```javascript
const Database = require("better-sqlite3");
const path = require("path");
const db = new Database(process.env.ANALYTICS_DB_PATH || path.join(__dirname, "../analytics.db"));
db.pragma("journal_mode = WAL");
db.exec(`CREATE TABLE IF NOT EXISTS analytics_events (
  id TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  event_name TEXT NOT NULL, user_id TEXT,
  properties TEXT NOT NULL DEFAULT '{}',
  created_at DATETIME DEFAULT (datetime('now'))
); CREATE INDEX IF NOT EXISTS idx_name_time ON analytics_events(event_name, created_at);`);
const insert = db.prepare("INSERT INTO analytics_events (event_name, user_id, properties) VALUES (?, ?, ?)");
function track(eventName, properties = {}, userId = null) {
  setImmediate(() => {
    try { insert.run(eventName, userId, JSON.stringify(properties)); }
    catch (e) { if (process.env.NODE_ENV === "development") console.error("[analytics]", e); }
  });
}
module.exports = { track };
```

---

## 依赖安装

| 框架 | 命令 |
|------|------|
| Next.js + SQLite | `npm install better-sqlite3` |
| Next.js + Postgres | `npm install @vercel/postgres` |
| Next.js 图表 | `npm install recharts` |
| FastAPI | `pip install fastapi uvicorn` |
| Express + SQLite | `npm install better-sqlite3` |

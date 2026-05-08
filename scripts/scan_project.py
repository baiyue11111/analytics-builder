#!/usr/bin/env python3
"""
Project Scanner for analytics-builder skill.
Usage: python scan_project.py <project_root>
Output: JSON to stdout with detected stack, signals, and recommendations.
"""
import sys, os, json, re
from pathlib import Path

def read_safe(path, max_bytes=32768):
    try: return path.read_text(encoding="utf-8", errors="ignore")[:max_bytes]
    except: return ""

def detect_stack(root):
    stack = {"language": "unknown", "framework": "unknown", "runtime": "unknown"}
    pkg = root / "package.json"
    if pkg.exists():
        try:
            data = json.loads(read_safe(pkg))
            deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
            stack["language"] = "typescript" if (root / "tsconfig.json").exists() else "javascript"
            stack["runtime"] = "node"
            if "next" in deps: stack["framework"] = "nextjs"
            elif "express" in deps: stack["framework"] = "express"
            elif "fastify" in deps: stack["framework"] = "fastify"
            elif "hono" in deps: stack["framework"] = "hono"
            else: stack["framework"] = "node"
        except: stack["framework"] = "node"
    elif (root / "requirements.txt").exists() or (root / "pyproject.toml").exists():
        stack["language"] = "python"; stack["runtime"] = "python"
        combined = read_safe(root / "requirements.txt") + read_safe(root / "pyproject.toml")
        if "fastapi" in combined.lower(): stack["framework"] = "fastapi"
        elif "flask" in combined.lower(): stack["framework"] = "flask"
        elif "django" in combined.lower(): stack["framework"] = "django"
        else: stack["framework"] = "python"
    elif (root / "go.mod").exists():
        stack["language"] = "go"; stack["runtime"] = "go"; stack["framework"] = "go"
    return stack

def detect_existing_db(root):
    dbs = []
    if (root / "package.json").exists():
        content = read_safe(root / "package.json")
        for db, kws in {"postgres":["pg","postgres","@vercel/postgres","neon","supabase"],
                        "sqlite":["better-sqlite3","sqlite3","libsql"],
                        "mongodb":["mongodb","mongoose"],"prisma":["prisma","@prisma/client"],
                        "drizzle":["drizzle-orm"]}.items():
            if any(k in content for k in kws): dbs.append(db)
    if (root / "requirements.txt").exists():
        content = read_safe(root / "requirements.txt").lower()
        for db, kws in {"postgres":["psycopg","asyncpg"],"sqlalchemy":["sqlalchemy"],"mongodb":["pymongo"]}.items():
            if any(k in content for k in kws): dbs.append(db)
    return list(set(dbs))

def detect_signals(root):
    signals = {"ai_agent":0,"saas":0,"ecommerce":0,"content_platform":0,
               "data_pipeline":0,"devtools_api":0,"marketing_ops":0}
    patterns = {
        "ai_agent": [r"openai",r"anthropic",r"claude",r"gpt-",r"llm",r"tool_use",r"agent"],
        "saas": [r"subscription",r"plan\b",r"workspace",r"billing",r"trial\b"],
        "ecommerce": [r"cart",r"order",r"checkout",r"stripe",r"inventory"],
        "content_platform": [r"article",r"post\b",r"comment",r"like\b",r"creator"],
        "data_pipeline": [r"pipeline",r"job\b",r"transform",r"dataset",r"cron"],
        "devtools_api": [r"api.?key",r"rate.?limit",r"sdk\b",r"webhook"],
        "marketing_ops": [r"campaign",r"funnel",r"utm_",r"ab.?test"]
    }
    ignored = {".git","node_modules","__pycache__",".next","dist","build",".venv"}
    exts = {".ts",".tsx",".js",".jsx",".py",".go"}
    for dp, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ignored]
        for fn in files:
            if not any(fn.endswith(e) for e in exts): continue
            content = read_safe(Path(dp)/fn, 8192).lower()
            for k, pats in patterns.items():
                if any(re.search(p, content) for p in pats): signals[k] += 1
    return signals

def rank_type(signals):
    sorted_s = sorted(signals.items(), key=lambda x: x[1], reverse=True)
    best, score = sorted_s[0]
    if score == 0: return ("generic_web", "low", [])
    total = sum(s for _, s in sorted_s)
    conf = "high" if score/total > .5 else "medium" if score/total > .3 else "low"
    alts = [n for n, s in sorted_s[1:3] if s > 0]
    return (best, conf, alts)

def main():
    if len(sys.argv) < 2:
        print("Usage: scan_project.py <project_root>", file=sys.stderr); sys.exit(1)
    root = Path(sys.argv[1]).resolve()
    if not root.is_dir():
        print(f"Error: {root} is not a directory", file=sys.stderr); sys.exit(1)
    result = {
        "project_root": str(root),
        "detected_stack": detect_stack(root),
        "existing_databases": detect_existing_db(root),
        "project_signals": detect_signals(root),
    }
    pt, conf, alts = rank_type(result["project_signals"])
    result["inferred_project_type"] = {"primary": pt, "confidence": conf, "alternatives": alts}
    dbs = result["existing_databases"]
    result["storage_recommendation"] = (
        f"Use existing: {', '.join(dbs)}" if dbs else
        "Add better-sqlite3 (dev) or Postgres (prod)" if result["detected_stack"]["runtime"] == "node" else
        "SQLite (built-in) or Postgres via psycopg2"
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()

# ContextForge — Roadmap

## Priority Score: 89/100
Impact: 5.0 | Novelty: 4.5 | Virality: 4.5

### Month 1–2: Indexer
- [ ] Rust indexer with tree-sitter (TS, Python, Go)
- [ ] SQLite metadata store
- [ ] Incremental re-indexing

### Month 2–3: Pack Planner
- [ ] Token budget model
- [ ] 3 pack recipes (bug-fix, review, refactor)
- [ ] Explainability: why each file included

### Month 3–4: MCP + Integration
- [ ] MCP server (stdio + HTTP)
- [ ] CLI tool
- [ ] Continue integration

### Month 4–6: Team Mode
- [ ] Postgres+pgvector for shared indexes
- [ ] Monorepo optimized indexing
- [ ] Analytics on token savings

## Effort
- Solo MVP: 3.5–4.5 PM
- Team of 3: 5.5–7 PM (~7–10 weeks elapsed)

## Demo Plan
1. Index a popular monorepo (e.g., Next.js)
2. Run same task with/without ContextForge context
3. Show: files searched, tokens used, result quality
4. Post: "120k lines → 14k tokens, same answer quality"

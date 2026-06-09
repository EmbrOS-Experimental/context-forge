# ContextForge — Architecture

## Stack
- **Indexer**: Rust + tree-sitter (incremental parsing, AST-aware)
- **Metadata Store**: SQLite (local) / DuckDB (analytical) / Postgres+pgvector (team)
- **API/MCP Layer**: TypeScript
- **Integration**: MCP server (stdio/HTTP) + CLI

## Data Flow
```
Git Repo → Rust Indexer (tree-sitter) → SQLite/DuckDB
                                            ↓
                                    Pack Planner (task + budget)
                                            ↓
                                    MCP Server / CLI
                                            ↓
                                    Agent (Continue, Aider, etc.)
```

## MVP Scope (3.5–4.5 PM solo, 5.5–7 PM team of 3)
1. Multi-language incremental indexer (TS, Python, Go first)
2. Pack planner with 3 recipes (bug-fix, review, refactor)
3. MCP server + basic CLI
4. One integration: Continue agent mode

## Pack Recipe Example
```yaml
recipe: bug-fix
token_budget: 15000
include:
  - modified_files: true
  - related_symbols: depth=2
  - test_files: matching
  - recent_commits: 10
  - docs: adrs_only
ranking:
  - symbol_frequency: 0.4
  - recency: 0.3
  - test_proximity: 0.3
```

## Risks & Mitigations
| Risk | Mitigation |
|------|------------|
| Language coverage | Start TS/Python/God, tree-sitter covers 50+ |
| Bad ranking | Show inclusion reason, conservative fallback to search |
| Index staleness | Incremental re-indexing, git hook integration |

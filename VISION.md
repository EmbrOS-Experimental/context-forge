# ContextForge — Vision

## Elevator Pitch
Compile any repository into a **task-aware context pack** that any coding agent can consume through CLI, SDK, or MCP.

## The Problem
Aider generates a repo map. Gitingest turns repos into prompt digests. But these are ad hoc — tied to one prompt pattern or one editing surface. There's no tool that is **task-aware, token-budgeted, incremental, AND cross-agent**.

## User Stories
1. Developer asks: "fix the OAuth refresh bug" or "review this database migration"
2. ContextForge returns the minimal useful bundle: hot files, related symbols, test files, README/ADR fragments, recent commits, evidence links
3. Teams save pack recipes for bug-fixing, PR review, refactors, docs work, security analysis

## Core Features
- Multi-language incremental indexer (tree-sitter)
- Task-aware pack planner with token budgets
- Pack recipes (bug-fix, review, refactor, docs, security)
- MCP server interface for downstream agents
- Explainability: why each file was included
- Incremental updates (only re-index changed files)
- Local-first: SQLite/DuckDB, optional Postgres+pgvector for teams

## What Makes It Different
- **Task-aware**: same repo, different packs for different tasks
- **Token-budgeted**: respects LLM context limits
- **Incremental**: re-indexes only what changed
- **Cross-agent**: MCP interface, works with any agent
- **Explainable**: every file has an inclusion reason

## Virality Hooks
- "We compressed a 120k-line repo into a 14k-token pack"
- "The agent stopped scanning 400 files and only needed 11"
- Side-by-side: same task with vs without ContextForge

## License
Apache-2.0

## Monetization
Private-repo indexing, managed cache/sync for monorepos, enterprise connectors, token efficiency analytics

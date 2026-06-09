"""ContextForge CLI — index, pack, search, serve."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.syntax import Syntax

from contextforge.core.models import PackRecipe
from contextforge.indexer.code_indexer import CodeIndexer
from contextforge.planner.pack_planner import PackPlanner

console = Console()


@click.group()
@click.version_option(version="0.1.0", prog_name="contextforge")
def cf() -> None:
    """ContextForge — Compile repos into task-aware context packs."""
    pass


@cf.command()
@click.argument("repo_path", type=click.Path(exists=True), default=".")
@click.option("--output", "-o", default=None, help="Output index file (default: .contextforge/index.json)")
@click.option("--incremental", is_flag=True, help="Only re-index changed files")
@click.option("--json-output", is_flag=True, help="Output as JSON")
def index(
    repo_path: str,
    output: Optional[str],
    incremental: bool,
    json_output: bool,
) -> None:
    """Index a codebase — extract symbols, imports, and dependencies."""
    indexer = CodeIndexer(repo_path)
    idx = indexer.build_index(incremental=incremental)

    if json_output:
        console.print(json.dumps({
            "repo": idx.repo_path,
            "files": idx.total_files,
            "symbols": idx.total_symbols,
            "languages": list(set(f.language for f in idx.files.values())),
        }, indent=2))
        return

    # Save index
    index_dir = Path(repo_path) / ".contextforge"
    index_dir.mkdir(exist_ok=True)
    index_file = Path(output) if output else index_dir / "index.json"
    
    # Simple JSON serialization
    data = {
        "repo_path": idx.repo_path,
        "total_files": idx.total_files,
        "total_symbols": idx.total_symbols,
        "files": {
            path: {
                "language": f.language,
                "size_bytes": f.size_bytes,
                "line_count": f.line_count,
                "symbols": [{"name": s.name, "type": s.symbol_type.value, "line": s.line_start} for s in f.symbols],
                "imports": f.imports[:20],
            }
            for path, f in idx.files.items()
        },
    }
    index_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # Summary
    languages = {}
    for f in idx.files.values():
        languages[f.language] = languages.get(f.language, 0) + 1

    console.print(Panel(
        f"[bold]Indexed {idx.total_files} files, {idx.total_symbols} symbols[/bold]\n"
        f"Languages: {', '.join(f'{k} ({v})' for k, v in sorted(languages.items(), key=lambda x: -x[1]))}\n"
        f"Index saved to: [cyan]{index_file}[/cyan]",
        title="ContextForge Index",
        border_style="orange",
    ))


@cf.command()
@click.argument("task")
@click.option("--repo", "-r", default=".", help="Repository path")
@click.option("--recipe", "-c", default="bugfix",
              type=click.Choice(["bugfix", "pr_review", "refactor", "docs", "security", "onboarding"]),
              help="Pack recipe")
@click.option("--max-tokens", "-t", default=16000, help="Max token budget")
@click.option("--target", "-f", multiple=True, help="Target file(s) to include")
@click.option("--output", "-o", default=None, help="Output file (default: print to stdout)")
@click.option("--format", "fmt", default="markdown",
              type=click.Choice(["markdown", "json", "text"]),
              help="Output format")
def pack(
    task: str,
    repo: str,
    recipe: str,
    max_tokens: int,
    target: tuple[str, ...],
    output: Optional[str],
    fmt: str,
) -> None:
    """Create a context pack for a task."""
    # Load or build index
    index_dir = Path(repo) / ".contextforge"
    index_file = index_dir / "index.json"
    
    if not index_file.exists():
        console.print("[yellow]No index found. Building now...[/yellow]")
        indexer = CodeIndexer(repo)
        idx = indexer.build_index()
    else:
        # Rebuild from scratch for now (could load from index file)
        indexer = CodeIndexer(repo)
        idx = indexer.build_index()

    # Create pack
    recipe_enum = PackRecipe(recipe)
    planner = PackPlanner(idx)
    pack = planner.create_pack(
        task_description=task,
        recipe=recipe_enum,
        max_tokens=max_tokens,
        target_files=list(target) if target else None,
    )

    # Format output
    if fmt == "json":
        result = json.dumps({
            "id": pack.id,
            "recipe": pack.recipe.value,
            "files_selected": pack.files_selected,
            "total_files_in_repo": pack.total_files_in_repo,
            "compression_ratio": pack.compression_ratio,
            "used_tokens": pack.used_tokens,
            "max_tokens": pack.max_tokens,
            "files": [
                {
                    "path": f.path,
                    "language": f.language,
                    "tokens": f.token_estimate,
                    "relevance": f.relevance_score,
                    "reason": f.reason,
                }
                for f in pack.files
            ],
            "evidence": [
                {
                    "file": e.file_path,
                    "reason": e.reason,
                    "score": e.relevance_score,
                    "matched_symbols": e.matched_symbols,
                    "matched_keywords": e.matched_keywords,
                }
                for e in pack.evidence
            ],
        }, indent=2)
    elif fmt == "text":
        lines = [f"# Context Pack: {task}\n"]
        lines.append(f"Recipe: {recipe} | Files: {pack.files_selected}/{pack.total_files_in_repo} | Tokens: {pack.used_tokens}/{pack.max_tokens}\n")
        for f in pack.files:
            lines.append(f"\n## {f.path} ({f.language}, {f.token_estimate} tokens, relevance: {f.relevance_score:.1f})")
            lines.append(f"Reason: {f.reason}")
            lines.append(f"```{f.language}")
            lines.append(f.content)
            lines.append("```")
        result = "\n".join(lines)
    else:  # markdown
        lines = [f"# 📦 Context Pack: {task}\n"]
        lines.append(f"**Recipe:** `{recipe}` | **Files:** {pack.files_selected}/{pack.total_files_in_repo} | **Tokens:** {pack.used_tokens:,}/{pack.max_tokens:,} | **Compression:** {pack.compression_ratio:.1%}\n")
        lines.append("## Files\n")
        for f in pack.files:
            lines.append(f"### `{f.path}` ({f.language}) — {f.token_estimate} tokens")
            lines.append(f"**Relevance:** {f.relevance_score:.1f} | **Reason:** {f.reason}\n")
            lines.append(f"```{f.language}")
            lines.append(f.content[:3000])  # Limit output
            if len(f.content) > 3000:
                lines.append(f"\n... ({f.line_count} lines total)")
            lines.append("```\n")
        result = "\n".join(lines)

    if output:
        Path(output).write_text(result, encoding="utf-8")
        console.print(f"[green]Pack saved to:[/green] {output}")
    else:
        console.print(result)

    # Summary
    console.print(Panel(
        f"[bold]Pack created:[/bold] {pack.files_selected} files selected\n"
        f"[bold]Compression:[/bold] {pack.compression_ratio:.1%} of repo\n"
        f"[bold]Tokens:[/bold] {pack.used_tokens:,}/{pack.max_tokens:,}\n"
        f"[bold]Recipe:[/bold] {recipe}",
        title="ContextForge Pack",
        border_style="orange",
    ))


@cf.command()
@click.argument("query")
@click.option("--repo", "-r", default=".", help="Repository path")
@click.option("--limit", "-n", default=10, help="Max results")
def search(query: str, repo: str, limit: int) -> None:
    """Search for symbols in the indexed codebase."""
    indexer = CodeIndexer(repo)
    idx = indexer.build_index()
    results = indexer.search_symbols(query)[:limit]

    if not results:
        console.print(f"[dim]No symbols matching '{query}'[/dim]")
        return

    table = Table(title=f"Symbol Search: '{query}'")
    table.add_column("Name", style="bold")
    table.add_column("Type", style="cyan")
    table.add_column("File", style="dim")
    table.add_column("Line", justify="right")
    table.add_column("Signature", max_width=50)

    for sym in results:
        table.add_row(
            sym.name,
            sym.symbol_type.value,
            sym.file_path,
            str(sym.line_start),
            sym.signature[:60],
        )

    console.print(table)


@cf.command()
@click.argument("file_path")
@click.option("--repo", "-r", default=".", help="Repository path")
@click.option("--depth", "-d", default=1, help="Dependency depth")
def related(file_path: str, repo: str, depth: int) -> None:
    """Show files related to a given file (imports, imported_by)."""
    indexer = CodeIndexer(repo)
    idx = indexer.build_index()
    related_files = indexer.get_related_files(file_path, depth=depth)

    if not related_files:
        console.print(f"[dim]No related files found for '{file_path}'[/dim]")
        return

    table = Table(title=f"Related to: {file_path}")
    table.add_column("File", style="cyan")
    table.add_column("Language")
    table.add_column("Symbols", justify="right")

    for path in related_files:
        cf = idx.files.get(path)
        if cf:
            table.add_row(path, cf.language, str(len(cf.symbols)))

    console.print(table)


@cf.command()
@click.argument("repo_path", type=click.Path(exists=True), default=".")
def stats(repo_path: str) -> None:
    """Show codebase statistics."""
    indexer = CodeIndexer(repo_path)
    idx = indexer.build_index()

    languages = {}
    total_lines = 0
    for f in idx.files.values():
        languages[f.language] = languages.get(f.language, 0) + 1
        total_lines += f.line_count

    console.print(Panel(
        f"[bold]Repo:[/bold] {repo_path}\n"
        f"[bold]Files:[/bold] {idx.total_files}\n"
        f"[bold]Symbols:[/bold] {idx.total_symbols}\n"
        f"[bold]Lines:[/bold] {total_lines:,}\n"
        f"[bold]Languages:[/bold] {', '.join(f'{k} ({v})' for k, v in sorted(languages.items(), key=lambda x: -x[1]))}",
        title="ContextForge Stats",
        border_style="orange",
    ))


def main() -> None:
    cf()

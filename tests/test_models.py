"""Tests for core models."""

from __future__ import annotations

from contextforge.core.models import (
    CodeFile,
    CodebaseIndex,
    ContextPack,
    FileEvidence,
    PackFile,
    PackRecipe,
    Symbol,
    SymbolType,
)
from contextforge.planner.pack_planner import estimate_tokens


def test_symbol_creation():
    sym = Symbol(
        name="authenticate",
        symbol_type=SymbolType.FUNCTION,
        file_path="auth.py",
        line_start=5,
        line_end=10,
    )
    assert sym.name == "authenticate"
    assert sym.symbol_type == SymbolType.FUNCTION


def test_code_file_creation():
    cf = CodeFile(
        path="auth.py",
        language="python",
        symbols=[Symbol(name="fn", symbol_type=SymbolType.FUNCTION, file_path="auth.py", line_start=1, line_end=5)],
    )
    assert cf.path == "auth.py"
    assert len(cf.symbols) == 1


def test_codebase_index():
    idx = CodebaseIndex(repo_path="/tmp/repo")
    assert idx.total_files == 0
    
    idx.files["test.py"] = CodeFile(path="test.py", language="python")
    idx.total_files = 1
    assert idx.total_files == 1


def test_context_pack():
    pack = ContextPack(
        recipe=PackRecipe.BUGBUG,
        task_description="Fix login bug",
        max_tokens=8000,
    )
    assert pack.recipe == PackRecipe.BUGBUG
    assert pack.max_tokens == 8000
    assert pack.files_selected == 0


def test_file_evidence():
    ev = FileEvidence(
        file_path="auth.py",
        reason="Contains the authenticate function",
        relevance_score=8.5,
        matched_symbols=["authenticate", "verify_token"],
        matched_keywords=["auth", "login"],
    )
    assert ev.relevance_score == 8.5
    assert len(ev.matched_symbols) == 2


def test_pack_recipe_enum():
    assert PackRecipe.BUGBUG.value == "bugfix"
    assert PackRecipe.PR_REVIEW.value == "pr_review"
    assert PackRecipe.SECURITY.value == "security"


def test_estimate_tokens():
    assert estimate_tokens("x" * 100) == 25
    assert estimate_tokens("") == 0
    assert estimate_tokens("hello") == 1

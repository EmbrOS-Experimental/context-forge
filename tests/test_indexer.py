"""Tests for the code indexer."""

from __future__ import annotations

from pathlib import Path

from contextforge.core.models import SymbolType
from contextforge.indexer.code_indexer import (
    CodeIndexer,
    detect_language,
    is_indexable,
    should_skip_dir,
)


def test_detect_language():
    assert detect_language("test.py") == "python"
    assert detect_language("app.ts") == "typescript"
    assert detect_language("main.go") == "go"
    assert detect_language("readme.md") == "unknown"


def test_is_indexable(sample_repo):
    assert is_indexable(sample_repo / "auth.py") is True
    assert is_indexable(sample_repo / "test_auth.py") is True
    assert is_indexable(sample_repo / "README.md") is False
    assert is_indexable(sample_repo / ".hidden") is False


def test_should_skip_dir():
    assert should_skip_dir(".git") is True
    assert should_skip_dir("node_modules") is True
    assert should_skip_dir("__pycache__") is True
    assert should_skip_dir("src") is False
    assert should_skip_dir("lib") is False


def test_index_build(sample_repo):
    indexer = CodeIndexer(sample_repo)
    idx = indexer.build_index()
    
    assert idx.total_files >= 3  # auth.py, test_auth.py, utils.py, config.py
    assert idx.repo_path == str(sample_repo)
    assert len(idx.files) >= 3


def test_index_finds_python_symbols(sample_repo):
    indexer = CodeIndexer(sample_repo)
    idx = indexer.build_index()
    
    auth_file = idx.files.get("auth.py")
    assert auth_file is not None
    assert auth_file.language == "python"
    
    symbol_names = [s.name for s in auth_file.symbols]
    assert "authenticate" in symbol_names
    assert "AuthMiddleware" in symbol_names


def test_index_finds_imports(sample_repo):
    indexer = CodeIndexer(sample_repo)
    idx = indexer.build_index()
    
    utils_file = idx.files.get("utils.py")
    assert utils_file is not None
    assert len(utils_file.imports) > 0


def test_index_search_symbols(sample_repo):
    indexer = CodeIndexer(sample_repo)
    idx = indexer.build_index()
    results = indexer.search_symbols("auth")
    
    assert len(results) > 0
    assert any("auth" in s.name.lower() for s in results)


def test_index_get_related_files(sample_repo):
    indexer = CodeIndexer(sample_repo)
    idx = indexer.build_index()
    
    related = indexer.get_related_files("auth.py", depth=1)
    # Should return a list (may be empty if imports don't resolve to files)
    assert isinstance(related, list)


def test_index_incremental(sample_repo):
    indexer = CodeIndexer(sample_repo)
    idx1 = indexer.build_index()
    
    # Add a new file
    (sample_repo / "new_module.py").write_text("def new_func(): pass")
    
    idx2 = indexer.build_index(incremental=True)
    assert "new_module.py" in idx2.files

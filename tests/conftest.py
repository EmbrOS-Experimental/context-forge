"""Shared fixtures."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from contextforge.core.models import CodeFile, CodebaseIndex, PackRecipe, Symbol, SymbolType
from contextforge.indexer.code_indexer import CodeIndexer
from contextforge.planner.pack_planner import PackPlanner


@pytest.fixture
def sample_repo(tmp_path) -> Path:
    """Create a sample repo with code files."""
    repo = tmp_path / "sample-repo"
    repo.mkdir()
    
    # Python file with functions and classes
    (repo / "auth.py").write_text('''
def authenticate(user, password):
    """Authenticate a user."""
    if not user or not password:
        raise ValueError("Invalid credentials")
    return user == "admin" and password == "secret"

class AuthMiddleware:
    def __init__(self, secret_key):
        self.secret_key = secret_key
    
    def verify_token(self, token):
        return token == self.secret_key
''')
    
    # Test file
    (repo / "test_auth.py").write_text('''
def test_authenticate():
    assert authenticate("admin", "secret") == True
    assert authenticate("user", "wrong") == False

def test_middleware():
    m = AuthMiddleware("key123")
    assert m.verify_token("key123") == True
''')
    
    # Utils file
    (repo / "utils.py").write_text('''
import auth

def hash_password(password):
    return hash(password)

def generate_token(user):
    return f"token_{user}"
''')
    
    # README
    (repo / "README.md").write_text("# Sample Repo\nThis is a test repository.\n")
    
    # Config file
    (repo / "config.py").write_text('''
SECRET_KEY = "default-secret"
DEBUG = False
DATABASE_URL = "sqlite:///db.sqlite"
''')
    
    return repo


@pytest.fixture
def populated_index(sample_repo) -> CodebaseIndex:
    """Create an indexed codebase."""
    indexer = CodeIndexer(sample_repo)
    return indexer.build_index()


@pytest.fixture
def planner(populated_index) -> PackPlanner:
    """Create a pack planner from an index."""
    return PackPlanner(populated_index)

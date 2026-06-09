"""Tests for the pack planner."""

from __future__ import annotations

from contextforge.core.models import PackRecipe
from contextforge.planner.pack_planner import PackPlanner, estimate_tokens


def test_estimate_tokens():
    assert estimate_tokens("hello world") >= 2
    assert estimate_tokens("a" * 400) == 100


def test_create_bugfix_pack(planner):
    pack = planner.create_pack(
        task_description="Fix authentication bug when token is null",
        recipe=PackRecipe.BUGBUG,
        max_tokens=16000,
    )
    
    assert pack.files_selected > 0
    assert pack.used_tokens > 0
    assert pack.used_tokens <= pack.max_tokens
    assert pack.compression_ratio > 0


def test_create_pack_includes_target_files(planner):
    pack = planner.create_pack(
        task_description="Fix login",
        recipe=PackRecipe.BUGBUG,
        target_files=["auth.py"],
    )
    
    selected_paths = [f.path for f in pack.files]
    assert "auth.py" in selected_paths


def test_create_docs_pack(planner):
    pack = planner.create_pack(
        task_description="Write API documentation",
        recipe=PackRecipe.DOCS,
    )
    
    assert pack.recipe == PackRecipe.DOCS


def test_create_security_pack(planner):
    pack = planner.create_pack(
        task_description="Security audit for authentication",
        recipe=PackRecipe.SECURITY,
    )
    
    assert pack.recipe == PackRecipe.SECURITY
    # Should include auth files
    selected_paths = [f.path for f in pack.files]
    assert any("auth" in p.lower() for p in selected_paths)


def test_pack_token_budget(planner):
    pack = planner.create_pack(
        task_description="Fix bug",
        max_tokens=1000,
    )
    
    assert pack.used_tokens <= 1000


def test_pack_evidence(planner):
    pack = planner.create_pack(
        task_description="Fix authenticate function",
        recipe=PackRecipe.BUGBUG,
    )
    
    assert len(pack.evidence) > 0
    # Evidence should explain why files were included
    for ev in pack.evidence:
        assert ev.reason
        assert ev.relevance_score > 0


def test_create_onboarding_pack(planner):
    pack = planner.create_pack(
        task_description="Help me understand this codebase",
        recipe=PackRecipe.ONBOARDING,
    )
    
    assert pack.recipe == PackRecipe.ONBOARDING
    assert pack.files_selected > 0


def test_create_refactor_pack(planner):
    pack = planner.create_pack(
        task_description="Refactor auth middleware to use dependency injection",
        recipe=PackRecipe.REFACTOR,
    )
    
    assert pack.recipe == PackRecipe.REFACTOR

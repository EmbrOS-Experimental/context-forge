"""Pack recipes — predefined strategies for different task types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from contextforge.core.models import PackRecipe


@dataclass
class RecipeDefinition:
    """Definition of a pack recipe."""
    name: str
    description: str
    extra_keywords: list[str] = field(default_factory=list)
    file_patterns: list[tuple[str, float, str]] = field(default_factory=list)
    include_tests: bool = True
    include_docs: bool = False
    include_related: bool = True


RECIPES: dict[PackRecipe, RecipeDefinition] = {
    PackRecipe.BUGBUG: RecipeDefinition(
        name="Bug Fix",
        description="Context for fixing a bug — includes the buggy file, related code, and tests",
        extra_keywords=["bug", "fix", "error", "crash", "exception", "traceback", "null", "undefined"],
        file_patterns=[
            (r"test", 1.5, "Test files for verifying the fix"),
            (r"spec", 1.5, "Spec files"),
        ],
        include_tests=True,
        include_docs=False,
        include_related=True,
    ),
    PackRecipe.PR_REVIEW: RecipeDefinition(
        name="PR Review",
        description="Context for reviewing a pull request — includes changed files, tests, and related code",
        extra_keywords=["review", "pr", "pull", "request", "merge", "diff", "change"],
        file_patterns=[
            (r"test", 1.0, "Test files"),
            (r"readme", 0.5, "README for context"),
        ],
        include_tests=True,
        include_docs=True,
        include_related=True,
    ),
    PackRecipe.REFACTOR: RecipeDefinition(
        name="Refactor",
        description="Context for refactoring — includes the target file, all related code, and tests",
        extra_keywords=["refactor", "restructure", "rename", "move", "extract", "cleanup", "simplify"],
        file_patterns=[
            (r"test", 2.0, "Test files (critical for refactoring)"),
        ],
        include_tests=True,
        include_docs=False,
        include_related=True,
    ),
    PackRecipe.DOCS: RecipeDefinition(
        name="Documentation",
        description="Context for writing documentation — includes source code, existing docs, and README",
        extra_keywords=["doc", "readme", "comment", "guide", "tutorial", "example", "api"],
        file_patterns=[
            (r"readme", 3.0, "README file"),
            (r"doc", 2.0, "Documentation files"),
            (r"\.md$", 1.0, "Markdown files"),
            (r"license", 0.5, "License file"),
        ],
        include_tests=False,
        include_docs=True,
        include_related=False,
    ),
    PackRecipe.SECURITY: RecipeDefinition(
        name="Security Audit",
        description="Context for security review — includes auth, crypto, config, and input handling",
        extra_keywords=["security", "auth", "password", "token", "encrypt", "decrypt", "hash",
                        "vulnerability", "xss", "sql", "injection", "sanitize", "validate"],
        file_patterns=[
            (r"auth", 3.0, "Authentication files"),
            (r"security", 3.0, "Security files"),
            (r"crypt", 2.0, "Cryptography files"),
            (r"config", 1.5, "Configuration files"),
            (r"middleware", 1.5, "Middleware files"),
            (r"test", 1.0, "Test files"),
        ],
        include_tests=True,
        include_docs=False,
        include_related=True,
    ),
    PackRecipe.ONBOARDING: RecipeDefinition(
        name="Onboarding",
        description="Context for understanding a new codebase — includes README, main entry points, and key modules",
        extra_keywords=["setup", "install", "getting", "started", "architecture", "structure"],
        file_patterns=[
            (r"readme", 3.0, "README"),
            (r"main\.", 2.0, "Main entry point"),
            (r"index\.", 2.0, "Index file"),
            (r"app\.", 2.0, "App entry point"),
            (r"setup\.", 1.5, "Setup files"),
            (r"config", 1.5, "Configuration"),
            (r"\.md$", 1.0, "Documentation"),
        ],
        include_tests=False,
        include_docs=True,
        include_related=False,
    ),
}


def get_recipe(recipe: PackRecipe) -> RecipeDefinition:
    """Get a recipe definition."""
    return RECIPES.get(recipe, RECIPES[PackRecipe.BUGBUG])

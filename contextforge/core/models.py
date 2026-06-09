"""Core data models for ContextForge."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field


class SymbolType(str, enum.Enum):
    FUNCTION = "function"
    CLASS = "class"
    METHOD = "method"
    VARIABLE = "variable"
    IMPORT = "import"
    INTERFACE = "interface"
    TYPE = "type"
    UNKNOWN = "unknown"


class Symbol(BaseModel):
    """A code symbol (function, class, etc.) extracted from a file."""
    name: str
    symbol_type: SymbolType
    file_path: str
    line_start: int
    line_end: int
    signature: str = ""
    docstring: str = ""
    references: list[str] = Field(default_factory=list)  # files that reference this


class CodeFile(BaseModel):
    """A single file in the indexed codebase."""
    path: str
    language: str
    size_bytes: int = 0
    line_count: int = 0
    symbols: list[Symbol] = Field(default_factory=list)
    imports: list[str] = Field(default_factory=list)
    imported_by: list[str] = Field(default_factory=list)  # files that import this
    last_modified: Optional[datetime] = None
    content_hash: str = ""


class CodebaseIndex(BaseModel):
    """Complete index of a codebase."""
    repo_path: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    language: str = "unknown"
    total_files: int = 0
    total_symbols: int = 0
    files: dict[str, CodeFile] = Field(default_factory=dict)  # path -> CodeFile
    dependency_graph: dict[str, list[str]] = Field(default_factory=dict)  # file -> [referenced files]


class PackRecipe(str, enum.Enum):
    BUGBUG = "bugfix"
    PR_REVIEW = "pr_review"
    REFACTOR = "refactor"
    DOCS = "docs"
    SECURITY = "security"
    ONBOARDING = "onboarding"


class ContextPack(BaseModel):
    """A compiled context pack — the output product."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:12])
    recipe: PackRecipe = PackRecipe.BUGBUG
    task_description: str = ""
    repo_path: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Token budget
    max_tokens: int = 16000
    used_tokens: int = 0
    
    # Selected files with evidence
    files: list[PackFile] = Field(default_factory=list)
    
    # Summary
    total_files_in_repo: int = 0
    files_selected: int = 0
    compression_ratio: float = 0.0  # selected / total
    
    # Evidence — why each file was included
    evidence: list[FileEvidence] = Field(default_factory=list)


class PackFile(BaseModel):
    """A file included in a context pack."""
    path: str
    language: str
    content: str = ""
    line_count: int = 0
    token_estimate: int = 0
    relevance_score: float = 0.0
    reason: str = ""  # why this file was included


class FileEvidence(BaseModel):
    """Evidence for why a file was included in the pack."""
    file_path: str
    reason: str
    relevance_score: float = 0.0
    matched_symbols: list[str] = Field(default_factory=list)
    matched_keywords: list[str] = Field(default_factory=list)

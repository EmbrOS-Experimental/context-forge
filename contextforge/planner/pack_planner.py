"""Context pack planner — task-aware, token-budgeted file selection."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from contextforge.core.models import (
    CodeFile, CodebaseIndex, ContextPack, FileEvidence, PackFile, PackRecipe,
)
from contextforge.recipes.definitions import get_recipe

import logging

logger = logging.getLogger(__name__)


def estimate_tokens(text: str) -> int:
    """Rough token estimation — ~4 chars per token."""
    return len(text) // 4


class PackPlanner:
    """Plans context packs — selects the minimal useful set of files for a task."""

    def __init__(self, index: CodebaseIndex):
        self.index = index

    def create_pack(
        self,
        task_description: str,
        recipe: PackRecipe = PackRecipe.BUGBUG,
        max_tokens: int = 16000,
        target_files: Optional[list[str]] = None,
    ) -> ContextPack:
        """Create a context pack for a given task."""
        recipe_def = get_recipe(recipe)
        pack = ContextPack(
            recipe=recipe,
            task_description=task_description,
            repo_path=self.index.repo_path,
            max_tokens=max_tokens,
            total_files_in_repo=self.index.total_files,
        )

        # Score all files by relevance
        scored_files = self._score_files(task_description, recipe_def, target_files)
        
        # Sort by relevance (highest first)
        scored_files.sort(key=lambda x: x[1], reverse=True)
        
        # Select files within token budget
        remaining_tokens = max_tokens
        selected_files = []
        evidence = []

        for file_path, score, reason, keywords in scored_files:
            if remaining_tokens <= 0:
                break

            code_file = self.index.files.get(file_path)
            if not code_file:
                continue

            # Read file content
            full_path = Path(self.index.repo_path) / file_path
            try:
                content = full_path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            file_tokens = estimate_tokens(content)
            
            if file_tokens > remaining_tokens:
                # Try to include a truncated version (first N lines)
                lines = content.split("\n")
                approx_lines_per_token = 0.25
                max_lines = int(remaining_tokens * approx_lines_per_token)
                if max_lines < 10:
                    continue  # Too small to be useful
                content = "\n".join(lines[:max_lines])
                file_tokens = estimate_tokens(content)
                content += f"\n\n[... truncated {len(lines) - max_lines} lines ...]"

            pack_file = PackFile(
                path=file_path,
                language=code_file.language,
                content=content,
                line_count=len(content.split("\n")),
                token_estimate=file_tokens,
                relevance_score=score,
                reason=reason,
            )
            selected_files.append(pack_file)
            remaining_tokens -= file_tokens
            pack.used_tokens += file_tokens

            evidence.append(FileEvidence(
                file_path=file_path,
                reason=reason,
                relevance_score=score,
                matched_symbols=self._find_matching_symbols(code_file, keywords),
                matched_keywords=keywords[:10],
            ))

        # Also include related files for top-scored files (depth=1)
        if recipe_def.include_related:
            top_paths = [f[0] for f in scored_files[:5]]
            related_paths = set()
            for p in top_paths:
                if p in self.index.dependency_graph:
                    related_paths.update(self.index.dependency_graph[p])
                cf = self.index.files.get(p)
                if cf:
                    related_paths.update(cf.imported_by)
            related_paths.difference_update(set(f.path for f in selected_files))
            
            related = self._get_related_for_selected(
                list(related_paths),
                remaining_tokens,
            )
            for pack_file, ev in related:
                selected_files.append(pack_file)
                evidence.append(ev)
                pack.used_tokens += pack_file.token_estimate
                remaining_tokens -= pack_file.token_estimate

        pack.files = selected_files
        pack.files_selected = len(selected_files)
        pack.compression_ratio = len(selected_files) / max(self.index.total_files, 1)
        pack.evidence = evidence

        logger.info(
            f"Pack created: {pack.files_selected} files, "
            f"{pack.used_tokens}/{pack.max_tokens} tokens "
            f"({pack.compression_ratio:.1%} of repo)"
        )
        return pack

    def _score_files(
        self,
        task_description: str,
        recipe_def,
        target_files: Optional[list[str]] = None,
    ) -> list[tuple[str, float, str, list[str]]]:
        """Score all files by relevance to the task. Returns [(path, score, reason, keywords)]."""
        # Extract keywords from task description
        keywords = self._extract_keywords(task_description)
        
        # Add recipe-specific keywords
        keywords.extend(recipe_def.extra_keywords)
        keywords = list(set(k.lower() for k in keywords))

        scored = []
        for path, code_file in self.index.files.items():
            score = 0.0
            reasons = []

            # 1. Target file match (highest priority)
            if target_files and path in target_files:
                score += 10.0
                reasons.append("Target file specified by user")

            # 2. Keyword match in file path
            path_lower = path.lower()
            matched_keywords = [kw for kw in keywords if kw in path_lower]
            if matched_keywords:
                score += 3.0 * len(matched_keywords)
                reasons.append(f"Keywords in path: {', '.join(matched_keywords[:3])}")

            # 3. Keyword match in symbol names
            matched_symbols = []
            for symbol in code_file.symbols:
                for kw in keywords:
                    if kw in symbol.name.lower():
                        score += 2.0
                        matched_symbols.append(symbol.name)
            if matched_symbols:
                reasons.append(f"Matching symbols: {', '.join(matched_symbols[:3])}")

            # 4. Recipe-specific file patterns
            for pattern, pattern_score, pattern_reason in (recipe_def.file_patterns or []):
                if re.search(pattern, path, re.IGNORECASE):
                    score += pattern_score
                    reasons.append(pattern_reason)

            # 5. Test files for bugfix recipe
            if recipe_def.include_tests and self._is_test_file(path):
                score += 1.5
                reasons.append("Test file")

            # 6. Documentation files for docs recipe
            if recipe_def.include_docs and self._is_doc_file(path):
                score += 2.0
                reasons.append("Documentation file")

            # 7. Recent changes (if file was modified recently)
            if code_file.last_modified:
                age_days = (__import__("datetime").datetime.now(__import__("datetime").timezone.utc) - code_file.last_modified).days
                if age_days < 7:
                    score += 1.0
                    reasons.append("Recently modified")

            # 8. Penalize very large files
            if code_file.line_count > 500:
                score *= 0.7

            # 9. Boost files with many imports (likely important modules)
            if len(code_file.imported_by) > 3:
                score += 1.0
                reasons.append(f"Imported by {len(code_file.imported_by)} files")

            if score > 0:
                reason_str = "; ".join(reasons[:3])
                scored.append((path, score, reason_str, matched_keywords))

        return scored

    def _extract_keywords(self, text: str) -> list[str]:
        """Extract meaningful keywords from task description."""
        # Remove common stop words
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
            "have", "has", "had", "do", "does", "did", "will", "would", "should",
            "could", "may", "might", "can", "to", "of", "in", "for", "on", "with",
            "at", "by", "from", "as", "into", "through", "during", "before", "after",
            "and", "but", "or", "nor", "not", "so", "very", "just", "about", "this",
            "that", "these", "those", "it", "its", "i", "me", "my", "we", "our",
            "you", "your", "he", "him", "his", "she", "her", "they", "them", "their",
            "fix", "add", "update", "change", "implement", "make", "get", "set",
            "file", "code", "function", "class", "method", "test", "error", "bug",
        }
        
        words = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]{2,}\b', text.lower())
        keywords = [w for w in words if w not in stop_words]
        
        # Also extract camelCase and snake_case identifiers
        identifiers = re.findall(r'\b[A-Z][a-z]+(?:[A-Z][a-z]+)+', text)
        keywords.extend(id.lower() for id in identifiers)
        
        return list(set(keywords))

    def _is_test_file(self, path: str) -> bool:
        """Check if a file is a test file."""
        path_lower = path.lower()
        return bool(re.search(r'(test_|_test|tests?[/\\]|spec[/\\]|_spec)', path_lower))

    def _is_doc_file(self, path: str) -> bool:
        """Check if a file is documentation."""
        path_lower = path.lower()
        return bool(re.search(r'(readme|docs?[/\\]|changelog|license|contributing)', path_lower))

    def _find_matching_symbols(self, code_file: CodeFile, keywords: list[str]) -> list[str]:
        """Find symbols in a file that match the keywords."""
        matched = []
        for symbol in code_file.symbols:
            for kw in keywords:
                if kw in symbol.name.lower():
                    matched.append(symbol.name)
                    break
        return matched[:10]

    def _get_related_for_selected(
        self,
        selected_paths: list[str],
        remaining_tokens: int,
    ) -> list[tuple[PackFile, FileEvidence]]:
        """Get related files for already selected files."""
        added = []
        added_paths = set(selected_paths)

        for path in selected_paths:
            related = self.index.get_related_files(path, depth=1)
            for rel_path in related:
                if rel_path in added_paths:
                    continue
                if remaining_tokens <= 0:
                    break

                code_file = self.index.files.get(rel_path)
                if not code_file:
                    continue

                full_path = Path(self.index.repo_path) / rel_path
                try:
                    content = full_path.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue

                tokens = estimate_tokens(content)
                if tokens > remaining_tokens:
                    continue

                added.append((
                    PackFile(
                        path=rel_path,
                        language=code_file.language,
                        content=content,
                        line_count=len(content.split("\n")),
                        token_estimate=tokens,
                        relevance_score=0.5,
                        reason=f"Related to {path}",
                    ),
                    FileEvidence(
                        file_path=rel_path,
                        reason=f"Related to {path}",
                        relevance_score=0.5,
                    ),
                ))
                added_paths.add(rel_path)
                remaining_tokens -= tokens

        return added

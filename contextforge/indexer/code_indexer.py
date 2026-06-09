"""Multi-language incremental code indexer using tree-sitter."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Optional

from contextforge.core.models import CodeFile, CodebaseIndex, Symbol, SymbolType

import logging

logger = logging.getLogger(__name__)

# Language detection by extension
LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c",
    ".hpp": "cpp",
    ".rb": "ruby",
    ".php": "php",
}

# Directories to skip
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".next", "dist", "build", 
             "venv", ".venv", "env", ".env", "target", "vendor", ".cache",
             "*.egg-info", "coverage", ".tox", ".mypy_cache"}

# Non-code extensions to skip
SKIP_EXTENSIONS = {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".md",
                   ".txt", ".csv", ".png", ".jpg", ".gif", ".svg", ".ico",
                   ".woff", ".ttf", ".eot", ".mp3", ".mp4", ".zip", ".gz"}


def detect_language(file_path: str | Path) -> str:
    """Detect programming language from file extension."""
    ext = str(file_path).lower().rsplit(".", 1)[-1] if "." in str(file_path) else ""
    return LANGUAGE_MAP.get(f".{ext}", "unknown")


def is_indexable(file_path: str | Path) -> bool:
    """Check if a file should be indexed."""
    path = Path(file_path)
    
    # Skip hidden files
    if path.name.startswith("."):
        return False
    
    # Skip non-code extensions
    if path.suffix.lower() in SKIP_EXTENSIONS:
        return False
    
    # Must have a recognized language
    return detect_language(path) != "unknown"


def should_skip_dir(dir_name: str) -> bool:
    """Check if a directory should be skipped during traversal."""
    if dir_name.startswith("."):
        return dir_name != "."  # Allow root
    return dir_name in SKIP_DIRS


class CodeIndexer:
    """Incremental code indexer — builds a searchable index of a codebase."""

    def __init__(self, repo_path: str | Path):
        self.repo_path = Path(repo_path).resolve()
        self.index = CodebaseIndex(repo_path=str(self.repo_path))

    def build_index(self, incremental: bool = False) -> CodebaseIndex:
        """Build or rebuild the codebase index."""
        logger.info(f"Indexing {self.repo_path}...")
        
        if incremental and self.index.files:
            return self._incremental_index()
        
        self.index = CodebaseIndex(repo_path=str(self.repo_path))
        files_indexed = 0
        symbols_found = 0

        for file_path in self._walk_files():
            try:
                code_file = self._index_file(file_path)
                if code_file:
                    self.index.files[str(file_path)] = code_file
                    files_indexed += 1
                    symbols_found += len(code_file.symbols)
            except Exception as e:
                logger.debug(f"Failed to index {file_path}: {e}")

        # Build dependency graph
        self._build_dependency_graph()

        self.index.total_files = files_indexed
        self.index.total_symbols = symbols_found
        self.index.updated_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)

        logger.info(f"Indexed {files_indexed} files, {symbols_found} symbols")
        return self.index

    def _walk_files(self):
        """Walk the repo and yield indexable file paths (relative)."""
        for root, dirs, files in os.walk(self.repo_path):
            # Filter directories in-place
            dirs[:] = [d for d in dirs if not should_skip_dir(d)]
            
            for filename in files:
                full_path = Path(root) / filename
                rel_path = full_path.relative_to(self.repo_path)
                
                if is_indexable(full_path):
                    yield rel_path

    def _index_file(self, rel_path: Path) -> Optional[CodeFile]:
        """Index a single file."""
        full_path = self.repo_path / rel_path
        
        try:
            content = full_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return None

        language = detect_language(rel_path)
        lines = content.split("\n")
        
        # Extract symbols using tree-sitter
        symbols = self._extract_symbols(content, language, str(rel_path))
        
        # Extract imports
        imports = self._extract_imports(content, language)

        return CodeFile(
            path=str(rel_path),
            language=language,
            size_bytes=len(content.encode("utf-8")),
            line_count=len(lines),
            symbols=symbols,
            imports=imports,
            last_modified=__import__("datetime").datetime.fromtimestamp(
                full_path.stat().st_mtime, tz=__import__("datetime").timezone.utc
            ),
            content_hash=hashlib.md5(content.encode()).hexdigest(),
        )

    def _extract_symbols(self, content: str, language: str, file_path: str) -> list[Symbol]:
        """Extract symbols from file content using tree-sitter."""
        symbols = []
        
        try:
            import tree_sitter
            from tree_sitter import Language, Parser
            
            # Get the language parser
            lang_parser = self._get_language_parser(language)
            if not lang_parser:
                return self._fallback_symbol_extraction(content, language, file_path)
            
            parser = Parser(lang_parser)
            tree = parser.parse(content.encode("utf-8"))
            
            symbols = self._walk_tree(tree.root_node, content, file_path, language)
            
        except ImportError:
            symbols = self._fallback_symbol_extraction(content, language, file_path)
        except Exception as e:
            logger.debug(f"Tree-sitter error for {file_path}: {e}")
            symbols = self._fallback_symbol_extraction(content, language, file_path)
        
        return symbols

    def _get_language_parser(self, language: str):
        """Get a tree-sitter language parser."""
        try:
            import tree_sitter_python as tspython
            import tree_sitter_typescript as tstypescript
            import tree_sitter_go as tsgo
            
            from tree_sitter import Language
            
            if language == "python":
                return Language(tspython.language())
            elif language in ("typescript", "javascript"):
                return Language(tstypescript.language_typescript())
            elif language == "go":
                return Language(tsgo.language())
        except ImportError:
            pass
        return None

    def _walk_tree(self, node, content: str, file_path: str, language: str) -> list[Symbol]:
        """Walk the AST tree and extract symbols."""
        symbols = []
        
        # Map node types to symbol types
        type_map = {
            "function_definition": SymbolType.FUNCTION,
            "class_definition": SymbolType.CLASS,
            "method_definition": SymbolType.METHOD,
            "interface_declaration": SymbolType.INTERFACE,
            "type_alias_declaration": SymbolType.TYPE,
            "func_literal": SymbolType.FUNCTION,
            "function_declaration": SymbolType.FUNCTION,
            "class_declaration": SymbolType.CLASS,
        }
        
        for child in node.children:
            symbol_type = type_map.get(child.type)
            
            if symbol_type:
                # Extract name
                name = ""
                for name_child in child.children:
                    if name_child.type == "identifier":
                        name = content[name_child.start_byte:name_child.end_byte]
                        break
                
                if name:
                    # Extract signature (first line)
                    start_line = child.start_point[0]
                    end_line = child.end_point[0]
                    lines = content.split("\n")
                    signature = lines[start_line] if start_line < len(lines) else ""
                    
                    # Extract docstring (for Python)
                    docstring = ""
                    if language == "python" and symbol_type in (SymbolType.FUNCTION, SymbolType.CLASS):
                        docstring = self._extract_docstring(child, content)
                    
                    symbols.append(Symbol(
                        name=name,
                        symbol_type=symbol_type,
                        file_path=file_path,
                        line_start=start_line + 1,
                        line_end=end_line + 1,
                        signature=signature[:200],
                        docstring=docstring[:500],
                    ))
            
            # Recurse
            symbols.extend(self._walk_tree(child, content, file_path, language))
        
        return symbols

    def _extract_docstring(self, node, content: str) -> str:
        """Extract Python docstring from a function/class node."""
        for child in node.children:
            if child.type == "block":
                for stmt in child.children:
                    if stmt.type == "expression_statement":
                        for expr in stmt.children:
                            if expr.type == "string":
                                return content[expr.start_byte:expr.end_byte].strip("'\"")
        return ""

    def _fallback_symbol_extraction(self, content: str, language: str, file_path: str) -> list[Symbol]:
        """Fallback regex-based symbol extraction when tree-sitter is unavailable."""
        import re
        symbols = []
        lines = content.split("\n")
        
        if language == "python":
            for i, line in enumerate(lines):
                # Functions
                match = re.match(r'^\s*(?:async\s+)?def\s+(\w+)\s*\(', line)
                if match:
                    symbols.append(Symbol(
                        name=match.group(1), symbol_type=SymbolType.FUNCTION,
                        file_path=file_path, line_start=i+1, line_end=i+1,
                        signature=line.strip()[:200],
                    ))
                # Classes
                match = re.match(r'^\s*class\s+(\w+)', line)
                if match:
                    symbols.append(Symbol(
                        name=match.group(1), symbol_type=SymbolType.CLASS,
                        file_path=file_path, line_start=i+1, line_end=i+1,
                        signature=line.strip()[:200],
                    ))
        
        elif language in ("typescript", "javascript"):
            for i, line in enumerate(lines):
                match = re.match(r'^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)', line)
                if match:
                    symbols.append(Symbol(
                        name=match.group(1), symbol_type=SymbolType.FUNCTION,
                        file_path=file_path, line_start=i+1, line_end=i+1,
                        signature=line.strip()[:200],
                    ))
                match = re.match(r'^\s*(?:export\s+)?class\s+(\w+)', line)
                if match:
                    symbols.append(Symbol(
                        name=match.group(1), symbol_type=SymbolType.CLASS,
                        file_path=file_path, line_start=i+1, line_end=i+1,
                        signature=line.strip()[:200],
                    ))
        
        elif language == "go":
            for i, line in enumerate(lines):
                match = re.match(r'^\s*func\s+(?:\(\w+\s+\*?\w+\)\s+)?(\w+)', line)
                if match:
                    symbols.append(Symbol(
                        name=match.group(1), symbol_type=SymbolType.FUNCTION,
                        file_path=file_path, line_start=i+1, line_end=i+1,
                        signature=line.strip()[:200],
                    ))
                match = re.match(r'^\s*type\s+(\w+)\s+(?:struct|interface)', line)
                if match:
                    symbols.append(Symbol(
                        name=match.group(1), symbol_type=SymbolType.CLASS,
                        file_path=file_path, line_start=i+1, line_end=i+1,
                        signature=line.strip()[:200],
                    ))
        
        return symbols

    def _extract_imports(self, content: str, language: str) -> list[str]:
        """Extract import statements from file content."""
        import re
        imports = []
        
        if language == "python":
            for match in re.finditer(r'^\s*(?:from\s+(\S+)\s+import|import\s+(\S+))', content, re.MULTILINE):
                imports.append(match.group(1) or match.group(2))
        
        elif language in ("typescript", "javascript"):
            for match in re.finditer(r'''(?:import|require)\s*\(?['"]([^'"]+)['"]''', content):
                imports.append(match.group(1))
        
        elif language == "go":
            for match in re.finditer(r'import\s+"([^"]+)"', content):
                imports.append(match.group(1))
        
        return imports

    def _build_dependency_graph(self) -> None:
        """Build file dependency graph from imports."""
        for path, code_file in self.index.files.items():
            refs = set()
            for imp in code_file.imports:
                # Try to resolve import to a file in the index
                for other_path in self.index.files:
                    if imp in other_path or other_path.replace("/", ".").endswith(imp):
                        refs.add(other_path)
            self.index.dependency_graph[path] = list(refs)
            code_file.imported_by = list(refs)

    def _incremental_index(self) -> CodebaseIndex:
        """Only re-index changed files."""
        changed = []
        for file_path in self._walk_files():
            full_path = self.repo_path / file_path
            try:
                content = full_path.read_text(encoding="utf-8", errors="ignore")
                new_hash = hashlib.md5(content.encode()).hexdigest()
                
                existing = self.index.files.get(str(file_path))
                if not existing or existing.content_hash != new_hash:
                    changed.append(file_path)
            except Exception:
                pass

        for rel_path in changed:
            code_file = self._index_file(rel_path)
            if code_file:
                self.index.files[str(rel_path)] = code_file

        self.index.updated_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        return self.index

    def search_symbols(self, query: str) -> list[Symbol]:
        """Search for symbols by name."""
        results = []
        query_lower = query.lower()
        for code_file in self.index.files.values():
            for symbol in code_file.symbols:
                if query_lower in symbol.name.lower():
                    results.append(symbol)
        return results

    def get_file(self, path: str) -> Optional[CodeFile]:
        """Get an indexed file by path."""
        return self.index.files.get(path)

    def get_related_files(self, path: str, depth: int = 1) -> list[str]:
        """Get files related to the given file (imports, imported_by)."""
        related = set()
        current = {path}
        
        for _ in range(depth):
            next_level = set()
            for p in current:
                if p in self.index.dependency_graph:
                    next_level.update(self.index.dependency_graph[p])
                # Also check imported_by
                cf = self.index.files.get(p)
                if cf:
                    next_level.update(cf.imported_by)
            related.update(next_level)
            current = next_level
        
        related.discard(path)
        return list(related)

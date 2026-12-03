"""lpc_index SQLite 只读访问：候选选择、继承模型、覆盖状态。"""

from __future__ import annotations

import json
import os
import sqlite3
from typing import Dict, List, Optional, Set

EXCLUDE_PREFIXES = ("backup/",)  # 带日期的历史副本，不作为迁移源


class IndexError_(Exception):
    pass


class Index(object):
    def __init__(self, out_dir: str) -> None:
        self.out_dir = out_dir
        self.db_path = os.path.join(out_dir, "index.sqlite3")
        self.manifest_path = os.path.join(out_dir, "manifest.json")
        if not os.path.exists(self.db_path):
            raise IndexError_("index.sqlite3 not found: %s" % self.db_path)
        with open(self.manifest_path, "r", encoding="utf-8") as fh:
            self.manifest = json.load(fh)
        self.conn = sqlite3.connect("file:%s?mode=ro" % self.db_path.replace("\\", "/"), uri=True)
        self.files: Dict[str, Dict[str, str]] = {}
        for file_rel, kind, sha in self.conn.execute("SELECT file, kind, sha256 FROM files"):
            self.files[file_rel] = {"kind": kind, "sha256": sha}
        self.rev: Dict[str, Set[str]] = {}  # target -> owners（反向可达）
        self.fwd: Dict[str, Set[str]] = {}  # owner -> targets（祖先遍历）
        for owner, target in self.conn.execute(
                "SELECT owner_file, target FROM inherits WHERE target IS NOT NULL"):
            self.rev.setdefault(target, set()).add(owner)
            self.fwd.setdefault(owner, set()).add(target)
        self.coverage: Dict[str, str] = {}
        for owner, status in self.conn.execute("SELECT owner_file, status FROM coverage"):
            self.coverage[owner] = status
        self._candidates_cache: Dict[str, List[str]] = {}
        self._closure_cache: Dict[str, List[str]] = {}
        self._candidate_sets: Dict[str, Set[str]] = {}

    # ---- 基本信息 ----
    @property
    def src_root(self) -> str:
        cfg = self.manifest.get("config") or {}
        return cfg.get("src", "")

    def manifest_info(self) -> Dict[str, object]:
        cfg = self.manifest.get("config") or {}
        return {
            "schema": self.manifest.get("schema"),
            "logical_sha256": self.manifest.get("logical_sha256"),
            "src": cfg.get("src"),
            "programs": sum(1 for v in self.files.values() if v["kind"] == "program"),
            "headers": sum(1 for v in self.files.values() if v["kind"] != "program"),
        }

    # ---- 继承关系 ----
    def ancestors(self, rel: str) -> List[str]:
        """rel 的传递继承目标（不含自身），按 BFS 距离后字母序。"""
        cached = self._closure_cache.get(rel)
        if cached is not None:
            return cached
        seen: List[str] = []
        seen_set: Set[str] = set()
        frontier = [rel]
        while frontier:
            nxt = []
            for f in frontier:
                for t in sorted(self.fwd.get(f, ())):
                    if t not in seen_set:
                        seen_set.add(t)
                        seen.append(t)
                        nxt.append(t)
            frontier = nxt
        self._closure_cache[rel] = seen
        return seen

    def candidates(self, root_target: str) -> List[str]:
        """继承闭包含 root_target 的程序文件（反向可达），排除历史副本。"""
        cached = self._candidates_cache.get(root_target)
        if cached is not None:
            return cached
        seen = {root_target}
        queue = [root_target]
        while queue:
            t = queue.pop()
            for owner in self.rev.get(t, ()):
                if owner not in seen:
                    seen.add(owner)
                    queue.append(owner)
        out = []
        for rel in sorted(seen):
            if not rel.endswith(".c"):
                continue
            if rel.startswith(EXCLUDE_PREFIXES):
                continue
            info = self.files.get(rel)
            if info is not None and info["kind"] != "program":
                continue
            out.append(rel)
        self._candidates_cache[root_target] = out
        self._candidate_sets[root_target] = set(out)
        return out

    def is_candidate(self, root_target: str, rel: str) -> bool:
        if root_target not in self._candidate_sets:
            self.candidates(root_target)
        return rel in self._candidate_sets.get(root_target, set())

    def status_of(self, rel: str) -> str:
        return self.coverage.get(rel, "unknown")

    def close(self) -> None:
        self.conn.close()

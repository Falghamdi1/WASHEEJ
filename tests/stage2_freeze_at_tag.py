"""Stage 2 freeze, checked at the tagged final Stage 2 commit (approved by the user on 13 Dec 2026).

Stage 2 closed with the sealed test (docs/program/15_...). From Stage 3 on, the application code under `washeej/` changes,
so the engine code hash of the working tree no longer equals the frozen one. The freeze is now verified where it was
made: the local tag `stage2-final` (commit 62d5d38). The engine hash is recomputed from that commit's files exactly as
`eval.early_eval.code_hash()` computes it (same files, same order, working-copy line endings), and the frozen code files
are hashed from that commit with the same line-ending normalisation as `eval.s2_freeze.sha`.
Model files are still checked in the working tree: they must never change.
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import PureWindowsPath

from washeej import config

TAG = "stage2-final"
COMMIT = "62d5d38907073fe38cc5530c634701753fb22b14"
ENGINE_FILES_EXTRA = ("eval/benchmark.py", "eval/team_eval.py")


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=config.ROOT, check=True, capture_output=True).stdout


def tag_commit() -> str:
    return _git("rev-list", "-n", "1", TAG).decode().strip()


def _blob(path: str) -> bytes:
    return _git("show", f"{TAG}:{path}")


def _working_copy(data: bytes) -> bytes:
    """core.autocrlf=true: text files are checked out with CRLF, which is what code_hash() read at the freeze."""
    return data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def engine_hash_at_tag() -> str:
    names = [n for n in _git("ls-tree", "-r", "--name-only", TAG, "washeej").decode().splitlines() if n.endswith(".py")]
    paths = sorted(PureWindowsPath(n) for n in names) + [PureWindowsPath(p) for p in ENGINE_FILES_EXTRA]
    h = hashlib.sha256()
    for p in paths:
        h.update(str(p).encode())
        h.update(_working_copy(_blob(p.as_posix())))
    return h.hexdigest()[:16]


def sha_at_tag(path: str) -> str:
    return hashlib.sha256(_blob(path).replace(b"\r\n", b"\n")).hexdigest()


def check_frozen_at_tag(spec: dict) -> None:
    """The same three checks as `check_frozen(spec, strict=True)`, with code read from the tag instead of the working tree."""
    from eval import s2_freeze as FZ
    assert tag_commit() == COMMIT, f"tag {TAG} must point to {COMMIT}"
    assert spec["engine_code_hash"] == engine_hash_at_tag(), "the engine code at the Stage 2 tag differs from the freeze"
    bad = [p for p, h in spec["code_sha256"].items() if sha_at_tag(p) != h]
    assert not bad, f"frozen files at the Stage 2 tag differ from the freeze: {bad}"
    for vs in spec["banks"].values():
        for s in vs.values():
            assert FZ.sha_abs(config.ROOT / s["model_file"]) == s["model_sha256"], f"model file changed: {s['model_file']}"

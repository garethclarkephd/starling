"""Structural invariants for the Starling repository scaffold."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_required_scaffold_paths_exist() -> None:
    expected = [
        "README.md",
        "docs/questions.md",
        "docs/specs/2026-12-08-starling-design.md",
        "docs/hypotheses",
        "docs/literature",
        "docs/decisions",
        "targets/cfd-solver/starter",
        "targets/cfd-solver/staff",
        "starling",
        "experiments",
        "data/raw",
        "data/derived",
        "papers",
        "tests",
    ]
    for rel in expected:
        assert (ROOT / rel).exists(), f"Missing expected scaffold path: {rel}"


def test_raw_data_directory_is_gitignored() -> None:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "data/raw/*" in gitignore

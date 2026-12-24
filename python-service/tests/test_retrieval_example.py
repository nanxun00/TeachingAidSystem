"""Runs the standalone Retrieval example as a process-level smoke test."""

import json
import os
from pathlib import Path
import subprocess
import sys


SERVICE_ROOT = Path(__file__).parents[1]
EXAMPLE = (
    SERVICE_ROOT
    / "docs"
    / "features"
    / "document-retrieval"
    / "example_retrieval.py"
)


def test_retrieval_example_runs_with_mock_data() -> None:
    result = subprocess.run(
        [sys.executable, str(EXAMPLE)],
        cwd=SERVICE_ROOT,
        env={
            **os.environ,
            "PYTHONIOENCODING": "utf-8",
            "PYTHONPATH": str(SERVICE_ROOT),
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["courseId"] == "course-retrieval-example"
    assert payload["strategy"] == "hybrid-rrf-multi-chunkset"
    assert payload["embeddingModelVersion"] == "fake-embedding-v1"
    assert payload["indexVersion"].startswith("course-hybrid-rrf-v1:")
    assert payload["evidenceCount"] == 1
    evidence = payload["firstEvidence"]
    assert evidence["resourceId"] == "resource-trees"
    assert evidence["resourceVersion"] == "03"
    assert evidence["chunkId"] == "chunk-tree"
    assert evidence["chapterId"] == "chapter-trees"
    assert evidence["pageStart"] == 3
    assert evidence["paragraphIndex"] == 0
    assert "二叉树" in evidence["content"]
    assert evidence["sourceReference"]["resourceId"] == "resource-trees"

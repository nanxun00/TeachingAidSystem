"""Runs the standalone Document example as a process-level smoke test."""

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
    / "example_document_ingestion.py"
)


def test_document_example_runs_without_retrieval() -> None:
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
    assert payload["resourceId"] == "resource-document-example"
    assert payload["resourceVersion"] == "01"
    assert payload["chunkSetStatus"] == "ACTIVE"
    assert payload["chunkCount"] > 0
    assert payload["sectionTitles"] == [
        "Document 示例",
        "切分边界",
    ]
    assert payload["firstChunkParagraphIndex"] is not None
    assert "retrieval" not in json.dumps(payload).lower()

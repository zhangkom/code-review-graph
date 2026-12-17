from pathlib import Path

import pytest

from code_review_graph.graph import GraphStore
from code_review_graph.incremental import full_build
from code_review_graph.postprocessing import run_post_processing
from code_review_graph.tools import query_graph


@pytest.mark.parametrize(
    ("annotation", "expected"),
    [
        ("Pool | Other", False),
        ("Optional[Pool | Other]", False),
        ("Annotated[Pool | Other, 'tag']", False),
        ("Optional[Pool | None]", True),
        ("Union[Pool, Other]", False),
        ("Pool | None", True),
        ("Optional[Pool]", True),
        ("'Pool | Other'", False),
    ],
)
def test_parameter_union_links_only_when_one_type_remains(
    tmp_path: Path, annotation: str, expected: bool,
) -> None:
    source = tmp_path / "m.py"
    source.write_text(
        "from __future__ import annotations\n"
        "from typing import Annotated, Optional, Union\n"
        "class Pool:\n    def fetch(self): ...\n"
        "class Other:\n    def fetch(self): ...\n"
        f"def run(value: {annotation}):\n    value.fetch()\n",
        encoding="utf-8",
    )
    store = GraphStore(tmp_path / ".code-review-graph" / "graph.db")
    try:
        full_build(tmp_path, store)
        run_post_processing(store)
    finally:
        store.close()
    result = query_graph(
        pattern="callers_of", target=f"{source.resolve().as_posix()}::Pool.fetch",
        repo_root=str(tmp_path), detail_level="standard",
    )
    assert result["status"] == "ok"
    assert ("run" in {item["name"] for item in result["results"]}) is expected


def test_union_reannotation_does_not_keep_a_previous_narrow_binding(tmp_path: Path) -> None:
    source = tmp_path / "m.py"
    source.write_text(
        "from __future__ import annotations\n"
        "class Pool:\n    def fetch(self): ...\n"
        "class Other:\n    def fetch(self): ...\n"
        "def run():\n"
        "    value: Pool = Pool()\n"
        "    value: Pool | Other = Other()\n"
        "    value.fetch()\n",
        encoding="utf-8",
    )
    store = GraphStore(tmp_path / ".code-review-graph" / "graph.db")
    try:
        full_build(tmp_path, store)
        run_post_processing(store)
    finally:
        store.close()
    result = query_graph(
        pattern="callers_of", target=f"{source.resolve().as_posix()}::Pool.fetch",
        repo_root=str(tmp_path), detail_level="standard",
    )
    assert result["status"] == "ok"
    assert "run" not in {item["name"] for item in result["results"]}

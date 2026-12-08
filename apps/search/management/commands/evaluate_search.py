"""Run a fixed list of queries against the current index and record the results.

    python manage.py evaluate_search docs/evaluation/queries.txt \
        --json docs/evaluation/results.json --markdown docs/evaluation/results.md

The output is produced by the real search pipeline, so it can be pasted into the
documentation without manual editing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand

from apps.search.services.semantic_search import semantic_search


class Command(BaseCommand):
    help = "Evaluate search quality on a list of queries (one query per line)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("queries", type=Path)
        parser.add_argument("--top", type=int, default=5, help="Results per query in the report")
        parser.add_argument("--json", type=Path, dest="json_path")
        parser.add_argument("--markdown", type=Path, dest="markdown_path")

    def handle(self, *args: Any, **options: Any) -> None:
        lines = options["queries"].read_text(encoding="utf-8").splitlines()
        queries = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
        top: int = options["top"]

        report: list[dict[str, Any]] = []
        markdown: list[str] = []
        for query in queries:
            response = semantic_search(query, highlight=False)
            results = [
                {
                    "rank": r.rank,
                    "document": r.document_name,
                    "page": r.page_number,
                    "similarity_percent": r.similarity_percent,
                    "excerpt": r.text[:300],
                }
                for r in response.results
            ]
            report.append(
                {"query": query, "elapsed_ms": round(response.elapsed_ms), "results": results}
            )

            markdown.append(f"### «{query}»\n")
            markdown.append("| # | Hujjat | Sahifa | O'xshashlik | Parcha (boshi) |")
            markdown.append("|---|---|---|---|---|")
            for r in results[:top]:
                excerpt = r["excerpt"][:140].replace("|", "\\|")
                markdown.append(
                    f"| {r['rank']} | {r['document']} | {r['page']} | "
                    f"{r['similarity_percent']:.1f}% | {excerpt}… |"
                )
            markdown.append("")

            self.stdout.write(
                self.style.MIGRATE_HEADING(f"\n{query}  ({response.elapsed_ms:.0f} ms)")
            )
            for r in results[:top]:
                self.stdout.write(
                    f"  {r['rank']:>2}. {r['similarity_percent']:5.1f}%  "
                    f"{r['document']} s.{r['page']}: {r['excerpt'][:110]}"
                )

        if options["json_path"]:
            options["json_path"].write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        if options["markdown_path"]:
            options["markdown_path"].write_text("\n".join(markdown), encoding="utf-8")

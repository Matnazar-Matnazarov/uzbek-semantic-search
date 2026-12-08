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
        parser.add_argument(
            "--gold",
            type=Path,
            help="JSON {query: [[file-name fragment, page], ...]} with known relevant pages; "
            "prints the rank of the first relevant page, hits@10 and MRR.",
        )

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

        if options["gold"]:
            self._report_gold(options["gold"])

        if options["json_path"]:
            options["json_path"].write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        if options["markdown_path"]:
            options["markdown_path"].write_text("\n".join(markdown), encoding="utf-8")

    def _report_gold(self, path: Path) -> None:
        gold: dict[str, list[list[Any]]] = json.loads(path.read_text(encoding="utf-8"))
        gold.pop("_comment", None)
        reciprocal_ranks: list[float] = []
        self.stdout.write(self.style.MIGRATE_HEADING("\nRanking quality on known relevant pages"))
        for query, pages in gold.items():
            # Rank the whole index (no top-10 cut) to see where relevant pages land.
            results = semantic_search(query, limit=100_000, highlight=False).results
            ranks = [
                r.rank
                for r in results
                if any(
                    fragment in r.document_name and page == r.page_number
                    for fragment, page in pages
                )
            ]
            first = min(ranks) if ranks else None
            reciprocal_ranks.append(1 / first if first else 0.0)
            hits = sum(1 for rank in ranks if rank <= 10)
            self.stdout.write(f"  first relevant rank={first!s:>4}  hits@10={hits}  {query}")
        mrr = sum(reciprocal_ranks) / len(reciprocal_ranks)
        self.stdout.write(f"  MRR={mrr:.3f} over {len(reciprocal_ranks)} queries")

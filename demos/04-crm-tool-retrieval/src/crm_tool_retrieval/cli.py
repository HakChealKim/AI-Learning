from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from crm_tool_retrieval.evaluation.harness import run_all
from crm_tool_retrieval.paths import REPORTS_DIR
from crm_tool_retrieval.pipeline import RetrievalEngine
from crm_tool_retrieval.provider.mock_crm import LocalCrmMockAdapter
from crm_tool_retrieval.retrieve.index import build_index


def _print_stage(title: str, rows: list) -> None:
    print(f"\n== {title} ==")
    if not rows:
        print("(empty)")
        return
    for item in rows:
        if hasattr(item, "model_dump"):
            payload = item.model_dump()
            print(f"  {payload.get('rank', '-'):>2}  {payload.get('tool_name')}  score={payload.get('score')}  source={payload.get('source')}")
        else:
            print(f"  {item}")


def cmd_demo(args: argparse.Namespace) -> int:
    engine = RetrievalEngine()
    history = json.loads(args.history) if args.history else []
    result = engine.retrieve(args.query, history=history, variant=args.variant, top_k=args.top_k)
    print("CRM Tool Retrieval Demo")
    print(f"embedding_provider={engine.embedding_provider.name}")
    print(f"embedding_is_standin={engine.embedding_provider.is_standin}")
    if engine.embedding_provider.is_standin:
        print("NOTE: embedding scores are from hashing-standin-v1, not a trained embedding model.")
    print(f"reranker={engine.reranker.name}")
    print("query_plan=")
    print(json.dumps(result.trace.query_plan.model_dump(), ensure_ascii=False, indent=2))
    if args.show_stages or True:
        _print_stage("BM25", result.trace.bm25)
        _print_stage("Embedding", result.trace.embedding)
        _print_stage("RRF", result.trace.rrf)
        print("\n== Mandatory / capability / dependency injections ==")
        if not result.trace.injections:
            print("(none)")
        for inj in result.trace.injections:
            print(f"  {inj.tool_name}: {inj.reason}")
        print("\n== Permission drops ==")
        if not result.trace.permission_drops:
            print("(none)")
        for drop in result.trace.permission_drops:
            print(f"  {drop.tool_name}: missing {drop.missing_permissions} ({drop.reason})")
        _print_stage("Rerank", result.trace.rerank)
    print("\nselected:", result.selected_tools)
    print("combination:", result.trace.combination)
    print("candidate_count:", result.candidate_count)
    executed = []
    if args.execute:
        adapter = LocalCrmMockAdapter()
        print(f"provider_source={adapter.source}")
        entities = result.trace.query_plan.entities
        call_args = {
            "customer_id": entities.get("customer_id"),
            "query_text": args.query,
            "contact_id": entities.get("contact_id"),
            "order_id": entities.get("order_id"),
        }
        for tool in result.selected_tools:
            executed.append(adapter.call(tool, {k: v for k, v in call_args.items() if v}))
        print("executed_calls:", json.dumps(executed, ensure_ascii=False, indent=2))
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if args.out else REPORTS_DIR / "week4_demo.json"
    payload = result.model_dump(mode="json")
    payload["embedding_is_standin"] = engine.embedding_provider.is_standin
    payload["executed"] = executed
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out}")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_index(_: argparse.Namespace) -> int:
    payload = build_index()
    print(json.dumps({k: payload[k] for k in payload if k != "tools"}, ensure_ascii=False, indent=2))
    print(f"wrote {payload['path']}")
    if payload.get("embedding_is_standin"):
        print("NOTE: index embedding vectors are hashing-standin-v1, not a trained embedding model.")
    return 0


def cmd_retrieve(args: argparse.Namespace) -> int:
    engine = RetrievalEngine()
    result = engine.retrieve(args.query, variant=args.variant, top_k=args.top_k)
    print(f"embedding_provider={engine.embedding_provider.name} standin={engine.embedding_provider.is_standin}")
    _print_stage("BM25", result.trace.bm25)
    _print_stage("Embedding", result.trace.embedding)
    _print_stage("RRF", result.trace.rrf)
    print("injections:")
    for inj in result.trace.injections:
        print(f"  {inj.tool_name}: {inj.reason}")
    print("candidates:", result.candidate_tools)
    print("selected:", result.selected_tools)
    if args.json:
        print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    summary = run_all()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Week 4 CRM Tool Retrieval Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    demo = sub.add_parser("demo", help="Run a retrieval demo")
    demo.add_argument("--query", default="请综合分析客户 CUST-001 的档案、订单、联系人和商机")
    demo.add_argument("--history", default="")
    demo.add_argument("--variant", default="D")
    demo.add_argument("--top-k", type=int, default=None)
    demo.add_argument("--execute", action="store_true", help="Optional recorded provider calls")
    demo.add_argument("--show-stages", action="store_true")
    demo.add_argument("--json", action="store_true")
    demo.add_argument("--out", default="")
    demo.set_defaults(func=cmd_demo)

    index = sub.add_parser("index", help="Build the tool retrieval index")
    index.set_defaults(func=cmd_index)

    retrieve = sub.add_parser("retrieve", help="Show BM25 / Embedding / RRF separately")
    retrieve.add_argument("--query", required=True)
    retrieve.add_argument("--variant", default="D")
    retrieve.add_argument("--top-k", type=int, default=None)
    retrieve.add_argument("--json", action="store_true")
    retrieve.set_defaults(func=cmd_retrieve)

    ev = sub.add_parser("eval", help="Run A/B/C/D retrieval benchmark")
    ev.add_argument("--all", action="store_true", default=True)
    ev.set_defaults(func=cmd_eval)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())

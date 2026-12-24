from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_system_lab.agent.plan_store import SqlitePlanPersistence
from agent_system_lab.evaluation.harness import run_eval, write_artifacts
from agent_system_lab.evaluation.ragseo_harness import run_ragseo_eval, write_ragseo_eval
from agent_system_lab.memory.store import SqliteMemoryStore
from agent_system_lab.models import IntentLabel, UserTurnRequest
from agent_system_lab.paths import DEFAULT_SQLITE, REPORTS_DIR, TRACES_DIR
from agent_system_lab.storage.eval_store import SqliteEvalStore
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import SqliteSessionPersistence
from agent_system_lab.storage.raw_results import SqliteRawResultStore
from agent_system_lab.storage.verification import SqliteVerificationStore

WEB_DATA_DIR = (
    Path(__file__).resolve().parents[3]
    / "01-crm-agent-ahe"
    / "web"
    / "src"
    / "demos"
    / "data"
)


def _runtime(sqlite_path: Path) -> AgentRuntime:
    store = SqliteSessionPersistence(sqlite_path)
    return AgentRuntime(
        SessionManager(store),
        persist_trace=True,
        traces_dir=TRACES_DIR,
        plans=SqlitePlanPersistence(sqlite_path),
        raw_results=SqliteRawResultStore(sqlite_path),
        memory=SqliteMemoryStore(sqlite_path),
        verifications=SqliteVerificationStore(sqlite_path),
    )


def _dump_response(response) -> dict:
    payload = response.model_dump(mode="json")
    payload["trace_events"] = getattr(response, "_trace_events", [])
    payload["trace_rows"] = getattr(response, "_trace_rows", [])
    payload["trace_jsonl"] = str(TRACES_DIR / f"{response.trace_id}.jsonl")
    payload["trace_events_jsonl"] = str(TRACES_DIR / f"{response.trace_id}.events.jsonl")
    return payload


def run_demo(args: argparse.Namespace) -> int:
    runtime = _runtime(Path(args.sqlite))
    query = args.query
    if args.customer and args.customer not in query:
        query = f"{query} {args.customer}"
    response = runtime.handle(
        UserTurnRequest(
            session_id=args.session_id,
            user_id=args.user_id,
            tenant_id=args.tenant_id,
            query=query,
            task_id=args.task_id,
            fault_pack=args.fault_pack,
        )
    )
    payload = _dump_response(response)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if args.out:
        out = Path(args.out)
    elif response.intent.intent == IntentLabel.RAG_SEARCH:
        out = REPORTS_DIR / "week3_phase6_rag_demo.json"
    elif response.intent.intent == IntentLabel.SEO_ANALYSIS:
        out = REPORTS_DIR / "week3_phase6_seo_demo.json"
    else:
        out = REPORTS_DIR / "week3_phase1_demo.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"session_id={response.session_id}")
        print(f"trace_id={response.trace_id}")
        print(f"intent={response.intent.intent.value}")
        if response.plan is not None:
            print(f"plan_id={response.plan.plan_id}")
            print(f"plan_status={response.plan.status.value}")
        if response.memory_reference:
            print(f"memory_reference={response.memory_reference}")
        if response.context is not None:
            print(
                "context="
                f"tokens:{response.context.estimated_tokens},"
                f"compressed:{response.context.compressed},"
                f"over_budget:{response.context.over_budget}"
            )
        if response.report:
            print(response.report.conclusion)
            print("record_ids:")
            for item in response.report.evidence:
                print(f"  - {item.source_tool}: {item.record_ids}")
        if response.verification is not None:
            print(
                "verification="
                f"passed:{response.verification.passed},"
                f"coverage:{response.verification.evidence_coverage},"
                f"skipped:{response.verification.skipped}"
            )
        if response.recovery is not None:
            print(f"recovery={response.recovery.kind}: {response.recovery.reason}")
        if response.error:
            print(f"error={response.error.code.value}: {response.error.message}")
        print(f"wrote {out}")
    return 0 if response.error is None else 2


def export_suite(args: argparse.Namespace) -> int:
    runtime = _runtime(Path(args.sqlite))
    cases = [
        {
            "case_id": "CUST001-COMPREHENSIVE",
            "title": "CUST-001 综合分析",
            "query": "请综合分析客户 CUST-001 的档案、订单和商机",
            "task_id": "E017",
        },
        {
            "case_id": "CUST003-INACTIVE",
            "title": "CUST-003 inactive 短路",
            "query": "请综合分析客户 CUST-003 的档案、订单和商机",
            "task_id": "E023",
        },
        {
            "case_id": "CUST001-BAD-DATE",
            "title": "反转日期窗不得改写",
            "query": "查询客户 CUST-001 的订单 2026-12-01 到 2026-09-01",
            "task_id": "E031",
        },
        {
            "case_id": "RAG-SEARCH",
            "title": "本地文档检索",
            "query": "请检索文档：退货政策",
            "task_id": "R001",
        },
        {
            "case_id": "SEO-PAGE",
            "title": "本地页面分析",
            "query": "请分析网站内容 PAGE-001",
            "task_id": "S001",
        },
    ]
    runs = []
    for case in cases:
        response = runtime.handle(
            UserTurnRequest(
                user_id="demo-user",
                tenant_id="tenant-demo",
                query=case["query"],
                task_id=case["task_id"],
            )
        )
        runs.append({**case, "result": _dump_response(response)})

    suite = {
        "policy_version": "week3-phase6-ragseo-v1",
        "intent_recognizer": "rule-based",
        "planner": "rule-task-planner",
        "context_manager": "rule-context-v1",
        "verifier": "rule-self-verifier",
        "recovery": "rule-failure-recovery",
        "persistence": "sqlite-stand-in",
        "tools": [
            "customer.get_profile",
            "order.list",
            "opportunity.list",
            "rag.search",
            "seo.analyze_page",
            "seo.keyword_research",
        ],
        "notes": [
            "综合分析由 Task Planner 和 Planning Tree 执行。",
            "工具原文写入 tool_raw_results；Context 只保留 Observation 与 record_ids。",
            "未跑 demo02 全量 32 题，因此本文件不含 Task Success 等评测百分比。",
            "报告生成后经过 Self Verifier；未通过不得当作成功结论。",
            "Failure Recovery 按错误码终止、披露空结果或最多 replan 一次。",
            "报告可含 record_ids；缺沟通/跟进/风险工具时写入 uncertainties。",
            "全量 32 题与 A/B/C/D 对比走 eval 命令；本 suite 只记录本次 Demo 事实。",
            "RAG / SEO 使用本地 mock 语料与关键词重叠 stand-in，不是真实网站或真实排名。",
            "单次 evidence_coverage 不是 suite 分数。",
        ],
        "runs": runs,
    }
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    suite_path = REPORTS_DIR / "week3_phase1_suite.json"
    suite_path.write_text(json.dumps(suite, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        "# Week 3 Phase 6 CRM / RAG / SEO Demo",
        "",
        f"- Policy: `{suite['policy_version']}`",
        f"- Intent: `{suite['intent_recognizer']}`",
        f"- Planner: `{suite['planner']}`",
        f"- Context: `{suite['context_manager']}`",
        f"- Verifier: `{suite['verifier']}`",
        f"- Recovery: `{suite['recovery']}`",
        f"- Persistence: `{suite['persistence']}`",
        "- Tools: customer.get_profile, order.list, opportunity.list, rag.search, seo.analyze_page, seo.keyword_research",
        "- 本报告只记录本次运行事实，不含新的评测百分比。",
        "",
    ]
    for run in runs:
        result = run["result"]
        md_lines.append(f"## {run['case_id']}｜{run['title']}")
        md_lines.append("")
        md_lines.append(f"- query: {run['query']}")
        md_lines.append(f"- intent: `{result['intent']['intent']}`")
        md_lines.append(f"- trace_id: `{result['trace_id']}`")
        md_lines.append(f"- termination: `{result['termination_reason']}`")
        if result.get("error"):
            md_lines.append(
                f"- error: `{result['error']['code']}` {result['error']['message']}"
            )
        verification = result.get("verification")
        if verification:
            md_lines.append(
                f"- verification: passed=`{verification['passed']}` "
                f"coverage=`{verification['evidence_coverage']}` "
                f"skipped=`{verification['skipped']}`"
            )
        recovery = result.get("recovery")
        if recovery:
            md_lines.append(
                f"- recovery: `{recovery['kind']}` {recovery['reason']}"
            )
        report = result.get("report")
        if report:
            md_lines.append(f"- conclusion: {report['conclusion']}")
            md_lines.append("- evidence:")
            for item in report["evidence"]:
                md_lines.append(
                    f"  - {item['source_tool']} {item['record_ids']}: {item['claim']}"
                )
            if report["uncertainties"]:
                md_lines.append("- uncertainties:")
                for note in report["uncertainties"]:
                    md_lines.append(f"  - {note}")
        md_lines.append("")
    md_path = REPORTS_DIR / "week3_phase1_suite.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    if args.copy_web:
        WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
        (WEB_DATA_DIR / "week3-phase1-suite.json").write_text(
            suite_path.read_text(encoding="utf-8"), encoding="utf-8"
        )
        (WEB_DATA_DIR / "week3-phase1-suite.md").write_text(
            md_path.read_text(encoding="utf-8"), encoding="utf-8"
        )

    print(f"wrote {suite_path}")
    print(f"wrote {md_path}")
    if args.copy_web:
        print(f"copied web artifacts to {WEB_DATA_DIR}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Week 3 Agent System Lab Phase 6")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Run one CRM customer-analysis turn")
    demo.add_argument("--query", default="请综合分析客户 CUST-001 的档案、订单和商机")
    demo.add_argument("--customer", default=None)
    demo.add_argument("--user-id", default="demo-user")
    demo.add_argument("--tenant-id", default="tenant-demo")
    demo.add_argument("--session-id", default=None)
    demo.add_argument("--task-id", default="E017")
    demo.add_argument("--fault-pack", default=None)
    demo.add_argument("--sqlite", default=str(DEFAULT_SQLITE))
    demo.add_argument("--out", default=None)
    demo.add_argument("--json", action="store_true")
    demo.set_defaults(func=run_demo)

    export = sub.add_parser("export-suite", help="Run fixed demo cases and write artifacts")
    export.add_argument("--sqlite", default=str(DEFAULT_SQLITE))
    export.add_argument("--copy-web", action="store_true")
    export.set_defaults(func=export_suite)

    evaluate = sub.add_parser("eval", help="Run the demo02 32-task evaluation suite")
    evaluate.add_argument("--variant", choices=["A", "B", "C", "D"], default="D")
    evaluate.add_argument("--all", action="store_true")
    evaluate.add_argument("--sqlite", default=str(DEFAULT_SQLITE))
    evaluate.add_argument("--tenant-id", default="tenant-eval")
    evaluate.add_argument("--task", action="append", default=None)
    evaluate.set_defaults(func=run_eval_command)

    ragseo = sub.add_parser("eval-ragseo", help="Run the fixed RAG / SEO task suite")
    ragseo.add_argument("--sqlite", default=str(DEFAULT_SQLITE))
    ragseo.set_defaults(func=run_ragseo_eval_command)
    return parser


def run_eval_command(args: argparse.Namespace) -> int:
    store = SqliteEvalStore(Path(args.sqlite))
    payload = run_eval(
        variant=args.variant,
        all_variants=args.all,
        store=store,
        tenant_id=args.tenant_id,
        task_ids=args.task,
    )
    written = write_artifacts(payload["runs"])
    for run in payload["runs"]:
        metrics = run.metrics
        print(
            f"variant={run.variant.value} tasks={metrics.total_tasks} "
            f"task_success={metrics.task_success_rate:.4f} "
            f"failed={','.join(metrics.failed_tasks) or 'none'}"
        )
        print(f"wrote {written[run.variant.value]}")
    print(f"wrote {written['matrix']}")
    return 0


def run_ragseo_eval_command(args: argparse.Namespace) -> int:
    runtime = _runtime(Path(args.sqlite))
    payload = run_ragseo_eval(runtime=runtime)
    path = write_ragseo_eval(payload)
    print(
        f"dataset={payload['dataset_version']} tasks={payload['total_tasks']} "
        f"passed={payload['passed_tasks']} failed={','.join(payload['failed_tasks']) or 'none'}"
    )
    print(f"wrote {path}")
    return 0 if not payload["failed_tasks"] else 2


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())

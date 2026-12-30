"""Run A/B/C/D retrieval experiments and write artifacts from the actual run."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from crm_tool_retrieval.config import default_permissions, load_retrieval_config
from crm_tool_retrieval.evaluation.dataset import DATASET_VERSION, load_benchmark
from crm_tool_retrieval.evaluation.metrics import (
    aggregate,
    precision_at_k,
    recall_at_k,
    required_coverage,
    selection_accuracy,
)
from crm_tool_retrieval.paths import EVALUATIONS_DIR, REPORTS_DIR
from crm_tool_retrieval.pipeline import RetrievalEngine
from crm_tool_retrieval.provider.mock_crm import LocalCrmMockAdapter

VARIANTS = {
    "A": "Original Query + Embedding",
    "B": "Query Rewrite + Embedding",
    "C": "Query Rewrite + BM25 + Embedding + RRF",
    "D": "Hybrid Retrieval + Mandatory Injection + Reranker",
}

E2E_SUCCESS_DEFINITION = (
    "E2E success = all required tools are in selected_tools AND each required tool "
    "executes on the local CRM mock adapter without error. Empty lists count as success. "
    "Retrieval injection does not execute tools; execution happens only on this eval path."
)


def _ranked_for_metrics(result, variant: str) -> list[str]:
    trace = result.trace
    if variant == "A" or variant == "B":
        return [h.tool_name for h in trace.embedding]
    if variant == "C":
        return [h.tool_name for h in trace.rrf]
    return [h.tool_name for h in trace.rerank] or list(result.candidate_tools)


def _execute_e2e(adapter: LocalCrmMockAdapter, question: dict[str, Any], selected: list[str], entities: dict[str, Any]) -> dict[str, Any]:
    required = list(question["required_tools"])
    missing = [t for t in required if t not in selected]
    calls = []
    ok = not missing
    args = {
        "customer_id": entities.get("customer_id") or question.get("customer_id"),
        "query_text": question.get("query"),
        "contact_id": entities.get("contact_id"),
        "order_id": entities.get("order_id"),
        "status": entities.get("opportunity_status") or "all",
    }
    if missing:
        return {
            "success": False,
            "reason": f"required tools not selected: {missing}",
            "calls": [],
        }
    for tool in required:
        result = adapter.call(tool, {k: v for k, v in args.items() if v is not None})
        calls.append(result)
        if not result.get("success"):
            ok = False
    return {"success": ok, "reason": None if ok else "adapter_error", "calls": calls}


def run_variant(engine: RetrievalEngine, variant: str, questions: list[dict[str, Any]], k: int) -> dict[str, Any]:
    adapter = LocalCrmMockAdapter()
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    default_perms = default_permissions()
    for question in questions:
        perms = list(question.get("permissions") or default_perms)
        result = engine.retrieve(
            question["query"],
            history=question.get("history") or [],
            permissions=perms,
            variant=variant,
            top_k=k,
        )
        ranked = _ranked_for_metrics(result, variant)
        required = list(question["required_tools"])
        optional = list(question.get("optional_tools") or [])
        irrelevant = list(question.get("irrelevant_tools") or [])
        rec = recall_at_k(required, ranked, k)
        cov = required_coverage(required, result.candidate_tools)
        prec = precision_at_k(required, optional, ranked, k)
        sel = selection_accuracy(required, irrelevant, result.selected_tools)
        e2e = _execute_e2e(adapter, question, result.selected_tools, result.trace.query_plan.entities)
        row = {
            "qid": question["qid"],
            "category": question["category"],
            "query": question["query"],
            "required_tools": required,
            "optional_tools": optional,
            "irrelevant_tools": irrelevant,
            "candidate_tools": result.candidate_tools,
            "selected_tools": result.selected_tools,
            "candidate_count": result.candidate_count,
            "selected_count": len(result.selected_tools),
            "candidates_before_protection": result.trace.candidates_before_protection,
            "injections": [i.model_dump() for i in result.trace.injections],
            "permission_drops": [d.model_dump() for d in result.trace.permission_drops],
            "recall_at_k": rec,
            "required_tool_coverage": cov,
            "precision_at_k": prec,
            "tool_selection_accuracy": sel,
            "estimated_tokens": result.trace.estimated_tokens,
            "retrieval_latency_ms": result.trace.latency_ms,
            "e2e_success": 1.0 if e2e["success"] else 0.0,
            "e2e_reason": e2e.get("reason"),
            "intent": result.trace.query_plan.intent,
        }
        rows.append(row)
        if cov is not None and cov < 1.0:
            failures.append(
                {
                    "qid": question["qid"],
                    "category": question["category"],
                    "query": question["query"],
                    "required_tools": required,
                    "candidate_tools": result.candidate_tools,
                    "missing_required": [t for t in required if t not in result.candidate_tools],
                    "intent": result.trace.query_plan.intent,
                }
            )
    metrics = aggregate(rows)
    before_counts = [len(r["candidates_before_protection"]) for r in rows]
    after_counts = [r["candidate_count"] for r in rows]
    before_cov = []
    for r in rows:
        before_cov.append(required_coverage(r["required_tools"], r["candidates_before_protection"]) or 0.0)
    return {
        "variant": variant,
        "label": VARIANTS[variant],
        "metrics": metrics,
        "candidate_focus": {
            "avg_candidates_before_protection": sum(before_counts) / len(before_counts),
            "avg_candidates_after": sum(after_counts) / len(after_counts),
            "avg_required_coverage_before_protection": sum(before_cov) / len(before_cov),
            "avg_required_coverage_after": metrics["required_tool_coverage"],
        },
        "rows": rows,
        "recall_failures": failures,
        "adapter_source": adapter.source,
    }


def _fmt(value: Any) -> str:
    if value is None:
        return "unavailable"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def write_reports(results: dict[str, dict[str, Any]], engine: RetrievalEngine) -> dict[str, str]:
    EVALUATIONS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat()
    paths: dict[str, str] = {}
    for variant, payload in results.items():
        slim = {k: v for k, v in payload.items() if k != "rows"}
        slim["dataset_version"] = DATASET_VERSION
        slim["ran_at"] = stamp
        slim["embedding_provider"] = engine.embedding_provider.name
        slim["embedding_is_standin"] = engine.embedding_provider.is_standin
        slim["n_questions"] = payload["metrics"]["n"]
        out = EVALUATIONS_DIR / f"week4_variant_{variant}.json"
        full = dict(payload)
        full.update(slim)
        out.write_text(json.dumps(full, ensure_ascii=False, indent=2), encoding="utf-8")
        paths[f"eval_{variant}"] = str(out)

    # Recall failures across variants
    fail_payload = {
        "dataset_version": DATASET_VERSION,
        "ran_at": stamp,
        "note": "A recall failure is a question whose candidate set missed at least one required tool.",
        "variants": {v: results[v]["recall_failures"] for v in results},
    }
    fail_path = REPORTS_DIR / "week4_recall_failures.json"
    fail_path.write_text(json.dumps(fail_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    paths["recall_failures"] = str(fail_path)

    # Performance comparison
    comparison = {
        "dataset_version": DATASET_VERSION,
        "ran_at": stamp,
        "embedding_provider": engine.embedding_provider.name,
        "embedding_is_standin": engine.embedding_provider.is_standin,
        "k": int(load_retrieval_config().get("top_k", 5)),
        "e2e_definition": E2E_SUCCESS_DEFINITION,
        "token_note": "estimated_tokens is a deterministic CJK+token count, not a model bill.",
        "variants": {
            v: {
                "label": results[v]["label"],
                "metrics": results[v]["metrics"],
                "candidate_focus": results[v]["candidate_focus"],
            }
            for v in results
        },
    }
    cmp_path = REPORTS_DIR / "week4_performance_comparison.json"
    cmp_path.write_text(json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8")
    paths["comparison_json"] = str(cmp_path)

    md = _render_markdown(results, engine, stamp)
    md_path = REPORTS_DIR / "week4_experiment_report.md"
    md_path.write_text(md, encoding="utf-8")
    docs_copy = REPORTS_DIR.parent.parent / "docs" / "EXPERIMENT_REPORT.md"
    docs_copy.write_text(md, encoding="utf-8")
    paths["experiment_report"] = str(md_path)
    paths["docs_experiment_report"] = str(docs_copy)

    cmp_md = _render_comparison_md(results, engine, stamp)
    cmp_md_path = REPORTS_DIR / "week4_performance_comparison.md"
    cmp_md_path.write_text(cmp_md, encoding="utf-8")
    paths["comparison_md"] = str(cmp_md_path)
    return paths


def _render_markdown(results: dict[str, dict[str, Any]], engine: RetrievalEngine, stamp: str) -> str:
    k = int(load_retrieval_config().get("top_k", 5))
    standin = engine.embedding_provider.is_standin
    lines = [
        "# Week 4 CRM Tool Retrieval Experiment Report",
        "",
        f"- Dataset: `{DATASET_VERSION}`",
        f"- Ran at: `{stamp}`",
        f"- Questions: `{results['A']['metrics']['n']}`",
        f"- K: `{k}`",
        f"- Embedding provider: `{engine.embedding_provider.name}`",
        f"- Embedding is stand-in: `{standin}`",
        "- Path: rule / stand-in; no LLM key; LLM does not replace retrieval",
        f"- {E2E_SUCCESS_DEFINITION}",
        "- Token consumption is estimated_tokens, not a model bill.",
        "- Demo02 gold `2026-03-14.agentbench.v1` was not modified and is not this benchmark.",
        "",
        "## Metrics",
        "",
        "| Variant | Recall@K | Required Coverage | Precision@K | Selection Acc | Est. Tokens | Latency ms | E2E Success | Avg Candidates |",
        "|---------|----------|-------------------|-------------|---------------|-------------|------------|-------------|----------------|",
    ]
    for v in ("A", "B", "C", "D"):
        m = results[v]["metrics"]
        lines.append(
            "| {v} | {r} | {c} | {p} | {s} | {t} | {l} | {e} | {n} |".format(
                v=v,
                r=_fmt(m["recall_at_k"]),
                c=_fmt(m["required_tool_coverage"]),
                p=_fmt(m["precision_at_k"]),
                s=_fmt(m["tool_selection_accuracy"]),
                t=_fmt(m["estimated_tokens"]),
                l=_fmt(m["retrieval_latency_ms"]),
                e=_fmt(m["e2e_task_success"]),
                n=_fmt(m["avg_candidate_count"]),
            )
        )
    lines += ["", "## Candidate count vs Mandatory Tool Coverage", ""]
    for v in ("A", "B", "C", "D"):
        focus = results[v]["candidate_focus"]
        lines.append(
            f"- {v}: candidates_before={focus['avg_candidates_before_protection']:.4f}, "
            f"candidates_after={focus['avg_candidates_after']:.4f}, "
            f"coverage_before={focus['avg_required_coverage_before_protection']:.4f}, "
            f"coverage_after={focus['avg_required_coverage_after']:.4f}"
        )
    d_before = results["D"]["candidate_focus"]["avg_required_coverage_before_protection"]
    d_after = results["D"]["candidate_focus"]["avg_required_coverage_after"]
    c_after = results["C"]["metrics"]["avg_candidate_count"]
    d_count = results["D"]["metrics"]["avg_candidate_count"]
    lines += ["", "## Focus check", ""]
    if d_after is not None and d_after > d_before:
        lines.append(
            f"D required-tool coverage moved from {d_before:.4f} before protection to {d_after:.4f} after protection."
        )
    elif d_after is not None:
        lines.append(
            f"D required-tool coverage did not rise after protection "
            f"(before={d_before:.4f}, after={d_after:.4f})."
        )
    if d_count is not None and c_after is not None:
        delta = d_count - c_after
        lines.append(
            f"Average candidate count: C={c_after:.4f}, D={d_count:.4f}, delta={delta:.4f}."
        )
        if d_after is not None and d_after > d_before and delta >= 2:
            lines.append(
                "Coverage rose, and average candidate count also rose by "
                f"{delta:.4f} versus C. This run does not show coverage rising "
                "without a large candidate-count increase."
            )
        elif d_after is not None and d_after > d_before:
            lines.append(
                "Coverage rose while the candidate-count increase stayed limited on this run."
            )
    lines += ["", "## Recall failures", ""]
    for v in ("A", "B", "C", "D"):
        fails = results[v]["recall_failures"]
        lines.append(f"### Variant {v} ({len(fails)} questions with missing required tools)")
        if not fails:
            lines.append("")
            lines.append("_None_")
            lines.append("")
            continue
        lines.append("")
        for item in fails[:30]:
            lines.append(
                f"- {item['qid']} [{item['category']}] missing={item['missing_required']} "
                f"candidates={item['candidate_tools']} intent={item['intent']}"
            )
        if len(fails) > 30:
            lines.append(f"- ... {len(fails) - 30} more in week4_recall_failures.json")
        lines.append("")
    if standin:
        lines += [
            "## Embedding honesty",
            "",
            "Scores under Embedding / RRF on this run come from `hashing-standin-v1`. "
            "They are not results from a trained embedding model or a hosted embedding API.",
            "",
        ]
    return "\n".join(lines) + "\n"


def _render_comparison_md(results: dict[str, dict[str, Any]], engine: RetrievalEngine, stamp: str) -> str:
    lines = [
        "# Week 4 Performance Comparison",
        "",
        f"- Dataset: `{DATASET_VERSION}`",
        f"- Ran at: `{stamp}`",
        f"- Embedding: `{engine.embedding_provider.name}` stand-in=`{engine.embedding_provider.is_standin}`",
        "",
        "| Variant | Label | Recall@K | Coverage | Precision@K | Selection | Latency ms | Candidates |",
        "|---------|-------|----------|----------|-------------|-----------|------------|------------|",
    ]
    for v in ("A", "B", "C", "D"):
        m = results[v]["metrics"]
        lines.append(
            f"| {v} | {results[v]['label']} | {_fmt(m['recall_at_k'])} | {_fmt(m['required_tool_coverage'])} | "
            f"{_fmt(m['precision_at_k'])} | {_fmt(m['tool_selection_accuracy'])} | "
            f"{_fmt(m['retrieval_latency_ms'])} | {_fmt(m['avg_candidate_count'])} |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def run_all() -> dict[str, Any]:
    questions = load_benchmark()
    engine = RetrievalEngine()
    k = int(load_retrieval_config().get("top_k", 5))
    results = {v: run_variant(engine, v, questions, k) for v in ("A", "B", "C", "D")}
    paths = write_reports(results, engine)
    return {
        "dataset_version": DATASET_VERSION,
        "embedding_provider": engine.embedding_provider.name,
        "embedding_is_standin": engine.embedding_provider.is_standin,
        "metrics": {v: results[v]["metrics"] for v in results},
        "candidate_focus": {v: results[v]["candidate_focus"] for v in results},
        "paths": paths,
        "recall_failure_counts": {v: len(results[v]["recall_failures"]) for v in results},
    }

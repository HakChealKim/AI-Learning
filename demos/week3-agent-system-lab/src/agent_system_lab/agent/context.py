"""Four-layer Context Manager with a deterministic token estimate."""

from __future__ import annotations

import json
from typing import Any, Protocol

from agent_system_lab.memory.store import MemoryStore
from agent_system_lab.models import (
    ContextBundle,
    MemoryItem,
    Observation,
    SessionRecord,
    TaskContext,
    TokenBudget,
)

SYSTEM_CONTEXT = (
    "只读 mock CRM。结论必须带 source_tool 与 record_ids。"
    "禁止编造沟通、跟进或风险数据；缺工具时写入 uncertainties。"
)


def estimate_tokens(text: str) -> int:
    ascii_chars = 0
    non_ascii = 0
    for char in text:
        if ord(char) < 128:
            ascii_chars += 1
        else:
            non_ascii += 1
    return (ascii_chars + 3) // 4 + non_ascii


def estimate_payload_tokens(payload: Any) -> int:
    return estimate_tokens(json.dumps(payload, ensure_ascii=False, sort_keys=True))


def observation_key(observation: Observation) -> tuple[Any, ...]:
    return (
        observation.tool,
        tuple(observation.record_ids),
        observation.success,
        observation.error_code,
        observation.empty_result,
    )


def dedupe_observations(observations: list[Observation]) -> list[Observation]:
    latest_index: dict[tuple[Any, ...], int] = {}
    for index, observation in enumerate(observations):
        latest_index[observation_key(observation)] = index
    kept: list[Observation] = []
    for index, observation in enumerate(observations):
        key = observation_key(observation)
        if latest_index[key] != index:
            marked = observation.model_copy(deep=True)
            marked.duplicate_of = observations[latest_index[key]].raw_result_id
            continue
        kept.append(observation.model_copy(deep=True))
    return kept


def _message_view(session: SessionRecord, limit: int) -> tuple[list[dict[str, Any]], int]:
    history = session.conversation_history
    dropped = max(0, len(history) - limit)
    window = history[-limit:] if limit >= 0 else history
    recent = [
        {
            "turn_index": message.turn_index,
            "role": message.role,
            "content": message.content,
        }
        for message in window
    ]
    return recent, dropped


def _memory_view(items: list[MemoryItem]) -> list[dict[str, Any]]:
    return [
        {
            "kind": item.kind,
            "content": item.content,
            "source_trace_id": item.source_trace_id,
        }
        for item in items
    ]


def _task_view(task: TaskContext, *, compact: bool) -> dict[str, Any]:
    observations = []
    record_ids: list[str] = []
    raw_ids: list[str] = []
    for observation in task.observations:
        record_ids.extend(observation.record_ids)
        raw_ids.append(observation.raw_result_id)
        if compact:
            observations.append(
                {
                    "tool": observation.tool,
                    "summary": observation.summary,
                    "record_ids": observation.record_ids,
                    "raw_result_id": observation.raw_result_id,
                    "success": observation.success,
                    "empty_result": observation.empty_result,
                    "error_code": observation.error_code,
                }
            )
        else:
            observations.append(observation.model_dump(mode="json"))
    return {
        "intent": task.intent,
        "entities": task.entities,
        "plan_id": task.plan_id,
        "observations": observations,
        "record_ids": record_ids,
        "raw_result_ids": raw_ids,
    }


class ContextManager(Protocol):
    def build(
        self,
        session: SessionRecord,
        task: TaskContext,
        budget: TokenBudget,
    ) -> ContextBundle: ...


class RuleContextManager:
    def __init__(self, memory: MemoryStore) -> None:
        self.memory = memory

    def build(
        self,
        session: SessionRecord,
        task: TaskContext,
        budget: TokenBudget,
    ) -> ContextBundle:
        observations = dedupe_observations(task.observations)
        task = task.model_copy(update={"observations": observations})
        recent_limit = budget.recent_message_limit
        long_term_limit = budget.long_term_limit
        compact_task = False
        compressed = False

        memories = self.memory.list(
            tenant_id=session.tenant_id,
            user_id=session.user_id,
            limit=max(long_term_limit, 0),
        )

        def assemble() -> ContextBundle:
            recent, dropped = _message_view(session, recent_limit)
            if dropped and session.session_summary:
                recent = [
                    {
                        "turn_index": 0,
                        "role": "system",
                        "content": f"更早对话摘要：{session.session_summary}",
                    },
                    *recent,
                ]
            task_view = _task_view(task, compact=compact_task)
            bundle = ContextBundle(
                system=SYSTEM_CONTEXT,
                task=task_view,
                recent=recent,
                long_term=_memory_view(memories[:long_term_limit]),
                compressed=compressed or dropped > 0 or compact_task,
                dropped_recent=dropped,
                raw_result_ids=list(task_view["raw_result_ids"]),
                record_ids=list(task_view["record_ids"]),
            )
            bundle.estimated_tokens = estimate_payload_tokens(
                {
                    "system": bundle.system,
                    "task": bundle.task,
                    "recent": bundle.recent,
                    "long_term": bundle.long_term,
                }
            )
            bundle.over_budget = bundle.estimated_tokens > budget.max_tokens
            return bundle

        bundle = assemble()
        if not bundle.over_budget:
            if bundle.dropped_recent:
                bundle.compressed = True
            return bundle

        compressed = True
        while bundle.over_budget and long_term_limit > 0:
            long_term_limit -= 1
            bundle = assemble()
        while bundle.over_budget and recent_limit > 0:
            recent_limit -= 1
            bundle = assemble()
        if bundle.over_budget and not compact_task:
            compact_task = True
            bundle = assemble()
        bundle.compressed = True
        bundle.over_budget = bundle.estimated_tokens > budget.max_tokens
        return bundle

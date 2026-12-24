"""Rule-based intent recognizer. Default Phase 1 path; no LLM key required."""

from __future__ import annotations

import re
from typing import Any

from agent_system_lab.models import IntentLabel, IntentResult, SessionRecord

CUSTOMER_RE = re.compile(r"CUST-\d+", re.IGNORECASE)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
CORRECT_RE = re.compile(
    r"(不是|改成|换成|更正为|纠正为|instead of|not)\s*(CUST-\d+).{0,12}(是|为|to|换成)?\s*(CUST-\d+)",
    re.IGNORECASE,
)

REQUIRED_DATA = {
    IntentLabel.CUSTOMER_PROFILE: ["profile"],
    IntentLabel.CUSTOMER_PURCHASE: ["profile", "orders"],
    IntentLabel.CUSTOMER_OPPORTUNITY: ["profile", "opportunities"],
    IntentLabel.CUSTOMER_RISK: ["profile", "orders", "opportunities"],
    IntentLabel.CUSTOMER_FOLLOWUP: ["profile", "orders", "opportunities"],
    IntentLabel.CUSTOMER_COMPREHENSIVE: ["profile", "orders", "opportunities"],
    IntentLabel.RAG_SEARCH: [],
    IntentLabel.SEO_ANALYSIS: [],
    IntentLabel.GENERAL_QA: [],
}

COMPLEXITY = {
    IntentLabel.CUSTOMER_PROFILE: "low",
    IntentLabel.CUSTOMER_PURCHASE: "medium",
    IntentLabel.CUSTOMER_OPPORTUNITY: "medium",
    IntentLabel.CUSTOMER_RISK: "high",
    IntentLabel.CUSTOMER_FOLLOWUP: "high",
    IntentLabel.CUSTOMER_COMPREHENSIVE: "high",
    IntentLabel.RAG_SEARCH: "medium",
    IntentLabel.SEO_ANALYSIS: "medium",
    IntentLabel.GENERAL_QA: "low",
}


def _opportunity_status(query: str) -> str | None:
    text = query.lower()
    if any(k in query for k in ("全部商机", "所有商机", "全部的商机")) or "status=all" in text:
        return "all"
    if any(k in query for k in ("已关闭", "关闭商机", "关闭的商机")) or "closed" in text:
        return "closed"
    if any(k in query for k in ("开放商机", "进行中的商机")) or "open opportunit" in text:
        return "open"
    return None


def _classify(query: str) -> IntentLabel:
    text = query.lower()
    if any(k in text for k in ("rag", "检索文档", "知识库", "文档搜索")):
        return IntentLabel.RAG_SEARCH
    if any(k in text for k in ("seo", "关键词研究", "网站内容")):
        return IntentLabel.SEO_ANALYSIS
    if any(k in text for k in ("综合", "全面", "汇总", "comprehensive", "summary", "e017")):
        return IntentLabel.CUSTOMER_COMPREHENSIVE
    if any(k in text for k in ("风险", "risk")):
        return IntentLabel.CUSTOMER_RISK
    if any(k in text for k in ("跟进", "follow-up", "followup", "follow up")):
        return IntentLabel.CUSTOMER_FOLLOWUP
    has_order = any(k in text for k in ("订单", "采购", "order", "purchase"))
    has_opp = any(k in text for k in ("商机", "机会", "opportunity"))
    has_profile = any(k in text for k in ("画像", "档案", "资料", "profile"))
    if has_order and has_opp:
        return IntentLabel.CUSTOMER_COMPREHENSIVE
    if has_order:
        return IntentLabel.CUSTOMER_PURCHASE
    if has_opp:
        return IntentLabel.CUSTOMER_OPPORTUNITY
    if has_profile or "客户" in query:
        return IntentLabel.CUSTOMER_PROFILE
    return IntentLabel.GENERAL_QA


class RuleIntentRecognizer:
    def recognize(self, *, query: str, session: SessionRecord) -> IntentResult:
        entities: dict[str, Any] = {}
        corrected = False
        inherited = False

        correction = CORRECT_RE.search(query)
        ids = [m.group(0).upper() for m in CUSTOMER_RE.finditer(query)]
        if correction:
            entities["customer_id"] = correction.group(4).upper()
            corrected = True
        elif ids:
            entities["customer_id"] = ids[-1]

        dates = DATE_RE.findall(query)
        if len(dates) >= 2:
            entities["start_date"] = dates[0]
            entities["end_date"] = dates[1]
        elif len(dates) == 1:
            entities["start_date"] = dates[0]

        status = _opportunity_status(query)
        if status is not None:
            entities["opportunity_status"] = status

        intent = _classify(query)
        last = session.last_intent
        if last is not None:
            if "customer_id" not in entities and last.entities.get("customer_id"):
                entities["customer_id"] = last.entities["customer_id"]
                inherited = True
            if "start_date" not in entities and last.entities.get("start_date"):
                entities["start_date"] = last.entities["start_date"]
                inherited = True
            if "end_date" not in entities and last.entities.get("end_date"):
                entities["end_date"] = last.entities["end_date"]
                inherited = True
            if intent == IntentLabel.GENERAL_QA and last.intent != IntentLabel.GENERAL_QA:
                intent = last.intent
                inherited = True

        required = list(REQUIRED_DATA[intent])
        requires_tools = intent not in {
            IntentLabel.GENERAL_QA,
            IntentLabel.RAG_SEARCH,
            IntentLabel.SEO_ANALYSIS,
        }
        if intent == IntentLabel.GENERAL_QA and entities.get("customer_id"):
            requires_tools = True
            required = ["profile"]

        return IntentResult(
            intent=intent,
            entities=entities,
            required_data=required,
            requires_tools=requires_tools,
            complexity=COMPLEXITY[intent],  # type: ignore[arg-type]
            inherited_from_session=inherited,
            corrected=corrected,
        )

"""Rule-based intent recognizer. Default Phase 1 path; no LLM key required."""

from __future__ import annotations

import re
from typing import Any

from agent_system_lab.models import IntentLabel, IntentResult, SessionRecord

CUSTOMER_RE = re.compile(r"CUST-\d+", re.IGNORECASE)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
PAGE_RE = re.compile(r"PAGE-\d+", re.IGNORECASE)
KEYWORD_ID_RE = re.compile(r"KW-\d+", re.IGNORECASE)
TOP_K_RE = re.compile(r"(?:top[_ ]?k|前)\s*[=:]?\s*(\d+)", re.IGNORECASE)
RAG_COLON_RE = re.compile(
    r"(?:检索文档|文档搜索|知识库|rag(?:\s*search)?)\s*[:：]\s*(.+)$",
    re.IGNORECASE,
)
KEYWORD_COLON_RE = re.compile(r"(?:关键词研究|关键词)\s*[:：]\s*(.+)$")
CORRECT_RE = re.compile(
    r"(不是|改成|换成|更正为|纠正为|instead of|not)\s*(CUST-\d+).{0,12}(是|为|to|换成)?\s*(CUST-\d+)",
    re.IGNORECASE,
)
RAG_FILLERS = (
    "请做一次",
    "请",
    "文档搜索",
    "检索文档",
    "知识库",
    "文档检索",
    "搜索",
    "rag",
)

REQUIRED_DATA = {
    IntentLabel.CUSTOMER_PROFILE: ["profile"],
    IntentLabel.CUSTOMER_PURCHASE: ["profile", "orders"],
    IntentLabel.CUSTOMER_OPPORTUNITY: ["profile", "opportunities"],
    IntentLabel.CUSTOMER_RISK: ["profile", "orders", "opportunities"],
    IntentLabel.CUSTOMER_FOLLOWUP: ["profile", "orders", "opportunities"],
    IntentLabel.CUSTOMER_COMPREHENSIVE: ["profile", "orders", "opportunities"],
    IntentLabel.RAG_SEARCH: ["documents"],
    IntentLabel.SEO_ANALYSIS: ["page"],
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


def _rag_query_text(query: str) -> str | None:
    match = RAG_COLON_RE.search(query)
    if match:
        text = match.group(1).strip()
        return text or None
    stripped = query
    for token in RAG_FILLERS:
        stripped = re.sub(re.escape(token), " ", stripped, flags=re.IGNORECASE)
    stripped = re.sub(r"\s+", " ", stripped).strip(" ：:，,。")
    return stripped or None


def _seo_keyword(query: str) -> str | None:
    match = KEYWORD_COLON_RE.search(query)
    if match:
        text = match.group(1).strip()
        return text or None
    return None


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

        if intent == IntentLabel.RAG_SEARCH:
            query_text = _rag_query_text(query)
            if query_text:
                entities["query_text"] = query_text
            top_k = TOP_K_RE.search(query)
            entities["top_k"] = int(top_k.group(1)) if top_k else 3
        if intent == IntentLabel.SEO_ANALYSIS:
            page_ids = [item.upper() for item in PAGE_RE.findall(query)]
            if page_ids:
                entities["page_id"] = page_ids[-1]
            keyword_ids = [item.upper() for item in KEYWORD_ID_RE.findall(query)]
            if keyword_ids:
                entities["keyword_id"] = keyword_ids[-1]
            keyword = _seo_keyword(query)
            if keyword:
                entities["keyword"] = keyword
            if "关键词" in query:
                entities["seo_mode"] = "keyword"
            else:
                entities["seo_mode"] = "page"
                if "page_id" not in entities:
                    entities["page_id"] = "PAGE-001"
                    entities["used_default_page"] = True

        required = list(REQUIRED_DATA[intent])
        if intent == IntentLabel.SEO_ANALYSIS and entities.get("seo_mode") == "keyword":
            required = ["keywords"]
            if entities.get("page_id"):
                required = ["page", "keywords"]
        requires_tools = intent != IntentLabel.GENERAL_QA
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

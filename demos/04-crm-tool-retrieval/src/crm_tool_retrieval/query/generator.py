"""Rule-based Query Generator. Default path; no LLM."""

from __future__ import annotations

import re
from typing import Any

from crm_tool_retrieval.config import load_keyword_dictionary
from crm_tool_retrieval.models import QueryPlan

CUSTOMER_RE = re.compile(r"CUST-\d+", re.IGNORECASE)
CONTACT_RE = re.compile(r"CON-\d+", re.IGNORECASE)
ORDER_RE = re.compile(r"ORD-\d+", re.IGNORECASE)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
NAME_HINTS = {
    "example company": "CUST-001",
    "example": "CUST-001",
    "northwind": "CUST-002",
    "silent peak": "CUST-003",
}

INTENT_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("CUSTOMER_COMPREHENSIVE", ("综合", "全面", "摸底", "360", "comprehensive", "汇总分析")),
    ("RISK_ANALYSIS", ("风险", "流失", "risk")),
    ("ORDER_STATS", ("统计", "汇总", "总额", "销售额", "均价", "金额汇总", "成交了多少", "多少钱", "stats")),
    ("OPPORTUNITY_ANALYSIS", ("商机", "机会", "漏斗", "管道", "pipeline", "opportunity")),
    ("SALES_FOLLOWUP", ("跟进", "拜访", "沟通记录", "followup", "follow-up")),
    ("CONTACT_QUERY", ("联系人", "对接人", "通讯录", "联系方式", "contact")),
    ("ORDER_QUERY", ("订单", "采购记录", "成交记录", "order")),
    ("CUSTOMER_DETAIL", ("详情", "档案", "资料", "画像", "detail", "profile")),
    ("CUSTOMER_QUERY", ("客户列表", "查客户", "找客户", "检索客户", "有哪些客户", "客户查询")),
    ("MULTI_TOOL", ("以及", "并且", "同时", "和订单", "和商机", "还有")),
]

INTENT_CAPABILITIES = {
    "CUSTOMER_QUERY": ["customer_query"],
    "CUSTOMER_DETAIL": ["customer_detail"],
    "CONTACT_QUERY": ["contact_query"],
    "ORDER_QUERY": ["order_query"],
    "ORDER_STATS": ["order_stats"],
    "SALES_FOLLOWUP": ["sales_followup"],
    "OPPORTUNITY_ANALYSIS": ["opportunity_analysis", "opportunity_query"],
    "CUSTOMER_COMPREHENSIVE": [
        "customer_comprehensive",
        "customer_detail",
        "order_stats",
        "opportunity_query",
        "contact_query",
        "sales_followup",
    ],
    "RISK_ANALYSIS": ["risk_analysis", "customer_detail"],
    "MULTI_TOOL": ["customer_detail"],
    "GENERAL": ["customer_query"],
}

REWRITE_CANON = {
    "CUSTOMER_QUERY": "客户查询 客户列表 customer.search",
    "CUSTOMER_DETAIL": "客户详情 客户档案 customer.get_detail",
    "CONTACT_QUERY": "联系人查询 contact.list",
    "ORDER_QUERY": "订单查询 订单列表 order.list",
    "ORDER_STATS": "订单统计 金额汇总 order.stats",
    "SALES_FOLLOWUP": "销售跟进 跟进记录 followup.list",
    "OPPORTUNITY_ANALYSIS": "商机分析 商机漏斗 opportunity.analyze opportunity.list",
    "CUSTOMER_COMPREHENSIVE": "客户综合分析 analysis.customer 客户详情 订单统计 商机 联系人 跟进",
    "RISK_ANALYSIS": "客户风险分析 analysis.risk",
    "MULTI_TOOL": "多工具组合 客户详情",
    "GENERAL": "客户查询",
}


def _history_text(history: list[dict[str, Any]] | None) -> str:
    if not history:
        return ""
    parts: list[str] = []
    for turn in history:
        content = turn.get("content") or turn.get("query") or ""
        parts.append(str(content))
    return " ".join(parts)


class QueryGenerator:
    """Intent, entities, capabilities, rewrite, and multi-query. Rule-based."""

    def __init__(self) -> None:
        self.dictionary = load_keyword_dictionary()

    def generate(
        self,
        query: str,
        history: list[dict[str, Any]] | None = None,
    ) -> QueryPlan:
        text = query.strip()
        hist = _history_text(history)
        inherited = False
        entities = self._extract_entities(text)
        if not entities.get("customer_id") and hist:
            prev = self._extract_entities(hist)
            if prev.get("customer_id"):
                entities["customer_id"] = prev["customer_id"]
                inherited = True
        intent = self._recognize_intent(text)
        if intent == "GENERAL" and hist:
            prev_intent = self._recognize_intent(hist)
            if self._is_followup_turn(text) and prev_intent != "GENERAL":
                intent = self._followup_intent(text, prev_intent)
                inherited = True
        capabilities = self._extract_capabilities(text, intent)
        rewritten = self._rewrite(text, intent, entities, capabilities)
        queries = self._multi_query(text, rewritten, intent, entities, capabilities)
        return QueryPlan(
            original_query=text,
            intent=intent,
            entities=entities,
            capabilities=capabilities,
            rewritten_query=rewritten,
            queries=queries,
            inherited_from_context=inherited,
        )

    def _recognize_intent(self, query: str) -> str:
        lowered = query.lower()
        hits: list[str] = []
        for intent, keys in INTENT_RULES:
            if any(k.lower() in lowered or k in query for k in keys):
                hits.append(intent)
        if "CUSTOMER_COMPREHENSIVE" in hits:
            return "CUSTOMER_COMPREHENSIVE"
        specific = [h for h in hits if h != "MULTI_TOOL"]
        if "ORDER_STATS" in specific and "ORDER_QUERY" in specific:
            specific = [h for h in specific if h != "ORDER_QUERY"]
        if "CUSTOMER_DETAIL" in specific and "CUSTOMER_QUERY" in specific:
            specific = [h for h in specific if h != "CUSTOMER_QUERY"]
        if "OPPORTUNITY_ANALYSIS" in specific and "ORDER_QUERY" in specific and "订单" not in query:
            specific = [h for h in specific if h != "ORDER_QUERY"]
        combo = any(k in query for k in ("以及", "并且", "同时", "还有", "和"))
        if (combo or len(specific) >= 2) and len(specific) >= 2:
            return "MULTI_TOOL"
        if specific:
            return specific[0]
        if "MULTI_TOOL" in hits:
            return "MULTI_TOOL"
        if CUSTOMER_RE.search(query) and any(k in query for k in ("怎么样", "如何", "看看", "情况")):
            return "CUSTOMER_DETAIL"
        if any(k in query for k in ("客户", "顾客", "customer")):
            return "CUSTOMER_QUERY"
        return "GENERAL"

    def _extract_entities(self, query: str) -> dict[str, Any]:
        entities: dict[str, Any] = {}
        cust = CUSTOMER_RE.search(query)
        if cust:
            entities["customer_id"] = cust.group(0).upper()
        else:
            lowered = query.lower()
            for hint, cid in NAME_HINTS.items():
                if hint in lowered:
                    entities["customer_id"] = cid
                    entities["customer_name"] = hint
                    break
        contact = CONTACT_RE.search(query)
        if contact:
            entities["contact_id"] = contact.group(0).upper()
        order = ORDER_RE.search(query)
        if order:
            entities["order_id"] = order.group(0).upper()
        dates = DATE_RE.findall(query)
        if len(dates) >= 2:
            entities["date_range"] = {"start": dates[0], "end": dates[1]}
        elif len(dates) == 1:
            entities["date"] = dates[0]
        if "closed" in query.lower() or "已关闭" in query or "关闭商机" in query:
            entities["opportunity_status"] = "closed"
        elif "全部商机" in query or "所有商机" in query:
            entities["opportunity_status"] = "all"
        elif "开放" in query or "open" in query.lower():
            entities["opportunity_status"] = "open"
        # Free-text customer search leftovers.
        if "query_text" not in entities:
            stripped = CUSTOMER_RE.sub("", query).strip()
            if stripped:
                entities["query_text"] = stripped
        return entities

    def _extract_capabilities(self, query: str, intent: str) -> list[str]:
        caps = list(INTENT_CAPABILITIES.get(intent, []))
        lowered = query.lower()
        extra_map = [
            ("联系人", "contact_query"),
            ("订单统计", "order_stats"),
            ("统计", "order_stats"),
            ("订单", "order_query"),
            ("跟进", "sales_followup"),
            ("商机", "opportunity_query"),
            ("风险", "risk_analysis"),
            ("详情", "customer_detail"),
            ("档案", "customer_detail"),
        ]
        for key, cap in extra_map:
            if key in query or key in lowered:
                if cap not in caps:
                    caps.append(cap)
        return caps

    def _rewrite(
        self,
        query: str,
        intent: str,
        entities: dict[str, Any],
        capabilities: list[str],
    ) -> str:
        expansions: list[str] = [query, REWRITE_CANON.get(intent, "")]
        for surface, values in self.dictionary.items():
            if surface.lower() in query.lower() or surface in query:
                expansions.extend(values)
        if entities.get("customer_id"):
            expansions.append(str(entities["customer_id"]))
        expansions.extend(capabilities)
        # Dedup while preserving order.
        seen: set[str] = set()
        ordered: list[str] = []
        for item in expansions:
            token = str(item).strip()
            if token and token not in seen:
                seen.add(token)
                ordered.append(token)
        return " ".join(ordered)

    def _multi_query(
        self,
        original: str,
        rewritten: str,
        intent: str,
        entities: dict[str, Any],
        capabilities: list[str],
    ) -> list[dict[str, str]]:
        cap_text = " ".join(capabilities) if capabilities else intent
        entity_bits = [str(v) for k, v in entities.items() if k in {"customer_id", "contact_id", "order_id"}]
        entity_text = " ".join(entity_bits + [REWRITE_CANON.get(intent, "")]).strip()
        return [
            {"kind": "original", "text": original},
            {"kind": "rewritten", "text": rewritten},
            {"kind": "capability", "text": cap_text},
            {"kind": "entity", "text": entity_text or original},
        ]

    def _is_followup_turn(self, query: str) -> bool:
        markers = ("那", "继续", "同上", "还有", "呢", "再看", "接着", "订单呢", "商机呢")
        return any(m in query for m in markers) or len(query) <= 12

    def _followup_intent(self, query: str, prev_intent: str) -> str:
        current = self._recognize_intent(query)
        if current != "GENERAL":
            return current
        return prev_intent

"""Narrow adapter over local CRM mock data.

Customer / order / opportunity facts match the existing lab mock
(CUST-001 Example Company, CUST-002 Northwind Trading, CUST-003 Silent Peak Ltd).
Contacts and follow-ups are week-4 catalog extensions on the same customer IDs.
If `crm_eval.tools.data` is importable, profile/order/opportunity reads go through
that existing mock instead of a second copy of those three tables.
"""

from __future__ import annotations

from typing import Any

CUSTOMERS = {
    "CUST-001": {
        "customer_id": "CUST-001",
        "customer_name": "Example Company",
        "industry": "Manufacturing",
        "country": "Japan",
        "status": "active",
        "note": "priority account",
    },
    "CUST-002": {
        "customer_id": "CUST-002",
        "customer_name": "Northwind Trading",
        "industry": "Retail",
        "country": "USA",
        "status": "active",
        "note": "standard account",
    },
    "CUST-003": {
        "customer_id": "CUST-003",
        "customer_name": "Silent Peak Ltd",
        "industry": "Logistics",
        "country": "Germany",
        "status": "inactive",
        "note": "no recent orders",
    },
}

ORDERS = {
    "CUST-001": [
        {"order_id": "ORD-1001", "amount": 12000, "currency": "USD", "status": "completed", "created_at": "2026-10-15"},
        {"order_id": "ORD-1002", "amount": 4500, "currency": "USD", "status": "completed", "created_at": "2026-11-02"},
    ],
    "CUST-002": [
        {"order_id": "ORD-2001", "amount": 800, "currency": "USD", "status": "completed", "created_at": "2026-09-20"},
    ],
    "CUST-003": [],
}

OPPORTUNITIES = {
    "CUST-001": [
        {"opportunity_id": "OPP-1001", "name": "Annual Supply Contract", "amount": 50000, "stage": "proposal", "status": "open"},
        {"opportunity_id": "OPP-1002", "name": "Spare Parts Bundle", "amount": 8000, "stage": "closed_won", "status": "closed"},
    ],
    "CUST-002": [
        {"opportunity_id": "OPP-2001", "name": "Store Expansion", "amount": 15000, "stage": "qualification", "status": "open"},
    ],
    "CUST-003": [],
}

CONTACTS = {
    "CUST-001": [
        {"contact_id": "CON-1001", "name": "Sato", "title": "Procurement", "email": "sato@examplecorp.test"},
        {"contact_id": "CON-1002", "name": "Ito", "title": "Plant Manager", "email": "ito@examplecorp.test"},
    ],
    "CUST-002": [
        {"contact_id": "CON-2001", "name": "Lee", "title": "Buyer", "email": "lee@northwind.test"},
    ],
    "CUST-003": [
        {"contact_id": "CON-3001", "name": "Keller", "title": "Ops", "email": "keller@silentpeak.test"},
    ],
}

FOLLOWUPS = {
    "CUST-001": [
        {"followup_id": "FU-1001", "note": "Proposal review call", "at": "2026-11-10"},
    ],
    "CUST-002": [
        {"followup_id": "FU-2001", "note": "Store expansion intro", "at": "2026-10-02"},
    ],
    "CUST-003": [],
}


def _try_demo02() -> Any | None:
    try:
        from crm_eval.tools import data as demo02_data  # type: ignore

        return demo02_data
    except Exception:
        return None


class LocalCrmMockAdapter:
    source = "week4-local-crm-mock"

    def __init__(self) -> None:
        self._demo02 = _try_demo02()
        if self._demo02 is not None:
            self.source = "demo02-crm-mock+week4-extensions"

    def call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        handler = getattr(self, f"_call_{tool_name.replace('.', '_')}", None)
        if handler is None:
            return {"success": False, "tool": tool_name, "error": "unknown_tool", "data": None, "source": self.source}
        try:
            data = handler(arguments)
        except KeyError as exc:
            return {"success": False, "tool": tool_name, "error": f"missing:{exc}", "data": None, "source": self.source}
        except Exception as exc:  # pragma: no cover - defensive
            return {"success": False, "tool": tool_name, "error": str(exc), "data": None, "source": self.source}
        if data is None:
            return {"success": False, "tool": tool_name, "error": "not_found", "data": None, "source": self.source}
        return {"success": True, "tool": tool_name, "error": None, "data": data, "source": self.source}

    def _profile(self, customer_id: str) -> dict[str, Any] | None:
        if self._demo02 is not None:
            row = self._demo02.CUSTOMERS.get(customer_id)
            if row is None:
                return None
            payload = row.model_dump() if hasattr(row, "model_dump") else dict(row)
            extra = CUSTOMERS.get(customer_id, {})
            payload.setdefault("note", extra.get("note"))
            return payload
        row = CUSTOMERS.get(customer_id)
        return dict(row) if row else None

    def _orders(self, customer_id: str) -> list[dict[str, Any]]:
        if self._demo02 is not None:
            block = self._demo02.ORDERS.get(customer_id)
            if block is None:
                return []
            items = block.items if hasattr(block, "items") else block.get("items", [])
            out = []
            for item in items:
                out.append(item.model_dump() if hasattr(item, "model_dump") else dict(item))
            return out
        return [dict(x) for x in ORDERS.get(customer_id, [])]

    def _opps(self, customer_id: str) -> list[dict[str, Any]]:
        if self._demo02 is not None:
            block = self._demo02.OPPORTUNITIES.get(customer_id)
            if block is None:
                return []
            items = block.items if hasattr(block, "items") else block.get("items", [])
            out = []
            for item in items:
                out.append(item.model_dump() if hasattr(item, "model_dump") else dict(item))
            return out
        return [dict(x) for x in OPPORTUNITIES.get(customer_id, [])]

    def _call_customer_search(self, arguments: dict[str, Any]) -> dict[str, Any]:
        query = str(arguments.get("query_text") or arguments.get("customer_id") or "").lower()
        hits = []
        for cid in CUSTOMERS:
            profile = self._profile(cid) or {}
            blob = " ".join(str(v).lower() for v in profile.values())
            if not query or query in blob or cid.lower() in query:
                hits.append(profile)
        return {"items": hits, "total": len(hits)}

    def _call_customer_get_detail(self, arguments: dict[str, Any]) -> dict[str, Any] | None:
        return self._profile(str(arguments["customer_id"]))

    def _call_customer_get_profile(self, arguments: dict[str, Any]) -> dict[str, Any] | None:
        profile = self._profile(str(arguments["customer_id"]))
        if profile is None:
            return None
        keep = ("customer_id", "customer_name", "industry", "country", "status")
        return {k: profile.get(k) for k in keep}

    def _call_contact_list(self, arguments: dict[str, Any]) -> dict[str, Any]:
        cid = str(arguments["customer_id"])
        items = [dict(x) for x in CONTACTS.get(cid, [])]
        return {"items": items, "total": len(items)}

    def _call_contact_get(self, arguments: dict[str, Any]) -> dict[str, Any] | None:
        wanted = str(arguments["contact_id"])
        for items in CONTACTS.values():
            for item in items:
                if item["contact_id"] == wanted:
                    return dict(item)
        return None

    def _call_order_list(self, arguments: dict[str, Any]) -> dict[str, Any]:
        cid = str(arguments["customer_id"])
        items = self._orders(cid)
        start = arguments.get("start_date")
        end = arguments.get("end_date")
        if start and end:
            items = [i for i in items if str(start) <= str(i.get("created_at")) <= str(end)]
        return {"items": items, "total": len(items)}

    def _call_order_get(self, arguments: dict[str, Any]) -> dict[str, Any] | None:
        wanted = str(arguments["order_id"])
        for cid in CUSTOMERS:
            for item in self._orders(cid):
                if item["order_id"] == wanted:
                    return dict(item)
        return None

    def _call_order_stats(self, arguments: dict[str, Any]) -> dict[str, Any]:
        items = self._orders(str(arguments["customer_id"]))
        total_amount = sum(float(i.get("amount") or 0) for i in items)
        count = len(items)
        return {
            "order_count": count,
            "total_amount": total_amount,
            "avg_amount": (total_amount / count) if count else 0.0,
        }

    def _call_followup_list(self, arguments: dict[str, Any]) -> dict[str, Any]:
        items = [dict(x) for x in FOLLOWUPS.get(str(arguments["customer_id"]), [])]
        return {"items": items, "total": len(items)}

    def _call_followup_create(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return {"created": False, "reason": "retrieval demo path does not execute writes", "arguments": arguments}

    def _call_opportunity_list(self, arguments: dict[str, Any]) -> dict[str, Any]:
        items = self._opps(str(arguments["customer_id"]))
        status = arguments.get("status") or arguments.get("opportunity_status") or "all"
        if status != "all":
            items = [i for i in items if i.get("status") == status]
        return {"items": items, "total": len(items)}

    def _call_opportunity_analyze(self, arguments: dict[str, Any]) -> dict[str, Any]:
        items = self._opps(str(arguments["customer_id"]))
        open_items = [i for i in items if i.get("status") == "open"]
        return {
            "open_count": len(open_items),
            "open_amount": sum(float(i.get("amount") or 0) for i in open_items),
            "stages": sorted({str(i.get("stage")) for i in items}),
        }

    def _call_analysis_customer(self, arguments: dict[str, Any]) -> dict[str, Any] | None:
        cid = str(arguments["customer_id"])
        detail = self._profile(cid)
        if detail is None:
            return None
        return {
            "detail": detail,
            "contacts": self._call_contact_list({"customer_id": cid}),
            "order_stats": self._call_order_stats({"customer_id": cid}),
            "followups": self._call_followup_list({"customer_id": cid}),
            "opportunities": self._call_opportunity_list({"customer_id": cid, "status": "all"}),
        }

    def _call_analysis_risk(self, arguments: dict[str, Any]) -> dict[str, Any] | None:
        cid = str(arguments["customer_id"])
        detail = self._profile(cid)
        if detail is None:
            return None
        stats = self._call_order_stats({"customer_id": cid})
        opps = self._call_opportunity_analyze({"customer_id": cid})
        flags = []
        if detail.get("status") == "inactive":
            flags.append("inactive_customer")
        if stats["order_count"] == 0:
            flags.append("no_orders")
        if opps["open_count"] == 0:
            flags.append("no_open_opportunities")
        return {"customer_id": cid, "flags": flags, "order_stats": stats, "opportunity": opps}

    def _call_report_export(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return {"exported": False, "reason": "export is out of default demo path", "customer_id": arguments.get("customer_id")}

    def _call_admin_reindex(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return {"ok": False, "reason": "admin tool is not executed on the retrieval demo path"}

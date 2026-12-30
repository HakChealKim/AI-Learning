"""Tool Registry for retrieval. Does not execute MCP providers."""

from __future__ import annotations

from crm_tool_retrieval.models import ToolRecord

# Catalog covers customer query/detail, contacts, orders, stats, follow-up,
# opportunities, and analysis. The three week-3 tools remain as aliases in the
# catalog so retrieval can still find them; execution stays behind the provider.


def default_catalog() -> list[ToolRecord]:
    return [
        ToolRecord(
            tool_name="customer.search",
            description="按名称、行业或国家检索客户列表，返回匹配的客户编号。",
            domain="customer",
            capabilities=["customer_query", "search"],
            intent_types=["CUSTOMER_QUERY"],
            search_aliases=["客户查询", "查客户", "找客户", "客户列表", "search customer"],
            required_params=["query_text"],
            dependencies=[],
            permissions=["crm.customer.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="customer.get_detail",
            description="读取单个客户的详情档案，包括行业、国家、状态与备注。",
            domain="customer",
            capabilities=["customer_detail", "profile"],
            intent_types=["CUSTOMER_DETAIL", "CUSTOMER_COMPREHENSIVE"],
            search_aliases=["客户详情", "客户档案", "客户资料", "详细资料"],
            required_params=["customer_id"],
            dependencies=[],
            permissions=["crm.customer.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="customer.get_profile",
            description="读取客户画像摘要，字段与既有 CRM mock 三工具中的档案查询对齐。",
            domain="customer",
            capabilities=["customer_profile", "profile"],
            intent_types=["CUSTOMER_DETAIL"],
            search_aliases=["客户画像", "profile", "get_profile"],
            required_params=["customer_id"],
            dependencies=[],
            permissions=["crm.customer.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="contact.list",
            description="列出指定客户下的联系人、职务与联系方式。",
            domain="contact",
            capabilities=["contact_query"],
            intent_types=["CONTACT_QUERY", "CUSTOMER_COMPREHENSIVE"],
            search_aliases=["联系人", "对接人", "通讯录", "联系方式"],
            required_params=["customer_id"],
            dependencies=["customer.get_detail"],
            permissions=["crm.contact.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="contact.get",
            description="按联系人编号读取一位联系人的详细信息。",
            domain="contact",
            capabilities=["contact_detail"],
            intent_types=["CONTACT_QUERY"],
            search_aliases=["联系人详情", "contact.get"],
            required_params=["contact_id"],
            dependencies=[],
            permissions=["crm.contact.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="order.list",
            description="列出客户在日期窗口内的订单与成交记录。",
            domain="order",
            capabilities=["order_query"],
            intent_types=["ORDER_QUERY", "CUSTOMER_COMPREHENSIVE"],
            search_aliases=["订单查询", "订单列表", "采购记录", "成交记录"],
            required_params=["customer_id"],
            dependencies=["customer.get_detail"],
            permissions=["crm.order.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="order.get",
            description="按订单编号读取一笔订单的金额、状态与日期。",
            domain="order",
            capabilities=["order_detail"],
            intent_types=["ORDER_QUERY"],
            search_aliases=["订单详情", "order.get"],
            required_params=["order_id"],
            dependencies=[],
            permissions=["crm.order.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="order.stats",
            description="汇总客户订单笔数、总额与平均金额。",
            domain="order",
            capabilities=["order_stats"],
            intent_types=["ORDER_STATS", "CUSTOMER_COMPREHENSIVE"],
            search_aliases=["订单统计", "金额汇总", "销售额", "采购总额"],
            required_params=["customer_id"],
            dependencies=["order.list"],
            permissions=["crm.order.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="followup.list",
            description="读取客户的销售跟进、拜访与沟通记录。",
            domain="followup",
            capabilities=["sales_followup"],
            intent_types=["SALES_FOLLOWUP", "CUSTOMER_COMPREHENSIVE"],
            search_aliases=["销售跟进", "跟进记录", "拜访", "沟通记录"],
            required_params=["customer_id"],
            dependencies=["customer.get_detail"],
            permissions=["crm.followup.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="followup.create",
            description="为客户新建一条销售跟进记录。写操作，默认检索只把它放进候选，不自动执行。",
            domain="followup",
            capabilities=["sales_followup_write"],
            intent_types=["SALES_FOLLOWUP"],
            search_aliases=["新建跟进", "创建跟进", "followup.create"],
            required_params=["customer_id", "note"],
            dependencies=["followup.list"],
            permissions=["crm.followup.write"],
            read_only=False,
        ),
        ToolRecord(
            tool_name="opportunity.list",
            description="列出客户商机、阶段、金额与开放或关闭状态。",
            domain="opportunity",
            capabilities=["opportunity_query"],
            intent_types=["OPPORTUNITY_ANALYSIS", "CUSTOMER_COMPREHENSIVE"],
            search_aliases=["商机", "机会列表", "opportunity.list"],
            required_params=["customer_id"],
            dependencies=["customer.get_detail"],
            permissions=["crm.opportunity.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="opportunity.analyze",
            description="分析客户商机漏斗、阶段分布与管道金额。",
            domain="opportunity",
            capabilities=["opportunity_analysis"],
            intent_types=["OPPORTUNITY_ANALYSIS"],
            search_aliases=["商机分析", "漏斗", "管道", "pipeline"],
            required_params=["customer_id"],
            dependencies=["opportunity.list"],
            permissions=["crm.opportunity.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="analysis.customer",
            description="汇总客户详情、联系人、订单统计、跟进与商机，形成综合分析视图。",
            domain="analysis",
            capabilities=["customer_comprehensive"],
            intent_types=["CUSTOMER_COMPREHENSIVE", "MULTI_TOOL"],
            search_aliases=["客户综合分析", "全面摸底", "360", "comprehensive"],
            required_params=["customer_id"],
            dependencies=[
                "customer.get_detail",
                "contact.list",
                "order.stats",
                "followup.list",
                "opportunity.list",
            ],
            permissions=["crm.analysis.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="analysis.risk",
            description="根据客户状态、订单与商机信号给出风险分析，不编造未返回字段。",
            domain="analysis",
            capabilities=["risk_analysis"],
            intent_types=["CUSTOMER_COMPREHENSIVE", "RISK_ANALYSIS"],
            search_aliases=["风险分析", "流失风险", "客户风险"],
            required_params=["customer_id"],
            dependencies=["customer.get_detail", "order.stats", "opportunity.list"],
            permissions=["crm.analysis.read"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="report.export",
            description="导出客户分析报表文件。需要报表导出权限。",
            domain="report",
            capabilities=["report_export"],
            intent_types=["REPORT_EXPORT"],
            search_aliases=["导出报表", "report.export"],
            required_params=["customer_id"],
            dependencies=["analysis.customer"],
            permissions=["crm.report.export"],
            read_only=True,
        ),
        ToolRecord(
            tool_name="admin.reindex",
            description="重建内部检索索引的管理工具，与业务问答无关。",
            domain="admin",
            capabilities=["admin_ops"],
            intent_types=["ADMIN"],
            search_aliases=["重建索引", "admin.reindex"],
            required_params=[],
            dependencies=[],
            permissions=["admin.ops"],
            read_only=False,
        ),
    ]


class ToolRegistry:
    def __init__(self, tools: list[ToolRecord] | None = None) -> None:
        records = tools if tools is not None else default_catalog()
        self._tools = {item.tool_name: item for item in records}

    def list_tools(self) -> list[ToolRecord]:
        return [item.model_copy() for item in self._tools.values()]

    def get(self, tool_name: str) -> ToolRecord:
        try:
            return self._tools[tool_name].model_copy()
        except KeyError as exc:
            raise KeyError(f"unknown tool: {tool_name}") from exc

    def names(self) -> list[str]:
        return list(self._tools)

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, tool_name: object) -> bool:
        return tool_name in self._tools


def build_default_registry() -> ToolRegistry:
    return ToolRegistry()

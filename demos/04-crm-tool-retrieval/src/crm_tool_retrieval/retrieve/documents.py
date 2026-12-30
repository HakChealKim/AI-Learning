"""Tool Document Builder for BM25 and embedding."""

from __future__ import annotations

from crm_tool_retrieval.models import ToolRecord


def build_bm25_document(tool: ToolRecord) -> str:
    parts = [
        tool.tool_name,
        tool.tool_name.replace(".", " "),
        tool.description,
        tool.domain,
        " ".join(tool.capabilities),
        " ".join(tool.intent_types),
        " ".join(tool.search_aliases),
        " ".join(tool.required_params),
        "readonly" if tool.read_only else "write",
    ]
    return " ".join(parts)


def build_embedding_text(tool: ToolRecord) -> str:
    """Embedding uses tool name + description, not the full alias bag."""
    return f"{tool.tool_name}. {tool.description}"

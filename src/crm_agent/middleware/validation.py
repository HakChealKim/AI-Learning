"""Schema validation for tool arguments."""

from __future__ import annotations

from typing import Any, Type

from pydantic import BaseModel, ValidationError

from crm_agent.schemas import ErrorType, ToolError


def validate_tool_args(
    model: Type[BaseModel], args: dict[str, Any]
) -> BaseModel:
    """Validate args against a Pydantic model; raise ToolError on failure."""
    try:
        return model.model_validate(args)
    except ValidationError as exc:
        field = None
        message_parts: list[str] = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ())) or "input"
            if field is None:
                field = loc
            message_parts.append(f"{loc}: {err.get('msg')}")
        raise ToolError(
            ErrorType.VALIDATION_ERROR,
            "; ".join(message_parts) or "Validation failed",
            field=field,
            retryable=False,
        ) from exc

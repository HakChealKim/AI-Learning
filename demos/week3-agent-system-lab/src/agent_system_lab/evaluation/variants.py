"""A/B/C/D runtime switches. A reuses demo02 ReactivePolicy; B/C/D share Week 3 code."""

from __future__ import annotations

from pathlib import Path

from agent_system_lab.models import AgentVariant
from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import InMemorySessionPersistence


VARIANT_FLAGS: dict[AgentVariant, dict[str, bool]] = {
    AgentVariant.B: {
        "enable_planning": False,
        "enable_verifier_gate": False,
        "enable_recovery": False,
    },
    AgentVariant.C: {
        "enable_planning": True,
        "enable_verifier_gate": False,
        "enable_recovery": False,
    },
    AgentVariant.D: {
        "enable_planning": True,
        "enable_verifier_gate": True,
        "enable_recovery": True,
    },
}


def build_week3_runtime(
    variant: AgentVariant,
    *,
    traces_dir: Path | None = None,
    persist_trace: bool = False,
) -> AgentRuntime:
    if variant == AgentVariant.A:
        raise ValueError("variant A uses the demo02 ReactivePolicy loop")
    flags = VARIANT_FLAGS[variant]
    return AgentRuntime(
        SessionManager(InMemorySessionPersistence()),
        persist_trace=persist_trace,
        traces_dir=traces_dir,
        **flags,
    )

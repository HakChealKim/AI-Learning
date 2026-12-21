from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEMO02 = ROOT.parent / "02-crm-multi-tool-eval" / "src"
if str(DEMO02) not in sys.path:
    sys.path.insert(0, str(DEMO02))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from agent_system_lab.runtime import AgentRuntime
from agent_system_lab.session.manager import SessionManager
from agent_system_lab.session.persistence import InMemorySessionPersistence


@pytest.fixture
def memory_runtime(tmp_path: Path) -> AgentRuntime:
    return AgentRuntime(
        SessionManager(InMemorySessionPersistence()),
        persist_trace=True,
        traces_dir=tmp_path / "traces",
    )

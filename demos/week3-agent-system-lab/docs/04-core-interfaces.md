# 核心接口定义

> 以下是编码前的契约，不是已实现代码。  
> 命名用 Python Protocol / Pydantic 风格，便于 Phase 1 落地。  
> Phase 1 必须实现的接口标 `[P1]`；其余标阶段号，本周不写实现。

---

## 1. 公共模型 `[P1]`

```python
class IntentLabel(str, Enum):
    CUSTOMER_PROFILE = "CUSTOMER_PROFILE"
    CUSTOMER_PURCHASE = "CUSTOMER_PURCHASE"
    CUSTOMER_RISK = "CUSTOMER_RISK"
    CUSTOMER_OPPORTUNITY = "CUSTOMER_OPPORTUNITY"
    CUSTOMER_FOLLOWUP = "CUSTOMER_FOLLOWUP"
    CUSTOMER_COMPREHENSIVE = "CUSTOMER_COMPREHENSIVE"
    RAG_SEARCH = "RAG_SEARCH"
    SEO_ANALYSIS = "SEO_ANALYSIS"
    GENERAL_QA = "GENERAL_QA"

class IntentResult(BaseModel):
    intent: IntentLabel
    entities: dict[str, Any]          # 至少可含 customer_id, date_range, opportunity_status
    required_data: list[str]          # 如 ["profile", "orders", "opportunities"]
    requires_tools: bool
    complexity: Literal["low", "medium", "high"]
    inherited_from_session: bool = False
    corrected: bool = False

class ToolErrorCode(str, Enum):
    INVALID_ARGUMENT = "INVALID_ARGUMENT"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"
    TOOL_UNAVAILABLE = "TOOL_UNAVAILABLE"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    EMPTY_RESULT = "EMPTY_RESULT"           # 与查询失败区分
    DATA_CONFLICT = "DATA_CONFLICT"         # Phase 4 才有完整处理
    RATE_LIMIT = "RATE_LIMIT"               # 上周故障包尚未覆盖
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    NOT_FOUND = "NOT_FOUND"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"

class ToolResult(BaseModel):
    success: bool
    tool: str
    data: Any | None
    source: str                 # Phase 1: "crm-mock-v1"
    timestamp: str              # UTC ISO-8601
    record_count: int
    error: ToolErrorPayload | None = None
    evidence_id: str | None = None

class EvidenceItem(BaseModel):
    claim: str
    source_tool: str
    record_ids: list[str]

class AnalysisReport(BaseModel):
    conclusion: str
    evidence: list[EvidenceItem]
    uncertainties: list[str]
    next_actions: list[str]
    confidence: float
    empty_result: bool = False
    query_failed: bool = False
```

`EMPTY_RESULT`：工具成功但 `record_count=0`（例如 CUST-003 无订单）。  
`NOT_FOUND` / 失败：客户不存在或调用失败。二者不得混用。对齐 Day5「空订单 ≠ 查询失败」。

---

## 2. Session `[P1]`

```python
class SessionRecord(BaseModel):
    session_id: str
    user_id: str
    tenant_id: str
    conversation_history: list[SessionMessage]
    current_task: dict[str, Any] | None
    current_plan: dict[str, Any] | None      # P1 保持 None
    session_summary: str | None
    memory_reference: str | None
    last_intent: IntentResult | None
    version: int

class SessionPersistence(Protocol):
    def create(self, record: SessionRecord) -> SessionRecord: ...
    def get(self, *, session_id: str, tenant_id: str) -> SessionRecord | None: ...
    def save(self, record: SessionRecord, *, expected_version: int) -> SessionRecord: ...
    def append_message(self, *, session_id: str, tenant_id: str, message: SessionMessage) -> SessionRecord: ...

class SessionManager:
    def __init__(self, store: SessionPersistence) -> None: ...
    def get_or_create(self, *, session_id: str | None, user_id: str, tenant_id: str) -> SessionRecord: ...
    def restore(self, *, session_id: str, tenant_id: str) -> SessionRecord: ...
    def update_after_turn(self, session: SessionRecord, *, intent: IntentResult, task: dict, report: AnalysisReport | None) -> SessionRecord: ...
```

约束：

- 不依赖任何 LLM SDK
- `save` 使用 `expected_version`；冲突则失败，不静默覆盖
- `get` / `restore` 必须带 `tenant_id`

---

## 3. Intent `[P1]`

```python
class IntentRecognizer(Protocol):
    def recognize(self, *, query: str, session: SessionRecord) -> IntentResult: ...
```

行为：

1. 抽取 `customer_id`（如 `CUST-001`）与日期窗（若出现）
2. 分类到 `IntentLabel`
3. 若本轮缺实体、上轮 `last_intent` 有，则继承并设 `inherited_from_session=True`
4. 若用户明确更正（如“不是 CUST-001，是 CUST-002”），覆盖并设 `corrected=True`
5. `RAG_SEARCH` / `SEO_ANALYSIS`：允许识别，Runtime 返回 `NOT_IMPLEMENTED`，不调不存在的工具
6. 默认实现：规则识别器。`LlmIntentRecognizer` 仅在确认接入 LLM 后启用

输出必须能 `model_dump()` 成规格要求的 JSON 字段：`intent, entities, required_data, requires_tools, complexity`。

---

## 4. LLM Provider `[P1 抽象，默认可不接]`

```python
class LLMProvider(Protocol):
    def complete(self, *, messages: list[dict], schema: dict | None = None) -> str: ...
    @property
    def model_id(self) -> str: ...
    @property
    def provider_id(self) -> str: ...
```

禁止在 Session / Executor / Registry 里 import 具体厂商 SDK。  
无 key 时不得把 stand-in 输出写成真实模型评测。

---

## 5. MCP Tool Registry `[P1]`

```python
class RetryPolicy(BaseModel):
    max_retries: int
    retryable_errors: list[ToolErrorCode]

class ToolSpec(BaseModel):
    tool_name: str
    server_id: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    permission: str
    tenant_scope: str
    timeout_ms: int
    retry_policy: RetryPolicy
    idempotency: Literal["read_only", "idempotent", "non_idempotent"]
    risk_level: Literal["low", "medium", "high"]

class ToolRegistry(Protocol):
    def list_tools(self, *, tenant_id: str) -> list[ToolSpec]: ...
    def get(self, *, tool_name: str, tenant_id: str) -> ToolSpec: ...
    def register_server(self, server_id: str, tools: list[ToolSpec]) -> None: ...
```

Phase 1：

- 仅 `crm-mock-v1`
- 工具名保持上周：`customer.get_profile`、`order.list`、`opportunity.list`
- `input_schema` 来自上周 Pydantic JSON schema
- 未注册工具：`get` 失败，Executor 不得猜测

`register_server` 为多 MCP 预留；Phase 1 测试可调用一次完成本地三工具注册。

---

## 6. Tool Selector `[P1 最小规则版]`

```python
class ToolSelector(Protocol):
    def select(self, *, intent: IntentResult, spec: ToolSpec | None, available: list[ToolSpec], state: dict) -> str | None: ...
```

Phase 1 规则（可测）：

| intent | 调用顺序 |
|--------|----------|
| CUSTOMER_PROFILE | profile |
| CUSTOMER_PURCHASE | profile → orders（inactive 则 profile 后停） |
| CUSTOMER_OPPORTUNITY | profile → opportunities |
| CUSTOMER_COMPREHENSIVE | profile → orders → opportunities |
| CUSTOMER_RISK / FOLLOWUP | 同综合；缺数据写入 uncertainties |
| GENERAL_QA | 无工具或仅 profile（若有 customer_id） |
| RAG_SEARCH / SEO_ANALYSIS | 不选工具 |

这是 **选择器**，不是 Planning Tree。不做 branch/prune。

---

## 7. Tool Executor `[P1]`

```python
class ToolExecutor(Protocol):
    def execute(
        self,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        tenant_id: str,
        trace: TraceRecorder,
        idempotency_key: str | None = None,
    ) -> ToolResult: ...
```

执行顺序：

1. Registry 取 `ToolSpec`；校验租户与 permission 元数据
2. 按 `input_schema` / 上周 Pydantic 模型校验参数 → 失败 `INVALID_ARGUMENT`，不重试
3. 调用 Adapter（内部可走 `crm_eval` `ToolRuntime`）
4. 仅当错误属于 `retry_policy.retryable_errors` 时有限重试
5. `read_only` 工具允许重试；未来 `non_idempotent` 写操作必须带 `idempotency_key`，且默认不自动重试
6. 写 Trace：`TOOL_CALL` / `VALIDATION` / `TOOL_RESULT` / `RETRY`
7. 返回统一 `ToolResult`

Adapter：

```python
class McpAdapter(Protocol):
    def invoke(self, *, tool_name: str, arguments: dict[str, Any], timeout_ms: int) -> Any: ...
```

Phase 1 Adapter 包装上周 mock，不启真实 MCP 进程。

---

## 8. Trace `[P1]`

```python
class TraceRecorder(Protocol):
    def start(self, *, session_id: str, tenant_id: str, task_id: str, policy_version: str) -> str: ...
    def emit(self, event: TraceEvent) -> None: ...
    def finish(self, *, status: str, termination_reason: str) -> None: ...
    def export_jsonl(self, path: Path) -> Path: ...
```

JSONL 行至少覆盖 Day4 字段：

`trace_id, task_id, turn_index, policy_version, state, action, tool_name, arguments, observation, reward, termination_reason`

Phase 1 `reward` 可固定 `0.0` 并在文档标明“未启用 Day4 奖励计算”，避免伪造分项奖励。若直接调用 Day4 `reward.py`，必须在 Trace 元数据写明 `reward_source=day4`。推荐 Phase 1 **不算 reward**，只保留字段。

---

## 9. Runtime / Demo `[P1]`

```python
class AgentRuntime:
    def handle(self, req: UserTurnRequest) -> UserTurnResponse: ...

class UserTurnRequest(BaseModel):
    session_id: str | None
    user_id: str
    tenant_id: str
    query: str

class UserTurnResponse(BaseModel):
    session_id: str
    trace_id: str
    intent: IntentResult
    report: AnalysisReport | None
    error: ToolErrorPayload | None
```

CLI：

```text
python -m agent_system_lab demo --customer CUST-001 --query "综合分析该客户的档案、订单和商机"
```

（模块名编码时再定，上式仅为契约示意。）

---

## 10. 后续接口（不在 Phase 1 实现）

### Task Planner / Planning Tree `[P2]`

```python
class TaskPlanner(Protocol):
    def plan(self, intent: IntentResult, session: SessionRecord) -> Plan: ...
    def adjust(self, plan: Plan, observation: Observation) -> Plan: ...

class PlanningTree(Protocol):
    def branch(self, plan_id: str, children: list[PlanNode]) -> None: ...
    def prune(self, plan_id: str, reason: str) -> None: ...
    def resume(self, plan_id: str) -> PlanNode: ...
    def complete(self, plan_id: str, result: Any) -> None: ...
    def replan(self, plan_id: str, reason: str) -> Plan: ...
```

状态写入只经过 Tree 服务的状态机。

### Observation / Context / Memory `[P3]`

```python
class ObservationProcessor(Protocol):
    def process(self, raw: ToolResult) -> Observation: ...  # 保留 evidence 引用

class ContextManager(Protocol):
    def build(self, session: SessionRecord, task: TaskContext, budget: TokenBudget) -> ContextBundle: ...
```

### Verifier / Recovery `[P4]`

```python
class SelfVerifier(Protocol):
    def verify(self, report: AnalysisReport, raw_results: list[ToolResult]) -> VerificationResult: ...

class FailureRecovery(Protocol):
    def decide(self, error: ToolErrorCode, context: RecoveryContext) -> RecoveryAction: ...
```

Verifier 优先复用 Day5 规则：无 `record_ids` 的数量结论失败；冲突降置信。

### Evaluation `[P5]`

```python
class EvalHarness(Protocol):
    def run(self, *, dataset_version: str, agent_variant: Literal["A","B","C","D"], repeats: int) -> EvalRun: ...
```

数据集默认复用 demo02 `2026-03-14.agentbench.v1`，不新建平行 30 题。  
指标字段按规格列出，实现前不填数。

---

## 11. HTTP API（可选，非 Phase 1 必达）

若确认要 FastAPI，建议最小路由：

| 方法 | 路径 | 作用 |
|------|------|------|
| POST | `/v1/sessions` | 创建会话 |
| GET | `/v1/sessions/{session_id}` | 恢复（需 tenant 头） |
| POST | `/v1/sessions/{session_id}/turns` | 提交一句 query |
| GET | `/v1/traces/{trace_id}` | 读 Trace |

状态变更请求若带 `Sec-Fetch-Site` 且值不是 `same-origin` 或 `none`，应拒绝。不在浏览器侧做“权限判断”。

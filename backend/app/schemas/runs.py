"""Pydantic models for validated run-store documents.

Null fields that the store always writes stay in the response. A derived
mean is included only when the store computed one.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: Literal["agenteval-observatory"]


class ErrorResponse(BaseModel):
    error: str
    message: str


class RunSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    created_at: str
    status: Literal["completed", "partial", "failed"]
    dataset_id: str
    case_count: int
    sealed_cases: int
    schema_version: Literal["agenteval-run-v1"]


class RunListResponse(BaseModel):
    runs: list[RunSummary]


class FailureRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase: Literal["agent", "stage1_capture", "judge", "persist"]
    case_ordinal: int | None
    error_type: str
    error_message: str


class RunnerRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entrypoint: str
    remaining_only: bool


class DatasetRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    version: str | None
    case_count: int
    dataset_v1_used: bool
    reference_date: str | None


class AgentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    temperature: float


class FormatterRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    response_format: str


class JudgeRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    temperature: float
    max_tokens: int
    timeout_seconds: float
    max_retries: int


class PromptRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: None
    sha256: str


class ProfileRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Literal["quick", "standard", "full"]
    selected_record_ids: list[str]
    expected_count: int
    completed_count: int


class MetricConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    threshold: float
    evaluation_params: list[str] | None = None
    evaluation_steps: list[str] | None = None

    @model_serializer(mode="wrap")
    def _omit_absent_options(self, serializer):
        data = serializer(self)
        for field in ("evaluation_params", "evaluation_steps"):
            if field not in self.model_fields_set:
                data.pop(field, None)
        return data


class ConfigurationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    use_cache: bool
    write_cache: bool
    run_async: bool
    inspect_after_run: bool
    metrics: list[MetricConfig]


class TimingRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    started_at: str
    finished_at: str
    agent_seconds: float | None
    judge_seconds: float | None
    total_seconds: float | None


class Stage1Header(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["attached", "rejected", "not_applicable"]
    source_sha256: str | None
    attached_ordinals: list[int]
    reason: str | None
    tool_alignment: Literal["matched", "differ"] | None


class MetricVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    threshold: float
    success: bool | None
    score: float | None
    reason: str | None
    evaluation_model: str | None
    error: str | None


class NamedArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    arguments: dict[str, Any]


class ToolEvidence(BaseModel):
    """Tool evidence, including the store's optional truncation fields."""

    model_config = ConfigDict(extra="allow")

    order: int
    name: str | None
    tool_call_id: str | None
    arguments: dict[str, Any] | None
    content: Any = None
    status: str | None
    outcome: str
    result_name: str | None
    result_observed: bool
    matched: bool


class LlmSpan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    model: str
    provider: str
    status: str
    start_time: str
    end_time: str
    input_token_count: int | None
    output_token_count: int | None


class ToolSpan(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    status: str
    start_time: str
    end_time: str
    arguments: dict[str, Any] | str | None
    content: Any = None


class Stage1Trace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    uuid: str
    status: str
    start_time: str
    end_time: str
    llm_spans: list[LlmSpan]
    tool_spans: list[ToolSpan]


class CaseError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error_type: str
    error_message: str


class CaseRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ordinal: int
    record_id: str | None
    case_status: Literal[
        "not_run",
        "agent_failed",
        "agent_completed",
        "judge_failed",
        "completed",
    ]
    input: str
    expected_output: str
    expected_tools: list[NamedArguments]
    thread_id: str | None
    answer: str | None
    conversation: bool | None
    error: CaseError | None
    tool_evidence: list[ToolEvidence] | None
    stage2_tools_called: list[NamedArguments] | None
    stage1_metrics: list[MetricVerdict]
    stage2_metrics: list[MetricVerdict]
    stage1_trace: Stage1Trace | None


class AggregateRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    threshold: float
    scores: list[float | None]
    passes: int
    fails: int
    errors: int
    not_scored: int
    derived_mean: float | None = Field(default=None)

    @model_serializer(mode="wrap")
    def _omit_absent_mean(self, serializer):
        data = serializer(self)
        if "derived_mean" not in self.model_fields_set:
            data.pop("derived_mean", None)
        return data


class Aggregates(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage1: list[AggregateRow]
    stage2: list[AggregateRow]


class RunRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agenteval-run-v1"]
    run_id: str
    created_at: str
    status: Literal["completed", "partial", "failed"]
    failure: FailureRecord | None
    runner: RunnerRecord
    agent_clock_date: str
    dataset: DatasetRecord
    agent: AgentRecord
    answer_formatter: FormatterRecord
    judge: JudgeRecord
    prompt: PromptRecord
    configuration: ConfigurationRecord
    timing: TimingRecord
    stage1: Stage1Header
    cases: list[CaseRecord]
    aggregates: Aggregates
    profile: ProfileRecord | None = None

    @model_serializer(mode="wrap")
    def _omit_absent_profile(self, serializer):
        data = serializer(self)
        if "profile" not in self.model_fields_set:
            data.pop("profile", None)
        return data


class CaseResponse(BaseModel):
    run_id: str
    case: CaseRecord

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    filename: str = Field(min_length=1, max_length=255)
    question: str = Field(min_length=1, max_length=1000)
    session_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,64}$")


class Step(BaseModel):
    tool: str
    code: str | None = None
    success: bool
    output: str
    charts_created: int = 0


class AskResponse(BaseModel):
    request_id: str
    session_id: str
    history_turns_used: int = 0
    answer: str
    steps: list[Step]
    charts: list[str]
    wrapped_up: bool = False
    seconds: float


class UploadResponse(BaseModel):
    filename: str
    rows: int
    columns: int
    column_names: list[str]


class ColumnInfo(BaseModel):
    name: str
    dtype: str
    null_count: int
    unique_count: int


class SchemaResponse(BaseModel):
    rows: int
    columns_count: int
    columns: list[ColumnInfo]
    sample_rows: list[dict[str, Any]]
    numeric_stats: dict[str, dict[str, float | None]]
from typing import Any, Protocol
from pydantic import BaseModel, Field

class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str,Any]=Field(default_factory=dict)

class ProviderResult(BaseModel):
    text: str|None=None
    tool_calls: list[ToolCall]=Field(default_factory=list)
    input_tokens: int=0
    output_tokens: int=0
    provider: str

class ProviderMessage(BaseModel):
    role: str
    content: Any
    tool_call_id: str|None=None

class AIProvider(Protocol):
    async def complete(self, messages: list[ProviderMessage], tools: list[dict[str,Any]]) -> ProviderResult: ...

class ToolArguments(BaseModel):
    """Base for strict tool input schemas; unknown keys are rejected."""
    model_config={"extra":"forbid"}

class AriaAnswer(BaseModel):
    response: str
    grounded_results: list[dict[str,Any]]=Field(default_factory=list)
    provider: str
    input_tokens: int
    output_tokens: int

from pydantic import BaseModel, Field

class ProviderConfig(BaseModel):
    provider: str
    model: str
    enabled: bool=False
    timeout_seconds: float=Field(default=15,gt=0,le=120)
    max_tool_calls: int=Field(default=4,ge=0,le=12)
    max_requests_per_minute: int=Field(default=20,ge=1,le=1000)
    external_financial_data_allowed: bool=False

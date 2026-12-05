import asyncio
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
import logging
from typing import Any, Callable, Type

from .contracts import AIProvider, AriaAnswer, ProviderMessage, ProviderResult, ToolArguments
from .prompts import initial_messages, PROMPT_VERSION
from .config import ProviderConfig

logger=logging.getLogger("finora.aria")

@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    arguments_model: Type[ToolArguments]
    handler: Callable[[str,ToolArguments],dict[str,Any]]

class FinancialToolRegistry:
    """Only explicitly registered services are callable; handlers receive principal scope."""
    def __init__(self):self._tools={}
    def register(self,tool:ToolDefinition):
        if not tool.name or tool.name in self._tools:raise ValueError("tool name must be unique and non-empty")
        self._tools[tool.name]=tool
    def schemas(self):
        return [{"name":t.name,"description":t.description,"parameters":t.arguments_model.model_json_schema()} for t in self._tools.values()]
    def execute(self,name:str,arguments:dict[str,Any],*,principal_id:str)->dict[str,Any]:
        if not principal_id:raise PermissionError("Authenticated principal is required for financial tools")
        if name not in self._tools:raise PermissionError("Tool is not in the allow-list")
        tool=self._tools[name];validated=tool.arguments_model.model_validate(arguments)
        result=tool.handler(principal_id,validated)
        if not isinstance(result,dict):raise TypeError("Financial tools must return a structured object")
        return result

class SlidingWindowLimiter:
    """Process-local limiter. Production should use a shared store and authenticated IDs."""
    def __init__(self,limit:int=20,window_seconds:int=60):self.limit=limit;self.window=window_seconds;self.requests=defaultdict(deque)
    def check(self,key:str,now:float):
        q=self.requests[key]
        while q and now-q[0]>=self.window:q.popleft()
        if len(q)>=self.limit:raise RuntimeError("ARIA request rate limit exceeded")
        q.append(now)

class ProviderRouter:
    """Try configured provider adapters in order; an empty list sends no data."""
    def __init__(self,providers:list[AIProvider],config:ProviderConfig):self.providers=providers;self.config=config;self.timeout=config.timeout_seconds
    @property
    def max_wait_seconds(self):return self.timeout*max(1,len(self.providers))
    async def complete(self,messages:list[ProviderMessage],tools:list[dict[str,Any]],*,external_data_consent:bool=False)->ProviderResult:
        if not self.config.enabled:raise RuntimeError("ARIA provider is disabled")
        if not self.config.external_financial_data_allowed or not external_data_consent:raise PermissionError("External financial-data processing requires configuration and explicit user consent")
        if not self.providers:raise RuntimeError("No ARIA providers are configured")
        last_error=None
        for provider in self.providers:
            try:return await asyncio.wait_for(provider.complete(messages,tools),timeout=self.timeout)
            except Exception as exc:
                # Do not log prompt, arguments, transaction details, or provider error bodies.
                logger.warning("aria_provider_failed",extra={"provider":type(provider).__name__,"error_type":type(exc).__name__})
                last_error=exc
        raise RuntimeError("No configured ARIA provider completed the request") from last_error

class AriaOrchestrator:
    def __init__(self,registry:FinancialToolRegistry,*,timeout_seconds:float=15,max_tool_calls:int=4,limiter:SlidingWindowLimiter|None=None):
        self.registry=registry;self.timeout=timeout_seconds;self.max_tool_calls=max_tool_calls;self.limiter=limiter or SlidingWindowLimiter()
    async def answer(self,prompt:str,*,principal_id:str,provider:AIProvider,external_data_consent:bool=False)->AriaAnswer:
        if not principal_id:raise PermissionError("Authenticated principal is required")
        if not prompt.strip():raise ValueError("A user question is required")
        if not external_data_consent:raise PermissionError("External financial-data processing requires explicit user consent")
        self.limiter.check(principal_id,datetime.now(timezone.utc).timestamp())
        messages=initial_messages(prompt)
        grounded=[];input_tokens=output_tokens=0;provider_name="unknown";tool_calls_used=0
        for _ in range(self.max_tool_calls+1):
            if isinstance(provider,ProviderRouter):
                pending=provider.complete(messages,self.registry.schemas(),external_data_consent=external_data_consent)
            else:
                pending=provider.complete(messages,self.registry.schemas())
            result=await asyncio.wait_for(pending,timeout=getattr(provider,"max_wait_seconds",self.timeout))
            provider_name=result.provider;input_tokens+=result.input_tokens;output_tokens+=result.output_tokens
            if result.text:
                logger.info("aria_response_completed",extra={"provider":provider_name,"input_tokens":input_tokens,"output_tokens":output_tokens,"tool_calls":tool_calls_used,"prompt_version":PROMPT_VERSION})
                return AriaAnswer(response=result.text,grounded_results=grounded,provider=provider_name,input_tokens=input_tokens,output_tokens=output_tokens)
            if not result.tool_calls:raise ValueError("Provider returned neither text nor a tool call")
            for call in result.tool_calls:
                tool_calls_used+=1
                if tool_calls_used>self.max_tool_calls:raise RuntimeError("ARIA exceeded the maximum number of tool calls")
                structured=self.registry.execute(call.name,call.arguments,principal_id=principal_id)
                grounded.append({"tool":call.name,"result":structured})
                # Structured tool output remains data in a tool message; it is never
                # promoted to a system/developer instruction.
                messages.append(ProviderMessage(role="tool",tool_call_id=call.id,content=structured))
        raise RuntimeError("ARIA exceeded the maximum number of tool calls")

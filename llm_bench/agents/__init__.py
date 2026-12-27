"""Agent programs that can do a benchmark task."""

from llm_bench.agents.base import Agent
from llm_bench.agents.builtin import BuiltinAgent
from llm_bench.agents.codex import CodexAgent
from llm_bench.agents.graff import GraffAgent
from llm_bench.models import AgentDef

KINDS = {"builtin": BuiltinAgent, "codex": CodexAgent, "graff": GraffAgent}


def uses_token_and_reply_limits(kind: str) -> bool:
    """Return whether this kind of agent honors token and reply limits."""
    return getattr(KINDS[kind], "uses_token_and_reply_limits", False)


def get_agent(definition: AgentDef) -> Agent:
    """Build the agent of a definition."""
    return KINDS[definition.kind](definition)

"""Agent programs that can do a benchmark task."""

from llm_bench.agents.base import Agent
from llm_bench.agents.builtin import BuiltinAgent
from llm_bench.agents.codex import CodexAgent
from llm_bench.agents.oneshot import OneshotAgent
from llm_bench.models import AgentDef

KINDS = {"builtin": BuiltinAgent, "codex": CodexAgent, "oneshot": OneshotAgent}


def get_agent(definition: AgentDef) -> Agent:
    """Build the agent of a definition."""
    return KINDS[definition.kind](definition)

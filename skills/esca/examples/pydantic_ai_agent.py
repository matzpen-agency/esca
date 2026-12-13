"""
A pydantic-ai agent that works with large data through esca-mcp, with the Esca skill.

    esca-mcp --transport streamable-http --port 7020 --scope user:alice   # one caller's data
    python skills/esca/examples/pydantic_ai_agent.py "How many open orders over 500 are in esca://<id>?"

The skill comes in two sizes:
- "condensed": the short rules esca-mcp sends at initialize (include_instructions=True).
  Resent with every model request, so it is cheap enough to always use.
- "full": SKILL.md plus the tool and error references, as agent instructions. Costs more
  tokens per request.
skills/esca/evals/run.py compares both against no skill.
"""
import asyncio
import re
import sys
from pathlib import Path
from typing import Literal

from pydantic_ai import Agent
from pydantic_ai.mcp import MCPToolset

SKILL_DIR = Path(__file__).resolve().parents[1]
FULL_SKILL_FILES = ("SKILL.md", "references/TOOLS.md", "references/ERRORS.md", "references/PATHS-AND-REFS.md")


def full_skill() -> str:
    """The full skill as plain instructions (frontmatter removed, references inlined)."""
    texts = []
    for name in FULL_SKILL_FILES:
        text = (SKILL_DIR / name).read_text()
        texts.append(re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S).strip())
    return "\n\n".join(texts)


def esca_agent(model, esca_mcp_url: str, skill: Literal["none", "condensed", "full"] = "condensed", output_type=str, **agent_kwargs) -> Agent:
    toolset = MCPToolset(esca_mcp_url, include_instructions=skill == "condensed", tool_error_behavior="retry", read_timeout=600)
    instructions = [agent_kwargs.pop("instructions", None), full_skill() if skill == "full" else None]
    return Agent(model, toolsets=[toolset], output_type=output_type, instructions=[i for i in instructions if i] or None, **agent_kwargs)


async def main() -> None:
    agent = esca_agent("openai:gpt-4.1", "http://127.0.0.1:7020/mcp")
    async with agent:
        print((await agent.run(sys.argv[1])).output)


if __name__ == "__main__":
    asyncio.run(main())

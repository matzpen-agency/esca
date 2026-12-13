"""
Condensed operating instructions from the Esca agent skill (skills/esca), for agents
that cannot load the full skill: pass them as a system prompt or MCP server
instructions. They are resent with every model request, so they are kept short.

    from esca_sdk.skill import instructions
    agent = Agent(..., instructions=instructions("tools"))

Profiles:
- "direct": the agent is connected to esca-mcp and saves/loads data itself.
- "tools":  the agent's tools return Esca handles and accept esca:// refs (e.g. the
            Jarvis MCP gateway, which sends exactly this text at initialize).

skills/esca/condensed/<profile>.md must stay identical (tests/esca_sdk/test_skill.py).
"""
from typing import Literal

_COMMON_RULES = """\
1. The preview is partial. Never derive counts, totals, maxima, "all" or "none" from it: use esca_query (SQL over table `data`).
2. Unfamiliar data: esca_describe first, then esca_query. esca_search finds text or values; esca_peek reads a few items.
"""

DIRECT = """\
Keep large data in Esca instead of your context. esca_save stores a payload and returns its ref (esca://<id>).
""" + _COMMON_RULES + """\
3. Save any result you will need again that is larger than ~2,000 tokens, and work with its ref. Hand refs, not data, to sub-agents.
4. Need another shape? esca_transform (JMESPath) or esca_query with materialize=true returns a new ref. Data never changes in place.
5. JSONPath filters apply per element: $.orders[?(@.total > 100)].id.
6. Errors are typed esca_error codes. PATH_NO_MATCH/INVALID_PATH: fix the path (see esca_describe). REF_EXPIRED: produce the data again. RESULT_TOO_LARGE: ask for less (narrower path, LIMIT, smaller pages). Never repeat an identical failing call.
"""

TOOLS = """\
Large tool results arrive as an esca_handle instead of data: its "ref" (esca://<id>) points to the full data.
""" + _COMMON_RULES + """\
3. To give stored data to another tool, pass the ref as the argument, not copied values: esca://<id> or esca://<id>#$.orders[*].id.
4. Need another shape? esca_transform (JMESPath) or esca_query with materialize=true returns a new ref. Data never changes in place.
5. JSONPath filters apply per element: $.orders[?(@.total > 100)].id.
6. Errors are typed esca_error codes. PATH_NO_MATCH/INVALID_PATH: fix the path (see esca_describe). REF_EXPIRED: call the producing tool again. RESOLVED_TOO_LARGE: send less per call. RESOLVED_SCHEMA_MISMATCH: reshape with esca_transform. Never repeat an identical failing call.
"""

PROFILES = {"direct": DIRECT, "tools": TOOLS}


def instructions(profile: Literal["direct", "tools"]) -> str:
    """The condensed Esca operating instructions for an agent profile."""
    return PROFILES[profile]

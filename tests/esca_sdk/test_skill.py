"""The Esca agent skill stays consistent with what ships: texts, tool names, and limits."""
import re
from pathlib import Path

import pytest

from esca_sdk.skill import PROFILES, instructions

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "esca"
JARVIS_INSTRUCTIONS = Path(__file__).resolve().parents[3] / "jarvis-registry" / "src" / "gateway" / "esca" / "instructions.py"


@pytest.mark.parametrize("profile", PROFILES)
def test_condensed_files_match_the_sdk(profile):
    assert (SKILL_DIR / "condensed" / f"{profile}.md").read_text() == instructions(profile)


@pytest.mark.parametrize("profile", PROFILES)
def test_condensed_profiles_are_short(profile):
    # Resent with every model request; ~4 characters per token for English.
    assert len(instructions(profile)) < 1_400


def test_skill_frontmatter_triggers_on_esca_terms():
    head = (SKILL_DIR / "SKILL.md").read_text().split("---")[1]
    assert re.search(r"^name: esca$", head, re.M)
    for term in ("esca_handle", "esca://", "esca_query", "context"):
        assert term in head


def test_references_linked_from_skill_exist():
    skill = (SKILL_DIR / "SKILL.md").read_text()
    for link in re.findall(r"\]\(((?:references|condensed|examples)/[^)]*)\)", skill):
        assert (SKILL_DIR / link).exists(), link


def test_jarvis_gateway_sends_the_tools_profile():
    if not JARVIS_INSTRUCTIONS.exists():
        pytest.skip("jarvis-registry is not checked out next to esca")
    namespace: dict = {}
    exec(JARVIS_INSTRUCTIONS.read_text(), namespace)
    assert namespace["ESCA_INSTRUCTIONS"] == instructions("tools")

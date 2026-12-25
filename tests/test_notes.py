import sys
from pathlib import Path

import anyio
import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from mcp_notes import server

SAMPLES = Path(__file__).resolve().parent.parent / "notes"


@pytest.fixture
def notes(tmp_path, monkeypatch):
    for f in SAMPLES.glob("*.md"):
        (tmp_path / f.name).write_text(f.read_text())
    monkeypatch.setenv("NOTES_DIR", str(tmp_path))
    return tmp_path


def test_list_notes_has_tags(notes):
    found = {n["name"]: n["tags"] for n in server.list_notes()}
    assert found["pasta-sauce"] == ["food"]
    assert found["linux-commands"] == ["tech", "cheatsheet"]


def test_search_ranks_and_snips(notes):
    hits = server.search_notes("tomatoes simmer", limit=3)
    assert hits[0]["name"] == "pasta-sauce"
    assert "tomatoes" in hits[0]["snippet"]
    assert server.search_notes("zzzzz") == []


def test_read_note(notes):
    assert "grep -rn" in server.read_note("linux-commands")
    assert "grep -rn" in server.read_note("linux-commands.md")
    with pytest.raises(ValueError):
        server.read_note("missing")


def test_add_note_and_no_overwrite(notes):
    server.add_note("Bike Ideas", "Fix the brakes", "bikes, todo")
    assert (notes / "bike-ideas.md").exists()
    assert {"name": "bike-ideas", "tags": ["bikes", "todo"]} in server.list_notes()
    with pytest.raises(ValueError):
        server.add_note("Bike Ideas", "second try")
    assert "Fix the brakes" in server.read_note("bike-ideas")


def test_path_traversal(notes):
    outside = notes.parent / "evil.md"
    server.add_note("../evil", "x")
    assert not outside.exists()
    assert (notes / "evil.md").exists()
    with pytest.raises(ValueError):
        server.read_note("../../etc/passwd")
    with pytest.raises(ValueError):
        server.read_note("/etc/passwd")
    with pytest.raises(ValueError):
        server.append_to_note("../../outside", "x")
    with pytest.raises(ValueError):
        server.add_note("../../", "x")


def test_append(notes):
    server.append_to_note("pasta-sauce", "Add chilli.")
    assert server.read_note("pasta-sauce").rstrip().endswith("Add chilli.")
    with pytest.raises(ValueError):
        server.append_to_note("nope", "x")


def test_resource_and_prompt(notes):
    assert "olive oil" in server.note_resource("pasta-sauce")
    assert "pasta-sauce" in server.summarise_note("pasta-sauce")


def test_over_stdio(notes):
    async def run():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "mcp_notes"],
            env={"NOTES_DIR": str(notes), "PATH": ""},
            cwd=str(SAMPLES.parent),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {t.name for t in (await session.list_tools()).tools}
                assert {"list_notes", "search_notes", "read_note", "add_note", "append_to_note"} <= tools
                res = await session.call_tool("search_notes", {"query": "disk space"})
                assert "linux-commands" in res.content[0].text
                res = await session.call_tool("add_note", {"title": "Over Stdio", "body": "hi"})
                assert not res.isError
                res = await session.call_tool("read_note", {"name": "../x"})
                assert res.isError
                prompts = {p.name for p in (await session.list_prompts()).prompts}
                assert "summarise_note" in prompts
        assert (notes / "over-stdio.md").exists()

    anyio.run(run)

import os
import re
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("notes")


def notes_dir():
    # Read the env var on every call so tests can point it somewhere else.
    return Path(os.environ.get("NOTES_DIR", "./notes")).resolve()


def clean_name(title):
    # Keep letters, digits, dash and underscore only. No dots or slashes,
    # so a title like "../../etc/passwd" cannot leave the notes folder.
    name = re.sub(r"[^A-Za-z0-9_-]+", "-", title).strip("-").lower()
    if not name:
        raise ValueError("Title has no usable characters")
    return name[:80]


def note_path(name):
    name = name[:-3] if name.endswith(".md") else name
    path = (notes_dir() / (clean_name(name) + ".md"))
    if not path.exists():
        raise ValueError(f"No note called {name!r}")
    return path


def split_frontmatter(text):
    """Return (tags, body). Frontmatter is optional: a block of key: value lines between ---."""
    tags = []
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            for line in text[4:end].splitlines():
                if line.lower().startswith("tags:"):
                    tags = [t.strip() for t in line[5:].split(",") if t.strip()]
            body = text[end + 4:].lstrip("\n")
            return tags, body
    return tags, text


def all_notes():
    folder = notes_dir()
    if not folder.is_dir():
        return []
    return sorted(folder.glob("*.md"))


@mcp.tool()
def list_notes() -> list[dict]:
    """List all notes with their tags."""
    result = []
    for path in all_notes():
        tags, _ = split_frontmatter(path.read_text(encoding="utf-8"))
        result.append({"name": path.stem, "tags": tags})
    return result


@mcp.tool()
def search_notes(query: str, limit: int = 5) -> list[dict]:
    """Search notes by words. Returns ranked matches with a short snippet."""
    words = [w for w in re.findall(r"\w+", query.lower()) if w]
    if not words:
        return []
    hits = []
    for path in all_notes():
        tags, body = split_frontmatter(path.read_text(encoding="utf-8"))
        text = body.lower()
        # Title and tag matches count more than body matches.
        score = sum(text.count(w) + 5 * (w in path.stem.lower()) + 3 * (w in " ".join(tags).lower())
                    for w in words)
        if score == 0:
            continue
        first = min((text.find(w) for w in words if w in text), default=0)
        start = max(0, first - 40)
        snippet = " ".join(body[start:start + 120].split())
        hits.append({"name": path.stem, "score": score, "snippet": snippet})
    hits.sort(key=lambda h: (-h["score"], h["name"]))
    return hits[:max(limit, 0)]


@mcp.tool()
def read_note(name: str) -> str:
    """Return the full text of a note."""
    return note_path(name).read_text(encoding="utf-8")


@mcp.tool()
def add_note(title: str, body: str, tags: str = "") -> str:
    """Create a new note. Refuses to overwrite an existing one."""
    folder = notes_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (clean_name(title) + ".md")
    if path.exists():
        raise ValueError(f"A note called {path.stem!r} already exists")
    header = f"---\ntags: {tags}\n---\n" if tags.strip() else ""
    path.write_text(f"{header}# {title}\n\n{body}\n", encoding="utf-8")
    return f"Created {path.stem}"


@mcp.tool()
def append_to_note(name: str, text: str) -> str:
    """Add text to the end of an existing note."""
    path = note_path(name)
    with path.open("a", encoding="utf-8") as f:
        f.write("\n" + text.rstrip() + "\n")
    return f"Appended to {path.stem}"


@mcp.resource("notes://{name}")
def note_resource(name: str) -> str:
    """A note as a resource."""
    return read_note(name)


@mcp.prompt()
def summarise_note(name: str) -> str:
    """Ask the assistant to summarise a note."""
    return f"Read the note '{name}' with the read_note tool and summarise it in three bullet points."

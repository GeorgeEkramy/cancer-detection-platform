import re
from pathlib import Path

WIKI = Path(__file__).parents[2] / "wiki"


def anchors(page: Path) -> set[str]:
    """GitHub's anchor for each heading: lower case, punctuation dropped, spaces to hyphens."""
    headings = re.findall(r"^#+ (.+)$", page.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in headings}


def test_every_link_between_wiki_pages_leads_somewhere():
    for page in WIKI.glob("*.md"):
        for name, anchor in re.findall(
            r"\]\(([A-Za-z0-9_-]+\.md)(?:#([^)]+))?\)", page.read_text(encoding="utf-8")
        ):
            assert (WIKI / name).exists(), f"{page.name} links to {name}"
            assert not anchor or anchor in anchors(WIKI / name), f"{page.name} links to {name}#{anchor}"

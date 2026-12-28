import re
from itertools import pairwise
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


def test_the_sidebar_lists_every_page_and_each_leads_to_the_next():
    sidebar = (WIKI / "_Sidebar.md").read_text(encoding="utf-8")
    order = re.findall(r"\]\(([A-Za-z0-9_-]+\.md)\)", sidebar)
    assert sorted(order) == sorted(page.name for page in WIKI.glob("[!_]*.md"))
    for name, following in pairwise(order):
        last = (WIKI / name).read_text(encoding="utf-8").rstrip().splitlines()[-1]
        assert last.startswith("Next: ") and last.endswith(f"({following})"), name

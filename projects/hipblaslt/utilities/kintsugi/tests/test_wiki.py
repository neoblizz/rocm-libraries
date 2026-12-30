# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""Check every page of the wiki against the wiki's own rules in ``AGENTS.md``.

The rules are the page format, a row in the index and links that resolve.
``test_zero_shot_docs.py`` checks the zero-shot pages against the code, ``test_readme.py`` the
names the pages use and ``test_cli.py`` their command lines.
"""

import re
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1]
REPOSITORY = PACKAGE.parents[3]
DOCS = PACKAGE / "docs"
INDEX = DOCS / "index.md"
# docs/reference is the Sphinx project of the generated reference. It holds no page.
PAGES = sorted(
    path for path in DOCS.rglob("*.md") if path.relative_to(DOCS).parts[0] != "reference"
)
ENTRIES = [PACKAGE / "README.md", PACKAGE / "AGENTS.md"]

FENCE = re.compile(r"\s*(`{3,}|~{3,})(.*)")
LINK = re.compile(r"\]\(([^)\s]+)\)")
DEFINITION = re.compile(r"\[[^\]]+\]: (\S+)")
# The start of a line that begins no paragraph. It is white space, a heading, a list item, a
# table row, a quote, a fence or HTML.
BLOCK = re.compile(r"\s|#|[-*+] |\d+[.)] |\||>|`{3}|~{3}|<")


def name(path):
    return path.relative_to(PACKAGE).as_posix()


def prose(path):
    """A page's lines outside code blocks, with inline code removed from all but headings."""
    lines, fence = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        marker = FENCE.match(line)
        if fence is None and marker:
            fence = marker[1]
        elif fence is not None:
            # A block ends at a fence of its own character that is at least as long.
            closes = marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence)
            if closes and not marker[2].strip():
                fence = None
        else:
            lines.append(line if line.startswith("#") else re.sub(r"`[^`]*`", "", line))
    return lines


def anchors(path):
    """The anchors GitHub gives the headings of a page."""
    found = set()
    for line in prose(path):
        if line.startswith("#"):
            plain = re.sub(r"[`*]", "", line.lstrip("#")).strip().lower()
            anchor = re.sub(r"[^\w\- ]", "", plain).replace(" ", "-")
            unique, repeat = anchor, 0
            while unique in found:  # GitHub numbers a repeated heading
                repeat += 1
                unique = f"{anchor}-{repeat}"
            found.add(unique)
    return found


def links(path, lines=None):
    """``(target, file, fragment)`` of each link in the lines of a page that is no URL. A link
    is written inline or as the definition of a label."""
    lines = prose(path) if lines is None else lines
    written = LINK.findall("\n".join(lines))
    written += [label[1] for line in lines if (label := DEFINITION.fullmatch(line))]
    found = []
    for target in written:
        if "://" not in target:
            file, _, fragment = target.partition("#")
            found.append((target, (path.parent / file).resolve() if file else path, fragment))
    return found


def checked_out(path):
    """Whether the tree of the repository that holds ``path`` is checked out. A sparse
    checkout can leave out a tree that a page links, such as ``.github``."""
    parts = path.relative_to(REPOSITORY).parts
    return REPOSITORY.joinpath(*parts[: 2 if parts[0] in ("projects", "shared") else 1]).exists()


def catalog():
    """The index as ``{file: summary}``. A file is one that the first cell of a table row
    links, and its summary is the text of the second cell."""
    found = {}
    for line in prose(INDEX):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) > 1:
            for _, linked, _ in links(INDEX, [cells[0]]):
                found[linked] = cells[1]
    return found


def test_the_wiki_has_its_pages():
    assert INDEX in PAGES and len(PAGES) > 10


@pytest.mark.parametrize("page", PAGES, ids=name)
def test_a_page_follows_the_page_format(page):
    """A page has an ASCII text and a lowercase name. It starts with its one title and a
    paragraph, so it has no front matter, and it ends with links to other pages."""
    text = page.read_text(encoding="utf-8")
    assert text.isascii(), sorted({character for character in text if not character.isascii()})
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*\.md", page.name), page.name
    lines = text.splitlines()
    assert lines[0].startswith("# ") and lines[1] == ""
    assert lines[2] and not BLOCK.match(lines[2]), lines[2]
    outside = prose(page)
    headings = [line for line in outside if line.startswith("#")]
    assert [line for line in headings if line.startswith("# ")] == [lines[0]]
    sections = [place for place, line in enumerate(outside) if line.startswith("## ")]
    assert outside[sections[-1]] == "## Related pages"
    related = {linked for _, linked, _ in links(page, outside[sections[-1] + 1 :])}
    assert related & set(PAGES) - {page}, sorted(map(str, related))


@pytest.mark.parametrize("page", [page for page in PAGES if page != INDEX], ids=name)
def test_the_index_lists_a_page_with_a_summary(page):
    assert catalog().get(page), "no row of docs/index.md links the page and gives a summary"


@pytest.mark.parametrize("page", [*PAGES, *ENTRIES], ids=name)
def test_the_links_of_a_page_resolve(page):
    """A link leads to a file or a directory of the repository. It names a heading only of
    a Markdown file, which has that heading. A link into a tree that is not checked out is
    reported as a skip, after the other links are checked."""
    absent = []
    for target, linked, fragment in links(page):
        assert linked.is_relative_to(REPOSITORY), target
        if not linked.exists() and not checked_out(linked):
            absent.append(target)
            continue
        assert linked.is_file() or (linked.is_dir() and not fragment), target
        if fragment:
            assert linked.suffix == ".md" and fragment in anchors(linked), target
    if absent:
        pytest.skip(f"not checked out: {', '.join(absent)}")

"""Checks that every repository here follows the same basic rules. Standard library only."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

REQUIRED_FILES = ("README.md", "LICENSE", "SECURITY.md")
ENV_EXAMPLES = (".example", ".sample", ".template")

FENCE = re.compile(r"^[ \t]*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`\n]*`")
MARKDOWN_LINK = re.compile(r"\]\(\s*<?([^()<>\s]+(?:\([^()\s]*\))?)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML_LINK = re.compile(r"(?:src|href|srcset)=\"([^\"\s]+)")
HTML_ANCHOR = re.compile(r"<a\s+(?:name|id)=\"([^\"]+)\"")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
HAS_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

# Lines a tool adds to a commit message. A person who co-authored a commit has a real address.
TOOL_LINES = (
    ("co-author with a no-reply tool address",
     re.compile(r"^\s*co-authored-by:.*<no-?reply@[^>]*>", re.IGNORECASE | re.MULTILINE)),
    ("tool session link", re.compile(r"^\s*[\w-]+-session:\s*https?://", re.IGNORECASE | re.MULTILINE)),
    ('"Generated with" signature',
     re.compile(r"^\W*generated (?:with|by) \[[^\]]+\]\(https?://", re.IGNORECASE | re.MULTILINE)),
)
# A link to a tool session on its own line, as some tools add to pull request descriptions.
SESSION_LINE = ("tool session link", re.compile(r"^\s*https?://\S+/session_\w+\s*$", re.IGNORECASE | re.MULTILINE))
# A tool's mailbox used as a commit identity. GitHub's own addresses belong to web commits and bots.
TOOL_ADDRESS = re.compile(r"^no-?reply@(?!(?:users\.noreply\.)?github\.com$)", re.IGNORECASE)


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True)
    return done.stdout.decode("utf-8", errors="replace")


def tracked_files(root: Path) -> list[str]:
    return [name for name in git(root, "ls-files", "-z").split("\0") if name]


def missing_files(files: list[str]) -> list[str]:
    return [f"{name}: missing at the repository root" for name in REQUIRED_FILES if name not in files]


def is_private_file(path: str) -> bool:
    *folders, name = path.lower().split("/")
    if ".local" in folders:
        return True
    if name == ".env" or (name.startswith(".env.") and name.endswith(".local")):
        return True
    return ".local." in name and not name.endswith(ENV_EXAMPLES)


def private_files(files: list[str]) -> list[str]:
    return [f"{path}: a local or secret file is tracked; remove it from git" for path in files if is_private_file(path)]


def prose(text: str) -> list[str]:
    """The lines of a Markdown file with code blocks blanked out."""
    lines, fence = [], ""
    for line in text.splitlines():
        mark = FENCE.match(line)
        if mark and not fence:
            fence = mark.group(1)
            lines.append("")
        elif fence:
            if mark and mark.group(1) == fence:
                fence = ""
            lines.append("")
        else:
            lines.append(line)
    return lines


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"<[^>]+>", "", text).replace("`", "").strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(text: str) -> set[str]:
    found: set[str] = set()
    seen: dict[str, int] = {}
    for line in prose(text):
        found.update(HTML_ANCHOR.findall(line))
        heading = HEADING.match(line)
        if heading:
            name = slug(heading.group(1))
            count = seen.get(name, 0)
            seen[name] = count + 1
            found.add(name if count == 0 else f"{name}-{count}")
    return found


def broken_links(root: Path, files: list[str]) -> list[str]:
    """Relative links, images and heading anchors that lead nowhere. Web links are not requested."""
    known = set(files)
    for path in files:
        parts = path.split("/")
        known.update("/".join(parts[:end]) for end in range(1, len(parts)))
    problems = []
    for name in files:
        source = root / name
        if not name.lower().endswith(".md") or not source.is_file():
            continue
        text = source.read_text(encoding="utf-8", errors="replace")
        body = INLINE_CODE.sub("", "\n".join(prose(text)))
        for link in MARKDOWN_LINK.findall(body) + HTML_LINK.findall(body):
            # "../../issues" style links point at GitHub pages, not at files.
            if HAS_SCHEME.match(link) or link.startswith("//"):
                continue
            path, _, anchor = link.partition("#")
            path = unquote(path.split("?")[0])
            base = root if path.startswith("/") else source.parent
            target = (base / path.lstrip("/")).resolve() if path else source.resolve()
            if not target.is_relative_to(root.resolve()):
                continue
            relative = target.relative_to(root.resolve()).as_posix()
            if relative != "." and relative not in known:
                problems.append(f"{name}: broken link {link}")
            elif (anchor and relative.lower().endswith(".md")
                  and unquote(anchor) not in anchors(target.read_text(encoding="utf-8", errors="replace"))):
                problems.append(f"{name}: no heading for {link}")
    return problems


def commit_exists(root: Path, sha: str) -> bool:
    if not sha or not sha.strip("0"):
        return False
    try:
        git(root, "cat-file", "-e", f"{sha}^{{commit}}")
    except subprocess.CalledProcessError:
        return False
    return True


def tool_signatures(root: Path, base: str, head: str) -> list[str]:
    """Checks the new commits only, so old history never blocks new work."""
    if not commit_exists(root, head):
        head = "HEAD"
    revisions = [f"{base}..{head}"] if commit_exists(root, base) else ["-1", head]
    problems = []
    for record in git(root, "log", "--format=%h%x00%ae%x00%ce%x00%B%x01", *revisions).split("\x01"):
        fields = record.strip("\n").split("\0", 3)
        if len(fields) < 4:
            continue
        sha, author, committer, message = fields
        problems += [f"commit {sha}: its {role} is a tool address; commit with your own name and email"
                     for role, address in (("author", author), ("committer", committer))
                     if TOOL_ADDRESS.search(address)]
        problems += [f"commit {sha}: remove the {what} from its message"
                     for what, pattern in TOOL_LINES if pattern.search(message)]
    return problems


def description_signatures(text: str) -> list[str]:
    """Checks a pull request title and description."""
    text = text.replace("\r\n", "\n")
    found = [what for what, pattern in (*TOOL_LINES, SESSION_LINE) if pattern.search(text)]
    return [f"pull request description: remove the {what}" for what in dict.fromkeys(found)]


def check(root: Path, base: str = "", head: str = "HEAD", description: str = "") -> list[str]:
    files = tracked_files(root)
    return (missing_files(files) + private_files(files) + broken_links(root, files)
            + tool_signatures(root, base, head) + description_signatures(description))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="repository to check")
    parser.add_argument("--base", default="", help="commit before the new ones")
    parser.add_argument("--head", default="HEAD", help="newest commit to check")
    args = parser.parse_args(argv)
    description = f"{os.environ.get('PR_TITLE', '')}\n{os.environ.get('PR_BODY', '')}"
    problems = check(args.root, args.base, args.head, description)
    for problem in problems:
        print(f"FAIL  {problem}")
    print(f"{len(problems)} problem(s) found" if problems else "All project standards passed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_standards as standards


class Repo:
    """A throwaway git repository."""

    def __init__(self, root: Path):
        self.root = root
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str, email: str = "tester@example.com") -> str:
        identity = ["-c", "user.name=Tester", "-c", f"user.email={email}",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
        done = subprocess.run(["git", "-C", str(self.root), *identity, *args],
                              capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def write(self, name: str, text: str = "x\n") -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str = "change") -> str:
        self.git("add", "-A", "-f")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")


class StandardsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Repo(Path(folder.name))
        for name in standards.REQUIRED_FILES:
            self.repo.write(name, "# Title\n")
        self.first = self.repo.commit("first")

    def problems(self, base: str = "") -> list[str]:
        return standards.check(self.repo.root, base)

    def test_a_clean_repository_passes(self):
        self.assertEqual(self.problems(), [])
        self.assertEqual(standards.main(["--root", str(self.repo.root)]), 0)

    def test_a_missing_required_file_fails(self):
        (self.repo.root / "SECURITY.md").unlink()
        self.repo.commit()
        self.assertEqual(self.problems(), ["SECURITY.md: missing at the repository root"])
        self.assertEqual(standards.main(["--root", str(self.repo.root)]), 1)

    def test_private_files_fail(self):
        for name in (".env", "web/.env.local", ".env.production.local", ".local/report.md",
                     "notes.local.md", "config/settings.local.json"):
            self.assertTrue(standards.is_private_file(name), name)

    def test_shared_configuration_files_pass(self):
        for name in (".env.example", "web/.env.sample", ".env.emulator", ".env.showcase",
                     "docs/local.md", "src/locale/ar.json", "settings.local.example"):
            self.assertFalse(standards.is_private_file(name), name)

    def test_a_tracked_secret_file_is_reported(self):
        self.repo.write(".env", "KEY=value\n")
        self.repo.commit()
        self.assertIn(".env: a local or secret file is tracked", self.problems()[0])

    def test_good_links_pass(self):
        self.repo.write("docs/guide.md", "# The Guide\n\n## Set up & run\n\n## Set up & run\n\n"
                        "[top](#the-guide) [second](#set-up--run-1) [home](../README.md) [folder](.)\n")
        self.repo.write("docs/pic.png")
        self.repo.write("README.md", '<a name="top"></a>\n\n# Title\n\n<img src="docs/pic.png">\n'
                        "[guide](docs/guide.md#set-up--run) [up](#top) [web](https://example.com/x.md)\n"
                        "[issues](../../issues) ![pic](docs/pic.png \"A picture\") [docs](docs/)\n\n"
                        "```text\n[not a link](nowhere.md)\n```\n\nUse `[also not](nowhere.md)`.\n")
        self.repo.commit()
        self.assertEqual(self.problems(), [])

    def test_broken_links_and_anchors_fail(self):
        self.repo.write("README.md", '# Title\n\n[gone](docs/gone.md) <img src="no.png"> [bad](#nothing)\n')
        self.repo.commit()
        self.assertCountEqual(self.problems(), [
            "README.md: broken link docs/gone.md",
            "README.md: no heading for #nothing",
            "README.md: broken link no.png",
        ])

    def test_an_untracked_target_counts_as_broken(self):
        self.repo.write("README.md", "# Title\n\n[draft](draft.md)\n")
        self.repo.git("add", "README.md")
        self.repo.git("commit", "-q", "-m", "link")
        self.repo.write("draft.md")
        self.assertEqual(self.problems(), ["README.md: broken link draft.md"])

    def test_tool_lines_in_new_commits_fail(self):
        for message in ("work\n\nCo-Authored-By: A Tool <noreply@tool.example>",
                        "work\n\nTool-Session: https://tool.example/s/1",
                        "work\n\n\U0001F916 Generated with [A Tool](https://tool.example)"):
            base = self.repo.git("rev-parse", "HEAD")
            self.repo.commit(message)
            self.assertEqual(len(self.problems(base)), 1, message)

    def test_a_tool_as_author_fails(self):
        self.repo.git("commit", "-q", "--allow-empty", "-m", "work",
                      "--author", "A Tool <noreply@tool.example>")
        self.assertEqual(len(self.problems(self.first)), 1)
        self.assertIn("author", self.problems(self.first)[0])

    def test_a_tool_as_author_and_committer_fails_twice(self):
        self.repo.git("commit", "-q", "--allow-empty", "-m", "work", email="no-reply@tool.example")
        self.assertEqual(len(self.problems(self.first)), 2)

    def test_github_addresses_pass(self):
        for email in ("noreply@github.com", "49699333+dependabot[bot]@users.noreply.github.com",
                      "123+sam@users.noreply.github.com"):
            self.repo.git("commit", "-q", "--allow-empty", "-m", "work", email=email)
        self.assertEqual(self.problems(self.first), [])

    def test_tool_lines_in_a_description_fail(self):
        for text in ("Fix\r\n\r\n\U0001F916 Generated with [A Tool](https://tool.example)",
                     "Fix\n\nhttps://tool.example/code/session_01Abc",
                     "Fix\n\nCo-Authored-By: A Tool <noreply@tool.example>"):
            found = standards.check(self.repo.root, "", "HEAD", text)
            self.assertEqual(len(found), 1, text)

    def test_an_ordinary_description_passes(self):
        text = "Fix the report\n\nSee https://example.com/docs/session_handling for details."
        self.assertEqual(standards.check(self.repo.root, "", "HEAD", text), [])

    def test_people_and_ordinary_words_pass(self):
        self.repo.commit("work\n\nCo-authored-by: Sam <123+sam@users.noreply.github.com>\n"
                         "Co-authored-by: Lee <lee@example.com>")
        self.repo.commit("docs: explain how the report is generated with [a script](scripts)")
        self.assertEqual(self.problems(self.first), [])

    def test_old_history_does_not_block_new_work(self):
        old = self.repo.commit("old\n\nCo-Authored-By: A Tool <noreply@tool.example>")
        self.repo.commit("new")
        self.assertEqual(self.problems(old), [])

    def test_an_unknown_base_checks_the_newest_commit(self):
        self.repo.commit("new\n\nCo-Authored-By: A Tool <noreply@tool.example>")
        for base in ("", "0" * 40, "f" * 40):
            self.assertEqual(len(self.problems(base)), 1, base)


if __name__ == "__main__":
    unittest.main()

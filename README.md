<a name="top"></a>

<div align="center">

<img src="docs/images/logo.svg" width="96" alt="Project Standards logo">

# Project Standards

**One set of basic checks that my public projects run on every pull request.**

[![Back to profile](https://img.shields.io/badge/%E2%86%90%20Profile-24292f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Humam-Taibeh)
[![Quick start](https://img.shields.io/badge/Quick%20start-0969da?style=for-the-badge)](#quick-start)
[![Report a bug](https://img.shields.io/badge/Report%20a%20bug-b35900?style=for-the-badge)](https://github.com/Humam-Taibeh/project-standards/issues/new)

[![CI](https://github.com/Humam-Taibeh/project-standards/actions/workflows/ci.yml/badge.svg)](https://github.com/Humam-Taibeh/project-standards/actions/workflows/ci.yml)
![Python standard library](https://img.shields.io/badge/Python-standard_library_only-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

</div>

## What it checks

| Check          | Fails when                                                                                                                                                |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Required files | `README.md`, `LICENSE` or `SECURITY.md` is missing at the root                                                                                            |
| Private files  | git tracks `.env`, an `.env.*.local` file, a `*.local.*` file or anything in a `.local/` folder                                                           |
| Markdown links | a relative link, image or heading anchor leads nowhere (web addresses are not requested)                                                                  |
| Commits        | a new commit has a tool's no-reply address as author or committer, or its message carries a no-reply co-author, a session link or a "Generated with" line |
| Pull requests  | the title or description of a person's pull request carries one of those lines                                                                            |

Only the commits in the pull request or push are read, so old history never blocks new work.
A message typed while merging is read by the push run, after the merge.
Co-authors with their own address are accepted.

These are basic hygiene checks. They do not scan file contents for secrets, test the code or review security.

## Quick start

Add `.github/workflows/standards.yml` to a repository, and replace `<commit-sha>` with the full SHA of the
[latest commit](https://github.com/Humam-Taibeh/project-standards/commits/main) here:

```yaml
name: Standards

on:
  push:
    branches: [main]
  pull_request:
    types: [opened, synchronize, reopened, edited]

permissions:
  contents: read

jobs:
  standards:
    name: Project standards
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: Humam-Taibeh/project-standards@<commit-sha>
```

`fetch-depth: 0` is needed so the new commits can be read. Change `main` if the default branch has another name.

### Run it on your computer

Requires Python 3.10 or newer and git.

```bash
python check_standards.py --root ../another-project
python -m unittest discover -s tests
```

## When a check fails

Each line starting with `FAIL` names the file or commit and the problem.

- **A private file is tracked:** run `git rm --cached <file>` and add it to `.gitignore`. If it held a real
  password or key, change that password or key too, because git history keeps the old copy.
- **A commit message has a tool line:** for the newest commit, run `git commit --amend`, delete the line and
  push the branch again.
- **A commit has a tool address:** set `git config user.name` and `git config user.email` to your own, run
  `git commit --amend --reset-author` for the newest commit and push the branch again.
- **The description has a tool line:** edit the pull request and delete the line. The check runs again.

## How it was built

**AI coding tools wrote almost all of the code in this project.** I decide what to build, direct
the tools with requirements and prompts, and refine the result. I am a third-year Artificial
Intelligence student, still building my own programming fundamentals.

## License and legal

Code: [MIT](LICENSE) © Humam Taibeh.

| Document                | What it covers                          |
| ----------------------- | --------------------------------------- |
| [License](LICENSE)      | What you may do with the code           |
| [Security](SECURITY.md) | How to report a vulnerability privately |

---

<div align="center">

[![Back to top](https://img.shields.io/badge/%E2%86%91%20Back%20to%20top-57606a?style=for-the-badge)](#top)
[![Back to profile](https://img.shields.io/badge/%E2%86%90%20Profile-24292f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Humam-Taibeh)

</div>

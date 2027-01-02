# skills

Reusable agent skills and companion tools for sharing and checking guidance across software projects.

## Installation

Install skills with [skills.sh](https://skills.sh):

```sh
npx skills add https://github.com/GalCohen/skills
```

Or copy individual folders from [skills](skills/) into your project's agent skills directory.

## Use the tools in your own projects

The two scripts work independently of skill installation. Both run with Python 3.9+ and the standard library. No project configuration or language-specific tooling is required.

| When | Tool | Effect |
| --- | --- | --- |
| Once, when adopting shared guidance | [setup_guidance.py](scripts/setup_guidance.py) | Creates or migrates files and symlinks. Preview with `--dry-run`. |
| Before an agent finishes a feature, or in CI | [check_guidance.py](scripts/check_guidance.py) | Reports problems without changing files or executing examples. |

Clone this repository once outside your projects. Run the remaining examples from the root of any project you want to check.

```sh
git clone https://github.com/GalCohen/skills.git "$HOME/skills"
```

You can also copy either script into a project for basic setup or validation. The optional hook installer needs both scripts and the [pre-commit hook](hooks/pre-commit) in their original layout. The final dot in each command means the current directory. Replace it with another project path to run from elsewhere.

### Set up shared guidance once

If your project already uses a different layout, skip setup and use `--docs-only` when checking. Otherwise, start with a clean working tree on a filesystem that supports symlinks. Preview the changes before applying them.

```sh
python3 "$HOME/skills/scripts/setup_guidance.py" --dry-run .
python3 "$HOME/skills/scripts/setup_guidance.py" .
git status --short
```

Edit AGENTS.md and the skills under `.agents/skills`. Claude reads the same content through two relative symlinks.

```text
AGENTS.md                        shared instructions
CLAUDE.md -> AGENTS.md
.agents/skills/                  shared skill directories
.claude/skills -> ../.agents/skills
```

Setup requires an explicit project directory. It creates missing sources, moves a lone CLAUDE.md to AGENTS.md and can reverse an existing AGENTS.md link to CLAUDE.md. It replaces individual Claude skill aliases only when each points to the corresponding real directory under `.agents/skills`. Setup keeps the original alias directory until the new link is in place and restores it if link creation fails. Conflicting instructions, independent Claude skills or unexpected symlinks stop setup before migration. Reconcile the files manually and rerun the preview.

Review and commit the sources and both symlinks, including the `.gitkeep` created in an empty skills directory. Rerunning setup on the same layout is safe. Setup does not validate the contents of your guidance.

### Optional Git pre-commit check

Use this when you want Git to catch broken guidance at commit time, whether a developer or an agent makes the commit. It runs on every normal `git commit` and never on a chat turn. The hook requires Git, a POSIX shell and Python 3.9+ available as `python3`.

Run these commands from the root of your primary checkout. You can install the hook during initial setup or later.

```sh
python3 "$HOME/skills/scripts/setup_guidance.py" --install-hooks --dry-run .
python3 "$HOME/skills/scripts/setup_guidance.py" --install-hooks .
git status --short
```

Setup also performs the shared layout migration. Stage the guidance sources and both symlinks before your first commit. Include the placeholder if setup created one. Repeat installation for each clone. Linked worktrees share the primary checkout's hooks.

The installer copies [pre-commit](hooks/pre-commit) and the checker into the clone's default Git hooks directory. If a different hook or checker already exists, or Git uses a custom `core.hooksPath`, setup preserves those files and settings. **Guidance setup still completes.** A warning prints the command to integrate manually. A successful setup exit code alone does not guarantee that the hook was installed.

The checker exports the entire Git index to a temporary directory and validates that snapshot. Untracked files and unstaged edits cannot satisfy or break a staged reference. The export requires temporary space and may be slow in large repositories. Git checkout filters apply. Add `--docs-only` for a project with another layout, or `--strict` to make warnings fail too.

**On failure**, fix and stage the affected files, then retry the commit. For a deliberate one-off exception, [Git's `--no-verify` option](https://git-scm.com/docs/githooks#_pre_commit) bypasses the pre-commit and commit-msg hooks for that commit, including unrelated checks. Keep CI validation if every pull request must pass.

```sh
git commit --no-verify -m "Explain the exception"
```

To uninstall, remove only the installed `pre-commit` and `check_guidance.py` files from the clone's `.git/hooks` directory. To update, review any local changes to those files, remove the installed copies and rerun setup with `--install-hooks`.

#### Use an existing hook or hook manager

For an existing shell hook, including Husky's pre-commit script, add the following line before its final exit. Adjust the path if your checkout is elsewhere.

```sh
python3 "$HOME/skills/scripts/check_guidance.py" --staged . || exit 1
```

For teams managing several checks, consider [pre-commit](https://pre-commit.com/#repository-local-hooks). Copy the checker into your project's scripts directory and commit it. Add this local hook to `.pre-commit-config.yaml`, merging the entry into the existing `repos` list if present.

```yaml
repos:
  - repo: local
    hooks:
      - id: check-guidance
        name: Check staged guidance
        language: unsupported
        entry: python3 scripts/check_guidance.py --staged .
        pass_filenames: false
        always_run: true
        stages: [pre-commit]
```

The [language setting](https://pre-commit.com/#unsupported) uses Python from your PATH. With pre-commit 4.0–4.3, use `language: system` instead. Run `pre-commit install` once per clone if the framework is not already installed as the Git hook. Stage the files and run `pre-commit run check-guidance` to test the integration.

### Check guidance before finishing a feature

```sh
python3 "$HOME/skills/scripts/check_guidance.py" .
```

The checker defaults to the current directory. It reports locations for errors and warnings. Exit code 0 means the check passed, 1 means errors were found, and 2 indicates invalid arguments. Add `--strict` to fail on warnings too.

For example, if everyone uses the shared checkout above, add this instruction to your project's AGENTS.md.

> Before finishing a feature, run `python3 "$HOME/skills/scripts/check_guidance.py" .` from the project root. Fix issues introduced by your changes and report any remaining findings.

For teams with different local paths, commit a copy of the checker to the project and use a project-relative command instead.

### What gets checked

- **Shared layout** — Verifies the real sources and exact relative symlinks shown above. Use `--docs-only` to skip just this requirement.
- **Skill structure** — Expects a SKILL.md in each immediate, non-hidden skill directory under `.agents/skills`, `.claude/skills` and the project's top-level skills directory. Checks every scanned SKILL.md for frontmatter delimiters, duplicate fields, a simple name and a nonempty description. Supports common quoted values and indented descriptions. This is a limited field check, not a full YAML parser.
- **Skill identity** — Reports both locations for duplicate declared names across the project. Names are case-sensitive. A folder name that differs from its declared name produces a warning.
- **Local resources** — Checks Markdown links, images and reference definitions. Relative links start at the document and leading slashes start at the project root. Targets must exist inside the project after resolving symlinks. URLs, fragments and query strings are ignored.
- **Inline paths** — Checks dot-relative paths, paths starting with existing root directories, and paths under src, docs, scripts or tests. Numeric line and column suffixes are ignored. Within a skill, including a standalone skill at the project root, concrete paths under references, scripts and assets start at the skill directory. Inline paths tied to a user's home directory produce warnings.
- **File integrity** — Reports invalid UTF-8 in Markdown and broken or circular symlinks. Links to external locations produce warnings. The scan does not follow symlinks to index the same files twice.

The checker scans Markdown line by line. It skips fenced code examples for path checks and recognizes fences indented up to three spaces. More deeply indented examples may be treated as prose. It skips `.claude/worktrees`, `.git`, `.hg`, `.svn`, `.venv`, `node_modules`, `__pycache__`, `vendor`, `dist`, `build` and `target`. Direct, non-hidden skill folders named `build` or `dist` are still checked unless explicitly excluded.

### Customize a check

```sh
python3 "$HOME/skills/scripts/check_guidance.py" --docs-only --exclude archive --allow-missing docs/generated.md .
```

- `--exclude PATH` omits a file or directory from the scan, including duplicate detection. Use it for intentional copies or fixtures.
- `--allow-missing PATH` permits one exact generated target inside the project. Both path options are project-relative and repeatable.
- `--package-scripts` optionally checks simple npm, pnpm, yarn and bun run commands against the root package.json. It also checks Node and Bun JavaScript or TypeScript entry files relative to the project root. It reads inline code and fences labeled sh, bash, shell, zsh or console. It skips options before the script name, such as `npm run --silent build`.

### Optional CI integration

Copy the checker into your project's scripts directory and commit it. Add the following step after checkout in a job with Python 3.9+ available. Add `--docs-only` for a different layout. Run setup only during a deliberate local migration so CI can catch missing links.

```yaml
- name: Check project guidance
  run: python3 scripts/check_guidance.py .
```

### Test the tools in this repository

```sh
python3 scripts/test_check_guidance.py
python3 scripts/check_guidance.py --docs-only --strict .
```

## Current Skills

### Code Comments

- Invoke automatically when writing, editing, reviewing, or pruning code comments and developer documentation.
- Defines what earns a comment, where removed context belongs, and how to keep comments concise, durable, and resistant to drift across coding projects.

### Test Writing

- Invoke automatically when writing, maintaining, debugging, or reviewing automated tests.
- Explains how to write reliable tests by controlling time and randomness, isolating shared state, and choosing assertions that catch regressions and survive refactors.

### Implementation Complete

- Invoke directly with `implementation-complete`.
- A mandatory completion gate that discovers and runs the project's own review, build, static-check, test, documentation, cleanup, and runtime validation workflow before an agent declares implementation work done.
- Triggers automatically when implementation work is being finalized. If the task's changes have not been reviewed, it invokes `code-review-changes` once before validating the settled result.

### Code Review Changes

- Invoke directly with `code-review-changes`.
- Runs three reviewers in parallel for code, comments and documentation, and tests. The implementation agent triages findings and applies accepted fixes.
- Triggers proactively once the implementation is believed working and before the completion gate, while enforcing a one-review budget that prevents recursive review/fix loops.
- Requires `code-comments` for documentation review and `test-writing` for test review.

### Hand Off

- Invoke manually with `handoff`
- Generates a doc describing all the work so far, findings, next steps, etc. that can be handed off to a human or agent and saves it locally so that it can be committed to version control. Perfect capturing everything after a long debugging or research session where you want just the right context to persist and aren't sure the regular context compaction will do. Plus, this way you can view the file, edit it, commit it, etc.
- Triggered automatically when telling the agent to hand off / pass along everthing to another agent.

### Complete Pull Request

- Invoke manually with `complete-pull-request` or provide a PR and ask the agent to finish, finalize, revive, unblock, or shepherd it.
- Independently validates that the problem is still real and the proposed direction is correct before changing the PR. If valid, it updates the branch with its base, resolves conflicts and necessary feedback, fixes relevant CI issues, runs the project validation, and reports whether the PR is genuinely merge-ready.
- Stops before mutation when the PR premise is obsolete, the approach is wrong, or a product/security/scope decision is required.

## Routines, Automations, and Loops

### Bug Hunt

- Invoke directly with `bug-hunt [area]` or from a scheduled maintenance routine, at whatever cadence the project wants.
- Searches for bugs. Each run works through prioritized stages: previously flagged candidates, recent changes, one rotating technique, then seam × lens cycling. Parallel sub-agents do the hunting, and a skeptic sub-agent tries to refute every candidate.
- Files bugs only, up to three per run, each with a confidence level and enough evidence for another human or agent to act on. It keeps a project map and run ledger in the project's own issue tracker.

### Increase Unit Test Coverage

- Invoke directly with `increase-unit-test-coverage` or from a scheduled maintenance routine.
- Selects one high-value coverage gap, verifies it is neither already tested nor duplicated by open work, and adds a small, meaningful unit-test improvement.
- Records coverage evidence, validates the change, and—where the repository workflow and access permit—creates a tracking issue and pull request. Reports and stops instead when the gap exposes a defect or unclear behavior.

### Skill Drift Sweep

- Invoke directly with `skill-drift-sweep [skill-name]` or from a scheduled maintenance routine.
- Selects one agent skill and audits it against the current codebase in both directions: whether its claims still hold and whether its guidance matches current practice.
- Corrects confirmed stale guidance, reports code drift or human decisions without guessing, and—where the repository workflow and access permit—creates the relevant issue and pull request.

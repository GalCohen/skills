# skills

My personal collection of agent skills

## Installation

Install skills with [skills.sh](https://skills.sh):

```sh
npx skills add https://github.com/GalCohen/skills
```

Or copy individual folders from [skills](skills/) into your project's agent skills directory.

## Project checks

Use the [guidance checker](scripts/check_guidance.py) to catch broken instructions after moving files, copying skills or changing how agents share project guidance. It needs only Python 3.9+ and the standard library. The scripts live outside the skills installed by `npx skills add`, so clone this repo once.

```sh
git clone https://github.com/GalCohen/skills.git "$HOME/skills"
checker="$HOME/skills/scripts/check_guidance.py"
python3 "$checker" --docs-only /path/to/project
```

The project defaults to the current directory. Checks are read-only unless you pass `--setup`. The checker exits 0 on success and 1 on findings, reporting the file and line for broken references. It never runs documented commands.

### What the checker covers

Every mode scans Markdown, including `--docs-only`. The default mode also verifies the [shared agent layout](#share-guidance-between-agents).

- **Links and images** — Checks local destinations in inline links, images and reference definitions. Relative links start at the document's directory and a leading slash starts at the project root. Targets must exist inside the project, even through symlinks. The checker ignores external URLs, query strings and fragments.
- **Paths in inline code** — A dot or double-dot prefix makes a path document-relative. Paths starting with an existing top-level directory are project-relative. The checker also recognizes src, docs, scripts and tests even when missing. It strips trailing line and column numbers. Paths like `references/guide.md` resolve from the nearest enclosing skill directory.
- **Duplicate skill names** — Across all scanned `SKILL.md` files, two declarations of the same name produce an error showing both locations, even if the folders differ. The comparison is case-sensitive. It reads a top-level `name` in frontmatter delimited by `---`, accepting simple names such as `name: demo` or `name: "demo"`. It does not validate YAML, require a name or infer one from the folder.
- **Encoding** — Reports invalid UTF-8 with the byte offset and continues scanning other files.

The scan is line-based. It skips fenced examples for path checks, recognizes fences indented up to three spaces and may treat deeper list examples as prose. It skips symlinked files and directories, `.claude/worktrees`, version control directories (`.git`, `.hg`, `.svn`), `.venv`, `node_modules`, `__pycache__`, `vendor`, `dist`, `build` and `target`.

### Share guidance between agents

On a filesystem that supports symlinks, run setup once in a clean working tree. Review and commit the resulting files and links. Use the second command locally or in CI for read-only checks. It exits nonzero on errors.

```sh
python3 "$checker" --setup /path/to/project
python3 "$checker" /path/to/project
```

```text
CLAUDE.md      -> AGENTS.md
.claude/skills -> ../.agents/skills
```

Setup creates missing sources, preserves existing guidance when reversing the old link, and consolidates per-skill links that already point to matching real directories under `.agents/skills`. A matching canonical entry cannot itself be a symlink because it may depend on the link being removed. It stops on conflicting guidance, unexpected links or independent Claude skills. Reconcile those files in the canonical locations before retrying. Setup is repeatable. Markdown errors reported after setup leave the layout changes in place.

### Adjust the scan

- `--docs-only` skips layout checks for projects with other conventions. It cannot be combined with `--setup`.
- `--exclude PATH` omits a Markdown file or directory from the scan, including duplicate detection. Use it for intentional copies such as archived skills.
- `--allow-missing PATH` permits one exact generated Markdown target inside the project. Both path options are project-relative and repeatable.
- `--package-scripts` requires a root `package.json`. It checks simple `npm run`, `pnpm run`, `yarn run` and `bun run` names against its scripts, plus Node and Bun JavaScript or TypeScript entry files relative to the project root. It inspects inline code and fences labeled sh, bash, shell, zsh or console. It skips options before the script name, such as `npm run --silent build`.

### Actionable tasks for ESLint

The optional [ESLint rule](scripts/actionable-tasks.cjs) checks the task notes described in [Code Comments](skills/code-comments/SKILL.md). Lowercase `todo` and `fixme` count only when immediately followed by `:` or `(`. Give each TODO or FIXME an issue number (`#123`), an owner immediately after the marker (`TODO(@name)`) or a removal condition (`remove when …`) on the same line.

For ESLint 9+, copy the rule beside your flat config and add this configuration object:

```js
import actionableTasks from "./actionable-tasks.cjs";

export default [
  {
    plugins: { local: { rules: { "actionable-tasks": actionableTasks } } },
    rules: { "local/actionable-tasks": "error" },
  },
];
```

### Testing these scripts

Run from this checkout. The last command requires ESLint 9+ available to Node.

```sh
python3 scripts/test_check_guidance.py
python3 scripts/check_guidance.py --docs-only .
node scripts/actionable-tasks.test.cjs
```

## Current Skills

### Code Comments

- Invoke automatically when writing, editing, reviewing, or pruning code comments and developer documentation.
- Defines what earns a comment, where removed context belongs, and how to keep comments concise, durable, and resistant to drift across coding projects.

### Implementation Complete

- Invoke directly with `implementation-complete`.
- A mandatory completion gate that discovers and runs the project's own review, build, static-check, test, documentation, cleanup, and runtime validation workflow before an agent declares implementation work done.
- Triggers automatically when implementation work is being finalized. If the task's changes have not been reviewed, it invokes `code-review-changes` once before validating the settled result.

### Code Review Changes

- Invoke directly with `code-review-changes`.
- Runs a fresh-eyes review of task-relevant changes, then has the implementation agent triage the findings using its original context and apply the accepted fixes.
- Triggers proactively once the implementation is believed working and before the completion gate, while enforcing a one-review budget that prevents recursive review/fix loops.
- Requires the `code-comments` skill for the comment and documentation review.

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

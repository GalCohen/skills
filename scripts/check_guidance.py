#!/usr/bin/env python3
"""Check agent aliases, skill metadata and local Markdown resources.

Read-only local or CI check. Never executes documented commands.
Use setup_guidance.py once to create or migrate the shared layout.
"""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

ALIASES = (
    ("AGENTS.md", "CLAUDE.md", "AGENTS.md"),
    (".agents/skills", ".claude/skills", "../.agents/skills"),
)


def layout_errors(root):
    for source, alias, target in ALIASES:
        original, link = root / source, root / alias
        valid = original.is_file() if source == "AGENTS.md" else original.is_dir()
        if original.is_symlink() or not valid:
            yield f"{source}: expected a real {'file' if source == 'AGENTS.md' else 'directory'}"
        if not link.is_symlink() or os.readlink(link) != target:
            yield f"{alias}: expected a symlink to {target}"


# Keep links inside code examples inert. Code spans can still name repository files.
FENCE = re.compile(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})")
REFERENCE = re.compile(
    r"(?P<ticks>`+)(?P<code>.+?)(?P=ticks)"
    r"|(?:\]\(\s*|^ {0,3}\[(?!\^)[^\]]+\]:\s*)"
    r"(?:<(?P<angle>[^>]+)>|(?P<href>(?:[^\s()]|\([^()]*\))+))"
)
SKIP = {".git", ".hg", ".svn", ".venv", "node_modules", "__pycache__", "vendor", "dist", "build", "target"}


def code_path(root, doc, code):
    token = re.sub(r":\d+(?::\d+)?$", "", code)
    if not re.fullmatch(r"[\w./-]+", token) or "..." in token or token.startswith("/"):
        return None
    if token.startswith(("./", "../")):
        return doc.parent / token
    if token.startswith(("references/", "scripts/", "assets/")) and not token.endswith("/"):
        for parent in doc.parents:
            if (parent / "SKILL.md").is_file():
                return parent / token
            if parent == root:
                break
    first, slash, _ = token.partition("/")
    if slash and (first in {"src", "docs", "scripts", "tests"} or (root / first).is_dir()):
        return root / token
    return None


ENTRY = re.compile(r"[\w./-]+\.[cm]?[jt]sx?")


def command_error(root, line, scripts):
    # Only inspect simple invocations. No shell expansion or execution.
    try:
        words = shlex.split(line.lstrip().removeprefix("$ "), comments=True)
    except ValueError:
        return None
    if len(words) < 2:
        return None
    tool, name = words[:2]
    if tool in {"npm", "pnpm", "yarn", "bun"} and name == "run" and len(words) >= 3:
        name = words[2]
        if name.startswith("-"):
            return None
        if re.fullmatch(r"[\w.:-]+", name) and not (tool == "bun" and ENTRY.fullmatch(name)):
            if name not in scripts:
                return f"unknown package script: {name}"
            return None
    if tool in {"node", "bun"} and ENTRY.fullmatch(name):
        target = root / name
        try:
            valid = target.resolve().is_relative_to(root) and target.is_file()
        except (OSError, RuntimeError):
            valid = False
        if not valid:
            return f"missing or external entry point: {name}"
    return None


# Read the common frontmatter fields without depending on a YAML parser.
FIELD = re.compile(r"([\w.-]+)\s*:(?:\s+(.*))?")
QUOTED_COMMENT = re.compile(r"""("(?:[^"\\]|\\.)*"|'(?:[^']|'')*')\s+#.*""")
HOME_PATH = re.compile(r"(?:^|\s)(?:/(?:Users|home)/[^/\s]+/|[A-Za-z]:[\\/]Users[\\/])")


def skill_errors(path, lines, seen, warnings):
    if not lines or lines[0].lstrip("\ufeff").rstrip() != "---":
        yield f"{path}:1: missing skill frontmatter (expected ---)"
        return
    fields = {}
    current = None
    for number, line in enumerate(lines[1:], 2):
        if line.rstrip() in {"---", "..."}:
            break
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace():
            if current == "description":
                fields[current][1] += " " + line.strip()
            continue
        match = FIELD.fullmatch(line)
        if not match:
            yield f"{path}:{number}: malformed frontmatter field"
            continue
        current = match[1]
        if current in fields:
            yield f"{path}:{number}: duplicate frontmatter field '{current}'"
        value = (match[2] or "").strip()
        if value.startswith(("'", '"')):
            # Only a comment after the matching closing quote is outside the scalar.
            comment = QUOTED_COMMENT.fullmatch(value)
            if comment:
                value = comment[1]
        else:
            value = re.sub(r"\s+#.*$", "", value)
        if value.startswith("#") or re.fullmatch(r"[>|][-+0-9]*", value):
            value = ""
        fields[current] = [number, value]
    else:
        yield f"{path}:1: unterminated skill frontmatter"
        return

    for key in ("name", "description"):
        number, value = fields.get(key, (1, ""))
        value = value.strip()
        location = f"{path}:{number}"
        if value.startswith(("'", '"')):
            if len(value) < 2 or value[-1] != value[0]:
                yield f"{location}: unterminated quoted {key}"
                continue
            value = value[1:-1].strip()
        elif value.lower() in {"null", "~"}:
            value = ""
        if not value:
            yield f"{location}: missing skill {key}"
        elif key == "name":
            if not re.fullmatch(r"[\w.-]+", value):
                yield f"{location}: invalid skill name '{value}'"
            if value in seen:
                yield f"{location}: duplicate skill name '{value}' (first at {seen[value]})"
            else:
                seen[value] = location
            if path.parent.name and path.parent.name != value:
                warnings.append(f"{location}: skill name '{value}' differs from folder '{path.parent.name}'")


def references(root, doc, allowed, scripts, skill_names, warnings):
    fence = None
    shell = False
    try:
        lines = doc.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError as error:
        yield f"{doc.relative_to(root)}: invalid UTF-8 at byte {error.start}"
        return
    if doc.name == "SKILL.md":
        yield from skill_errors(doc.relative_to(root), lines, skill_names, warnings)
    for number, line in enumerate(lines, 1):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            elif shell and scripts is not None:
                error = command_error(root, line, scripts)
                if error:
                    yield f"{doc.relative_to(root)}:{number}: {error}"
            continue
        opening = FENCE.match(line)
        if opening:
            fence = opening[1]
            shell = line[opening.end():].strip() in {"sh", "bash", "shell", "zsh", "console"}
            continue
        for match in REFERENCE.finditer(line):
            if match["code"]:
                raw = match["code"]
                if HOME_PATH.search(raw):
                    warnings.append(f"{doc.relative_to(root)}:{number}: machine-specific path: {raw}")
                if scripts is not None:
                    error = command_error(root, raw, scripts)
                    if error:
                        yield f"{doc.relative_to(root)}:{number}: {error}"
                target = code_path(root, doc, raw)
            else:
                raw = match["angle"] or match["href"]
                if re.match(r"(?:[a-zA-Z][\w+.-]*:|//)", raw):
                    continue
                path = unquote(re.split(r"[?#]", raw, 1)[0])
                if not path:
                    continue
                target = root / path[1:] if path.startswith("/") else doc.parent / path
            if target is None:
                continue
            try:
                inside = target.resolve().is_relative_to(root)
                valid = inside and (target.exists() or Path(os.path.abspath(target)) in allowed)
            except (OSError, RuntimeError, ValueError):
                valid = False
            if not valid:
                yield f"{doc.relative_to(root)}:{number}: missing or external path: {raw}"


def markdown_errors(root, excluded, allowed, scripts, warnings):
    def fail(error):
        raise error

    skill_names = {}
    collections = {root / prefix / "skills" for prefix in ("", ".agents", ".claude")}
    for folder, dirs, names in os.walk(root, onerror=fail):
        here = Path(folder)
        dirs[:] = sorted(
            d for d in dirs if here / d not in excluded
            and (d not in SKIP or (here in collections and not d.startswith(".")))
        )
        if here.parent in collections and not here.name.startswith("."):
            manifest = here / "SKILL.md"
            if manifest not in excluded and not manifest.is_file():
                yield f"{manifest.relative_to(root)}: missing SKILL.md"
        for name in sorted(dirs + names):
            link = here / name
            if link in excluded or not link.is_symlink():
                continue
            if not link.exists():
                yield f"{link.relative_to(root)}: broken or circular symlink"
            elif not link.resolve().is_relative_to(root):
                warnings.append(f"{link.relative_to(root)}: symlink points outside project")
        for name in sorted(names):
            doc = here / name
            if name.lower().endswith(".md") and not doc.is_symlink() and doc not in excluded:
                if not doc.is_file():
                    yield f"{doc.relative_to(root)}: expected a regular Markdown file"
                    continue
                yield from references(root, doc, allowed, scripts, skill_names, warnings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, nargs="?", default=Path.cwd(),
                        help="project directory to check (default: current directory)")
    parser.add_argument("--docs-only", action="store_true",
                        help="skip shared layout checks, still validate skills and links")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATH",
                        help="skip a project-relative file or directory (repeatable)")
    parser.add_argument("--allow-missing", action="append", default=[], metavar="PATH",
                        help="permit one project-relative generated path (repeatable)")
    parser.add_argument("--package-scripts", action="store_true",
                        help="check documented run commands and Node/Bun entry points")
    parser.add_argument("--strict", action="store_true", help="fail on warnings too")
    parser.add_argument("--staged", action="store_true",
                        help="check a temporary snapshot of the Git index at the project root")
    args = parser.parse_args()
    root = args.project.resolve()
    if not root.is_dir():
        parser.error(f"project directory does not exist: {root}")
    if not args.staged:
        return check_project(root, args)

    # Preserve Git's active index, including the temporary index for partial commits.
    try:
        top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=root, text=True)
        if Path(top.rstrip("\n")).resolve() != root:
            parser.error("--staged requires the Git working tree root")
        with tempfile.TemporaryDirectory(prefix="guidance-") as temp:
            subprocess.run(["git", "checkout-index", "--all", "--ignore-skip-worktree-bits",
                            f"--prefix={temp}/"], cwd=root, check=True)
            return check_project(Path(temp).resolve(), args)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Cannot check staged guidance: {error}", file=sys.stderr)
        return 1


def check_project(root, args):
    warnings = []
    errors = []
    try:
        scripts = None
        if args.package_scripts:
            package = root / "package.json"
            if not package.is_file() or not package.resolve().is_relative_to(root):
                raise ValueError("package.json: expected a file inside the project")
            manifest = json.loads(package.read_text(encoding="utf-8"))
            scripts = manifest.get("scripts", {}) if isinstance(manifest, dict) else None
            if not isinstance(scripts, dict):
                raise ValueError("package.json: expected a scripts object")
        if not args.docs_only:
            for name in (".agents", ".claude"):
                parent = root / name
                if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                    raise ValueError(f"{name}: expected a real directory")
            errors.extend(layout_errors(root))
        excluded = {root / path for path in args.exclude}
        excluded.add(root / ".claude/worktrees")
        allowed = {root / path for path in args.allow_missing}
        errors.extend(markdown_errors(root, excluded, allowed, scripts, warnings))
    except (OSError, ValueError) as error:
        errors.append(str(error))
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    if errors:
        print("\n".join(errors), file=sys.stderr)
    if errors or (warnings and args.strict):
        return 1
    print("Staged guidance checks passed" if args.staged else f"Guidance checks passed: {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

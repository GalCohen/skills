#!/usr/bin/env python3
"""Check agent aliases, Markdown paths and duplicate skill names.

Read-only unless --setup is requested. Never executes documented commands.
"""

import argparse
import json
import os
import re
import shlex
import sys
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


def legacy_links(directory, source):
    links = list(directory.iterdir())
    for link in links:
        expected = source / link.name
        # A canonical symlink could resolve through the very link we will remove.
        if (not link.is_symlink() or expected.is_symlink()
                or not expected.is_dir() or not link.samefile(expected)):
            raise ValueError(f"{link}: reconcile this entry with {expected} before setup")
    return links


def setup(root):
    # Inspect both layouts first so a skill conflict leaves the guidance untouched.
    agents, claude = root / "AGENTS.md", root / "CLAUDE.md"
    skills, aliases = root / ".agents/skills", root / ".claude/skills"
    reverse = agents.is_symlink() and os.readlink(agents) == "CLAUDE.md"
    if reverse and (claude.is_symlink() or not claude.is_file()):
        raise ValueError("AGENTS.md: reverse link needs a real CLAUDE.md")
    if not reverse and (agents.is_symlink() or (agents.exists() and not agents.is_file())):
        raise ValueError("AGENTS.md: expected a real file")
    if claude.is_symlink():
        if os.readlink(claude) != "AGENTS.md":
            raise ValueError("CLAUDE.md: unexpected symlink target")
    elif claude.exists() and (not claude.is_file() or (agents.exists() and not reverse)):
        raise ValueError("reconcile AGENTS.md and CLAUDE.md before setup")

    if skills.is_symlink() or (skills.exists() and not skills.is_dir()):
        raise ValueError(".agents/skills: expected a real directory")
    links = []
    if aliases.is_symlink():
        if os.readlink(aliases) != "../.agents/skills":
            raise ValueError(".claude/skills: unexpected symlink target")
    elif aliases.exists():
        if not aliases.is_dir():
            raise ValueError(".claude/skills: expected a directory")
        links = legacy_links(aliases, skills)

    if not claude.is_symlink() and claude.exists():
        claude.replace(agents)
    elif not agents.exists():
        agents.write_text("# Project guidance\n", encoding="utf-8")
    if not claude.is_symlink():
        claude.symlink_to("AGENTS.md")

    skills.mkdir(parents=True, exist_ok=True)
    if not any(skills.iterdir()):
        # Keep the link target present after a fresh Git checkout.
        (skills / ".gitkeep").touch()
    if not aliases.is_symlink():
        aliases.parent.mkdir(exist_ok=True)
        if aliases.exists():
            for link in links:
                link.unlink()
            aliases.rmdir()
        aliases.symlink_to("../.agents/skills", target_is_directory=True)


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
    if token.startswith("references/") and token.endswith(".md"):
        for parent in doc.parents:
            if parent == root:
                break
            if (parent / "SKILL.md").is_file():
                return parent / token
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


# Recognize simple frontmatter scalars without requiring a YAML dependency.
SKILL_NAME = re.compile(r"""name\s*:\s+(['"]?)([\w.-]+)\1(?:\s+#.*)?\s*""")


def check_skill_name(path, lines, seen):
    if not lines or lines[0].lstrip("\ufeff").rstrip() != "---":
        return
    declaration = None
    for number, line in enumerate(lines[1:], 2):
        if line.rstrip() in {"---", "..."}:
            if declaration:
                name, location = declaration
                if name in seen:
                    yield f"{location}: duplicate skill name '{name}' (first at {seen[name]})"
                else:
                    seen[name] = location
            return
        match = SKILL_NAME.fullmatch(line)
        if match:
            declaration = match[2], f"{path}:{number}"


def references(root, doc, allowed, scripts, skill_names):
    fence = None
    shell = False
    try:
        lines = doc.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError as error:
        yield f"{doc.relative_to(root)}: invalid UTF-8 at byte {error.start}"
        return
    if doc.name == "SKILL.md":
        yield from check_skill_name(doc.relative_to(root), lines, skill_names)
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


def markdown_errors(root, excluded, allowed, scripts):
    def fail(error):
        raise error

    skill_names = {}
    for folder, dirs, names in os.walk(root, onerror=fail):
        here = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in SKIP and here / d not in excluded)
        for name in sorted(names):
            doc = here / name
            if name.lower().endswith(".md") and not doc.is_symlink() and doc not in excluded:
                yield from references(root, doc, allowed, scripts, skill_names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, nargs="?", default=Path.cwd())
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--setup", action="store_true", help="create or migrate aliases before checking")
    mode.add_argument("--docs-only", action="store_true",
                      help="skip alias checks, still check Markdown and skill names")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATH",
                        help="skip a project-relative Markdown file or directory (repeatable)")
    parser.add_argument("--allow-missing", action="append", default=[], metavar="PATH",
                        help="permit one project-relative generated path (repeatable)")
    parser.add_argument("--package-scripts", action="store_true",
                        help="check documented run commands and Node/Bun entry points")
    args = parser.parse_args()
    root = args.project.resolve()
    if not root.is_dir():
        parser.error(f"project directory does not exist: {root}")
    try:
        errors = []
        scripts = None
        if args.package_scripts:
            manifest = json.loads((root / "package.json").read_text(encoding="utf-8"))
            scripts = manifest.get("scripts", {}) if isinstance(manifest, dict) else None
            if not isinstance(scripts, dict):
                raise ValueError("package.json: expected a scripts object")
        if not args.docs_only:
            for name in (".agents", ".claude"):
                parent = root / name
                if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                    raise ValueError(f"{name}: expected a real directory")
            if args.setup:
                setup(root)
            errors.extend(layout_errors(root))
        excluded = {root / path for path in args.exclude}
        excluded.add(root / ".claude/worktrees")
        allowed = {root / path for path in args.allow_missing}
        errors.extend(markdown_errors(root, excluded, allowed, scripts))
    except (OSError, ValueError) as error:
        errors = [str(error)]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Guidance checks passed: {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

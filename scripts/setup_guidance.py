#!/usr/bin/env python3
"""Create or migrate shared agent guidance once in a trusted project.

Writes files and symlinks. Review the changes before committing them.
Run check_guidance.py separately to validate the project.
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path


def legacy_links(directory, source):
    links = list(directory.iterdir())
    for link in links:
        expected = source / link.name
        # A canonical symlink could resolve through the very link we will remove.
        if (not link.is_symlink() or expected.is_symlink()
                or not expected.is_dir() or not link.samefile(expected)):
            raise ValueError(f"{link}: reconcile this entry with {expected} before setup")
    return links


def setup(root, dry_run):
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

    # Preview and apply use the same decisions, based on the initial layout.
    move = not claude.is_symlink() and claude.exists()
    if move:
        print("Move CLAUDE.md to AGENTS.md")
        if not dry_run:
            claude.replace(agents)
    elif not agents.exists():
        print("Create AGENTS.md")
        if not dry_run:
            agents.write_text("# Project guidance\n", encoding="utf-8")
    if not claude.is_symlink():
        print("Link CLAUDE.md -> AGENTS.md")
        if not dry_run:
            claude.symlink_to("AGENTS.md")

    if not skills.exists() or not any(skills.iterdir()):
        print("Create .agents/skills/.gitkeep")
        if not dry_run:
            skills.mkdir(parents=True, exist_ok=True)
            (skills / ".gitkeep").touch()
    if not aliases.is_symlink():
        for link in links:
            print(f"Remove verified alias {link.relative_to(root)}")
        if aliases.exists():
            print("Remove empty .claude/skills directory")
        print("Link .claude/skills -> ../.agents/skills")
        if not dry_run:
            aliases.parent.mkdir(exist_ok=True)
            if aliases.exists():
                for link in links:
                    link.unlink()
                aliases.rmdir()
            aliases.symlink_to("../.agents/skills", target_is_directory=True)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_settings(path):
    try:
        settings = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    if not isinstance(settings, dict) or not isinstance(settings.setdefault("hooks", {}), dict):
        raise ValueError(f"{path}: expected a settings object with a hooks object")
    groups = settings["hooks"].setdefault("SessionEnd", [])
    if not isinstance(groups, list) or any(
        not isinstance(group, dict) or not isinstance(group.get("hooks"), list)
        or any(not isinstance(handler, dict) for handler in group["hooks"])
        for group in groups
    ):
        raise ValueError(f"{path}: expected SessionEnd groups with hook arrays")
    return settings


def hook_plan(root):
    # Validate both clients before setup makes any changes to the project.
    source = Path(__file__).resolve().parent
    checker = root / ".agents/hooks/check_guidance.py"
    if checker.is_symlink() or (checker.exists() and not checker.is_file()):
        raise ValueError(f"{checker}: expected a regular file")
    content = (source / "check_guidance.py").read_bytes()
    if checker.exists():
        if checker.read_bytes() != content:
            raise ValueError(f"{checker}: review the existing checker before replacing it")
    else:
        yield checker, content

    for agent, relative in (("claude", ".claude/settings.json"), ("codex", ".codex/hooks.json")):
        path = root / relative
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"{path}: expected a regular file")
        template = source.parent / "hooks" / f"{agent}.json"
        groups = read_settings(template)["hooks"]["SessionEnd"]
        if len(groups) != 1 or len(groups[0]["hooks"]) != 1:
            raise ValueError(f"{template}: expected one SessionEnd handler")
        group = groups[0]
        command = group["hooks"][0].get("command")
        if not isinstance(command, str) or not command:
            raise ValueError(f"{template}: missing hook command")
        settings = read_settings(path) if path.exists() else {"hooks": {"SessionEnd": []}}
        groups = settings["hooks"]["SessionEnd"]
        if any(handler.get("command") == command for existing in groups for handler in existing["hooks"]):
            continue
        groups.append(group)
        yield path, (json.dumps(settings, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def install_file(path, content):
    path.parent.mkdir(exist_ok=True)
    file = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(file.name)
    try:
        with file:
            file.write(content)
        if path.exists():
            temp.chmod(path.stat().st_mode & 0o777)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="existing project directory to modify")
    parser.add_argument("--dry-run", action="store_true",
                        help="check conflicts and print proposed changes without writing")
    parser.add_argument("--install-hooks", action="store_true",
                        help="install the local checker and Claude Code and Codex SessionEnd hooks")
    args = parser.parse_args()
    root = args.project.resolve()
    if not root.is_dir():
        parser.error(f"project directory does not exist: {root}")
    try:
        parents = [".agents", ".claude"]
        if args.install_hooks:
            parents.extend([".agents/hooks", ".codex"])
        for name in parents:
            parent = root / name
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise ValueError(f"{name}: expected a real directory")
        changes = list(hook_plan(root)) if args.install_hooks else []
        setup(root, args.dry_run)
        for path, content in changes:
            print(f"{'Update' if path.exists() else 'Create'} {path.relative_to(root)}")
            if not args.dry_run:
                install_file(path, content)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print("Preview complete. No files changed." if args.dry_run else f"Guidance layout ready: {root}")
    if args.install_hooks and not args.dry_run:
        print("Review the SessionEnd commands in both clients. Use /hooks in Codex to review trust.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

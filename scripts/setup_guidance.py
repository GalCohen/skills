#!/usr/bin/env python3
"""Create or migrate shared agent guidance once in a trusted project.

Writes files and symlinks. Review the changes before committing them.
Run check_guidance.py separately to validate the project.
"""

import argparse
import os
import sys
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="existing project directory to modify")
    parser.add_argument("--dry-run", action="store_true",
                        help="check conflicts and print proposed changes without writing")
    args = parser.parse_args()
    root = args.project.resolve()
    if not root.is_dir():
        parser.error(f"project directory does not exist: {root}")
    try:
        for name in (".agents", ".claude"):
            parent = root / name
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                raise ValueError(f"{name}: expected a real directory")
        setup(root, args.dry_run)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print("Preview complete. No files changed." if args.dry_run else f"Guidance layout ready: {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

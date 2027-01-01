#!/usr/bin/env python3
"""Create or migrate shared agent guidance once in a trusted project.

Writes files and symlinks. Review the changes before committing them.
Run check_guidance.py separately to validate the project.
"""

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path
from uuid import uuid4


def legacy_links(directory, source):
    links = list(directory.iterdir())
    for link in links:
        expected = source / link.name
        # A canonical symlink could resolve through the very link we will remove.
        if (not link.is_symlink() or expected.is_symlink()
                or not expected.is_dir() or not link.samefile(expected)):
            raise ValueError(f"{link}: reconcile this entry with {expected} before setup")
    return links


def install_skills_link(aliases, skills):
    aliases.parent.mkdir(exist_ok=True)
    backup = None
    if aliases.exists():
        # Keep relative per-skill links intact until their replacement exists.
        backup = aliases.with_name(f".skills-backup-{uuid4().hex}")
        aliases.rename(backup)
    try:
        aliases.symlink_to("../.agents/skills", target_is_directory=True)
    except BaseException:
        if backup is not None:
            backup.rename(aliases)
        raise

    if backup is not None:
        for link in legacy_links(backup, skills):
            link.unlink()
        backup.rmdir()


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
        if not os.access(aliases.parent, os.W_OK | os.X_OK):
            raise PermissionError(f"{aliases.parent}: need permission to replace the skills directory")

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
        print("Link .claude/skills -> ../.agents/skills")
        for link in links:
            print(f"Remove verified alias {link.relative_to(root)}")
        if not dry_run:
            install_skills_link(aliases, skills)


def hook_plan(root):
    # Only write to this clone's default hooks directory, never a shared override.
    git = root / ".git"
    if git.is_symlink() or not git.is_dir():
        raise ValueError("--install-hooks requires the root of a primary Git checkout")
    result = subprocess.run(["git", "config", "--get", "core.hooksPath"],
                            cwd=root, stdout=subprocess.PIPE)
    if result.returncode != 1:
        raise ValueError("cannot install automatically with a custom or unreadable core.hooksPath")
    directory = git / "hooks"
    actual = subprocess.check_output(["git", "rev-parse", "--git-path", "hooks"], cwd=root, text=True)
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()) or (
            root / actual.rstrip("\n")).resolve() != directory:
        raise ValueError("expected a local .git/hooks directory")

    scripts = Path(__file__).resolve().parent
    for source in (scripts / "check_guidance.py", scripts.parent / "hooks/pre-commit"):
        target = directory / source.name
        content = source.read_bytes()
        if target.is_symlink() or (target.exists() and (
                not target.is_file() or target.read_bytes() != content)):
            raise ValueError(f"{target}: refusing to replace an existing file")
        if not target.exists() or (source.name == "pre-commit" and not os.access(target, os.X_OK)):
            yield target, content


def install_hook_file(path, content):
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        with path.open("xb") as file:
            file.write(content)
    if path.name == "pre-commit":
        path.chmod(path.stat().st_mode | 0o100)


def install_hooks(root, dry_run):
    try:
        # Check both destinations before writing either file.
        changes = list(hook_plan(root))
        for path, content in changes:
            print(f"{'Update' if path.exists() else 'Create'} {path.relative_to(root)}")
            if not dry_run:
                install_hook_file(path, content)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        checker = Path(__file__).resolve().with_name("check_guidance.py")
        command = shlex.join(["python3", str(checker), "--staged", "."])
        print(f"warning: could not install the Git pre-commit hook: {error}\n"
              "To check staged files, run this from the Git root in your existing hook. "
              "Fail the commit on error.\n"
              f"  {command}\n"
              "For multiple checks, consider a local hook with pre-commit (https://pre-commit.com/).",
              file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="existing project directory to modify")
    parser.add_argument("--dry-run", action="store_true",
                        help="check conflicts and print proposed changes without writing")
    parser.add_argument("--install-hooks", action="store_true",
                        help="try to install a Git pre-commit check, warning on hook conflicts")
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
    if args.install_hooks:
        install_hooks(root, args.dry_run)
    print("Preview complete. No files changed." if args.dry_run else f"Guidance layout ready: {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

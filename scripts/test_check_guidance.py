"""Exercise both CLIs on disposable projects, including migrations and failure cases."""

import os
import runpy
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

CHECK = Path(__file__).resolve().with_name("check_guidance.py")
SETUP = CHECK.with_name("setup_guidance.py")


class GuidanceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "project with spaces"
        self.root.mkdir()
        self.agents = self.root / "AGENTS.md"
        self.claude = self.root / "CLAUDE.md"
        self.skills = self.root / ".agents/skills"
        self.aliases = self.root / ".claude/skills"

    def check(self, *options, status=0):
        return self.run_cli(CHECK, *options, self.root, status=status)

    def setup_project(self, status=0):
        return self.run_cli(SETUP, self.root, status=status)

    def run_cli(self, script, *args, status=0):
        result = subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True, text=True, cwd=self.root,
        )
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        return result.stdout + result.stderr

    def git(self, *args, status=0):
        result = subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
             "-c", "commit.gpgsign=false", *args],
            cwd=self.root, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        return result.stdout + result.stderr

    def test_install_hooks_is_optional_repeatable_and_preview_is_read_only(self):
        self.git("init", "-q")
        hook = self.root / ".git/hooks/pre-commit"
        checker = hook.with_name("check_guidance.py")
        preview = self.run_cli(SETUP, "--install-hooks", "--dry-run", self.root)
        self.assertIn(".git/hooks/pre-commit", preview)
        self.assertFalse(self.agents.exists())
        self.setup_project()
        self.assertFalse(hook.exists())
        self.assertFalse(checker.exists())
        self.run_cli(SETUP, "--install-hooks", self.root)
        self.assertTrue(os.access(hook, os.X_OK))
        self.assertEqual(checker.read_bytes(), CHECK.read_bytes())
        self.assertNotIn(".git/hooks", self.run_cli(SETUP, "--install-hooks", self.root))

    def test_commit_checks_the_index_and_allows_explicit_bypass(self):
        self.git("init", "-q")
        self.run_cli(SETUP, "--install-hooks", self.root)
        self.agents.write_text("[guide](guide.md)")
        self.git("add", ".")
        guide = self.root / "guide.md"
        guide.write_text("still untracked")
        self.agents.write_text("unstaged fix")
        before = self.git("status", "--porcelain")
        output = self.git("commit", "-m", "broken", status=1)
        self.assertIn("AGENTS.md:1: missing or external path: guide.md", output)
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertEqual(self.agents.read_text(), "unstaged fix")
        self.git("add", "guide.md")
        self.agents.write_text("[bad](missing.md)")
        self.git("commit", "-m", "valid staged files")
        self.assertEqual(self.git("show", "HEAD:AGENTS.md"), "[guide](guide.md)")
        self.git("add", "AGENTS.md")
        guide.write_text("changed")
        self.git("commit", "-m", "only the guide", "--only", "guide.md")
        self.assertEqual(self.git("show", "HEAD:AGENTS.md"), "[guide](guide.md)")
        self.git("commit", "--no-verify", "-m", "deliberate bypass")
        self.assertIn("missing.md", self.check("--staged", status=1))

    def test_existing_hook_warns_and_preserves_both_hook_destinations(self):
        self.git("init", "-q")
        hook = self.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 0\n")
        hook.chmod(0o755)
        self.claude.write_text("keep")
        preview = self.run_cli(SETUP, "--install-hooks", "--dry-run", self.root)
        self.assertIn("warning:", preview)
        self.assertFalse(self.agents.exists())
        result = subprocess.run([sys.executable, str(SETUP), "--install-hooks", "."],
                                cwd=self.root, capture_output=True, text=True, check=True)
        self.assertIn("warning:", result.stderr)
        self.assertIn("pre-commit.com", result.stderr)
        command = next(line for line in result.stderr.splitlines() if "--staged" in line)
        self.assertEqual(shlex.split(command), ["python3", str(CHECK), "--staged", "."])
        self.assertEqual(hook.read_text(), "#!/bin/sh\nexit 0\n")
        self.assertTrue(os.access(hook, os.X_OK))
        self.assertFalse(hook.with_name("check_guidance.py").exists())
        self.assertEqual(self.agents.read_text(), "keep")
        self.check()
        self.git("add", ".")
        subprocess.run(shlex.split(command), cwd=self.root, capture_output=True, check=True)

    def test_custom_hooks_path_skips_installation_only(self):
        self.git("init", "-q")
        self.git("config", "core.hooksPath", "custom-hooks")
        self.assertIn("core.hooksPath", self.run_cli(SETUP, "--install-hooks", self.root))
        self.check()
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())
        self.assertFalse((self.root / "custom-hooks").exists())
        self.assertEqual(self.git("config", "--get", "core.hooksPath").strip(), "custom-hooks")

    def test_unavailable_hook_destinations_do_not_block_setup(self):
        self.assertIn("warning:", self.run_cli(SETUP, "--install-hooks", self.root))
        self.check()
        self.git("init", "-q")
        hook = self.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        checker = hook.with_name("check_guidance.py")
        checker.write_text("custom")
        self.assertIn("refusing", self.run_cli(SETUP, "--install-hooks", self.root))
        self.assertEqual(checker.read_text(), "custom")
        self.assertFalse(hook.exists())
        checker.unlink()
        hook.symlink_to("outside")
        self.assertIn("warning:", self.run_cli(SETUP, "--install-hooks", self.root))
        self.assertTrue(hook.is_symlink())
        self.assertFalse(checker.exists())

    def test_layout_conflicts_still_fail_before_hook_installation(self):
        self.git("init", "-q")
        self.agents.write_text("one")
        self.claude.write_text("two")
        self.assertIn("reconcile", self.run_cli(SETUP, "--install-hooks", self.root, status=1))
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())

    def test_preview_never_changes_layout(self):
        preview = self.run_cli(SETUP, "--dry-run", self.root)
        self.assertIn("Create AGENTS.md", preview)
        self.assertIn("Link .claude/skills", preview)
        self.assertEqual(list(self.root.iterdir()), [])
        self.claude.write_text("keep")
        self.agents.symlink_to("CLAUDE.md")
        self.aliases.mkdir(parents=True)
        (self.skills / "demo").mkdir(parents=True)
        link = self.aliases / "demo"
        link.symlink_to("../../.agents/skills/demo")
        preview = self.run_cli(SETUP, "--dry-run", self.root)
        self.assertIn("Move CLAUDE.md", preview)
        self.assertIn("Remove verified alias", preview)
        self.assertTrue(self.agents.is_symlink())
        self.assertTrue(link.is_symlink())
        (self.aliases / "other").mkdir()
        self.assertIn("reconcile", self.run_cli(SETUP, "--dry-run", self.root, status=1))
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.claude.read_text(), "keep")

    def test_skill_structure_and_required_metadata(self):
        demo = self.root / "skills/demo"
        demo.mkdir(parents=True)
        self.assertIn("missing SKILL.md", self.check("--docs-only", status=1))
        self.check("--docs-only", "--exclude", "skills/demo")
        manifest = demo / "SKILL.md"
        for content, error in [
            ("name: demo\ndescription: ''", "missing skill description"),
            ("name: demo\nname: demo", "duplicate frontmatter field"),
            ("name: demo\ndescription: >\n", "missing skill description"),
            ("name demo\ndescription: Hello", "malformed frontmatter"),
            ("name: 'demo\ndescription: Test", "unterminated quoted name"),
        ]:
            manifest.write_text(f"---\n{content}\n---\n")
            self.assertIn(error, self.check("--docs-only", status=1))
        manifest.write_text("---\nname: demo\ndescription: >-\n  Demo skill\n---\n")
        self.check("--docs-only", "--strict")

    def test_quoted_descriptions_distinguish_hashes_from_comments(self):
        for value in (
            "\"Use 'git' #1 for examples\"",
            """'Use "git" #1 for examples' # note""",
            r'''"Use \"git\" #1 for examples" # note''',
            "'Use ''git'' #1 for examples' # note",
            '"Example" # note',
        ):
            with self.subTest(value=value):
                (self.root / "SKILL.md").write_text(f"---\nname: demo\ndescription: {value}\n---\n")
                self.check("--docs-only", "--strict")

    def test_skill_named_build_is_checked_unless_explicitly_excluded(self):
        build = self.skills / "build"
        build.mkdir(parents=True)
        (build / "SKILL.md").write_text("missing metadata")
        (self.root / "build").mkdir()
        (self.root / "build/bad.md").write_text("[bad](missing)")
        messages = self.check("--docs-only", "--strict", status=1)
        self.assertIn(".agents/skills/build/SKILL.md:1: missing skill frontmatter", messages)
        self.check("--docs-only", "--strict", "--exclude", ".agents/skills/build")

    def test_standalone_skill_checks_resources_at_project_root(self):
        (self.root / "SKILL.md").write_text(
            "---\nname: demo\ndescription: Demo\n---\n`references/missing.md` `assets/missing.svg`")
        messages = self.check("--docs-only", "--strict", status=1)
        self.assertIn("references/missing.md", messages)
        self.assertIn("assets/missing.svg", messages)

    def test_portability_warnings_become_errors_only_in_strict_mode(self):
        demo = self.root / "skills/demo"
        demo.mkdir(parents=True)
        (demo / "SKILL.md").write_text(
            "---\nname: renamed\ndescription: Demo\n---\n`/home/example/local.txt`")
        for flags, status in [((), 0), (("--strict",), 1)]:
            output = self.check("--docs-only", *flags, status=status)
            self.assertIn("differs from folder", output)
            self.assertIn("machine-specific path", output)

    def test_skill_resources_and_broken_links(self):
        self.setup_project()
        demo = self.skills / "demo"
        demo.mkdir()
        (demo / "SKILL.md").write_text(
            "---\nname: demo\ndescription: Demo\n---\n`scripts/run.py` `assets/icon.png`")
        (demo / "loop").symlink_to("loop")
        (demo / "broken").symlink_to("gone")
        messages = self.check(status=1)
        for resource in ("scripts/run.py", "assets/icon.png", "loop:", "broken:"):
            self.assertIn(resource, messages)
        for file in (demo / "scripts/run.py", demo / "assets/icon.png"):
            file.parent.mkdir()
            file.touch()
        (demo / "loop").unlink()
        (demo / "broken").unlink()
        self.check("--strict")

    def test_setup_requires_explicit_target_and_checker_rejects_setup(self):
        self.run_cli(SETUP, status=2)
        self.check("--setup", status=2)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_setup_only_changes_layout_and_check_only_reports(self):
        self.agents.write_text("[missing](gone.md)")
        self.setup_project()
        self.assertIn("gone.md", self.run_cli(CHECK, status=1))
        self.assertEqual(self.agents.read_text(), "[missing](gone.md)")
        self.assertEqual(self.claude.readlink(), Path("AGENTS.md"))

    def test_default_is_read_only_and_setup_is_repeatable(self):
        self.assertIn("AGENTS.md", self.check(status=1))
        self.assertEqual(list(self.root.iterdir()), [])
        self.setup_project()
        self.agents.write_text("custom guidance")
        self.setup_project()
        self.check()
        self.assertEqual(self.claude.read_text(), "custom guidance")
        self.assertEqual(self.claude.readlink(), Path("AGENTS.md"))
        self.assertEqual(self.aliases.readlink(), Path("../.agents/skills"))
        self.assertTrue((self.skills / ".gitkeep").is_file())

    def test_read_only_claude_parent_preserves_aliases(self):
        (self.skills / "demo").mkdir(parents=True)
        (self.skills / "demo/SKILL.md").write_text("original")
        self.aliases.mkdir(parents=True)
        alias = self.aliases / "demo"
        alias.symlink_to("../../.agents/skills/demo")
        self.addCleanup(self.aliases.parent.chmod, 0o755)
        self.aliases.parent.chmod(0o555)
        if os.access(self.aliases.parent, os.W_OK):
            self.skipTest("current user can write to read-only directories")
        for options in [("--dry-run",), ()]:
            self.run_cli(SETUP, *options, self.root, status=1)
            self.assertEqual((alias / "SKILL.md").read_text(), "original")
            self.assertFalse(self.agents.exists())

    def test_failed_directory_link_restores_original_skill_aliases(self):
        self.agents.write_text("keep")
        self.claude.symlink_to("AGENTS.md")
        (self.skills / "demo").mkdir(parents=True)
        (self.skills / "demo/SKILL.md").write_text("original")
        self.aliases.mkdir(parents=True)
        alias = self.aliases / "demo"
        alias.symlink_to("../../.agents/skills/demo")
        install = runpy.run_path(str(SETUP))["install_skills_link"]
        with patch.object(Path, "symlink_to", side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                install(self.aliases, self.skills)
        self.assertTrue(alias.is_symlink())
        self.assertEqual((alias / "SKILL.md").read_text(), "original")
        self.assertEqual(list(self.aliases.parent.iterdir()), [self.aliases])

    def test_reverse_link_and_per_skill_aliases(self):
        self.claude.write_bytes(b"original\r\n")
        self.agents.symlink_to("CLAUDE.md")
        self.aliases.mkdir(parents=True)
        for name in ("one", "two"):
            skill = self.skills / name
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(name)
            (self.aliases / name).symlink_to("../../.agents/skills/" + name)
        self.assertIn(".claude/skills", self.check(status=1))
        self.setup_project()
        self.assertFalse(self.agents.is_symlink())
        self.assertEqual(self.agents.read_bytes(), b"original\r\n")
        self.assertTrue(self.aliases.is_symlink())
        for name in ("one", "two"):
            self.assertEqual((self.aliases / name / "SKILL.md").read_text(), name)
        (self.skills / "future").mkdir()
        self.assertTrue((self.aliases / "future").is_dir())

    def test_claude_only_and_conflicting_guidance(self):
        self.claude.write_text("keep")
        self.agents.write_text("separate")
        self.assertIn("reconcile", self.setup_project(status=1))
        self.assertEqual(self.agents.read_text(), "separate")
        self.assertEqual(self.claude.read_text(), "keep")
        self.agents.unlink()
        self.setup_project()
        self.assertEqual(self.agents.read_text(), "keep")

    def test_conflicting_skills_stop_setup_before_any_edits(self):
        self.claude.write_text("original")
        self.aliases.mkdir(parents=True)
        unique = self.aliases / "local"
        unique.mkdir()
        (unique / "SKILL.md").write_text("unique")
        self.assertIn("reconcile", self.setup_project(status=1))
        self.assertFalse(self.agents.exists())
        self.assertFalse(self.claude.is_symlink())
        self.assertEqual((unique / "SKILL.md").read_text(), "unique")

    def test_canonical_skill_cannot_depend_on_legacy_link(self):
        self.skills.mkdir(parents=True)
        self.aliases.mkdir(parents=True)
        shared = self.root / "shared"
        shared.mkdir()
        (shared / "SKILL.md").write_text("keep")
        (self.aliases / "demo").symlink_to("../../shared")
        (self.skills / "demo").symlink_to("../../.claude/skills/demo")
        self.assertIn("reconcile", self.setup_project(status=1))
        self.assertFalse(self.agents.exists())
        self.assertFalse(self.aliases.is_symlink())
        for directory in (self.skills, self.aliases):
            self.assertEqual((directory / "demo/SKILL.md").read_text(), "keep")

    def test_wrong_skill_target_preserves_links_and_guidance(self):
        self.claude.write_text("original")
        self.aliases.mkdir(parents=True)
        for name in ("one", "two"):
            (self.skills / name).mkdir(parents=True)
        link = self.aliases / "one"
        link.symlink_to("../../.agents/skills/two")
        self.assertIn("reconcile", self.setup_project(status=1))
        self.assertEqual(link.readlink(), Path("../../.agents/skills/two"))
        self.assertFalse(self.agents.exists())
        self.assertFalse(self.claude.is_symlink())
        self.assertEqual(self.claude.read_text(), "original")

    def test_wrong_skills_alias_is_preserved(self):
        self.aliases.parent.mkdir()
        self.aliases.symlink_to("../other")
        self.assertIn("unexpected", self.setup_project(status=1))
        self.assertEqual(self.aliases.readlink(), Path("../other"))
        self.assertFalse(self.agents.exists())

    def test_symlinked_skills_source_is_rejected(self):
        self.skills.parent.mkdir()
        (self.root / "shared").mkdir()
        self.skills.symlink_to("../shared")
        self.assertIn("real directory", self.setup_project(status=1))
        self.assertFalse(self.agents.exists())
        self.assertEqual(list(self.skills.iterdir()), [])

    def test_reverse_link_requires_real_guidance(self):
        self.agents.symlink_to("CLAUDE.md")
        self.assertIn("real CLAUDE.md", self.setup_project(status=1))
        self.assertEqual(self.agents.readlink(), Path("CLAUDE.md"))
        self.assertFalse(self.claude.exists())

    def test_parent_links_cannot_redirect_setup(self):
        (self.root / ".agents").symlink_to("..")
        self.assertIn(".agents", self.setup_project(status=1))
        self.assertFalse(self.agents.exists())
        self.assertFalse((self.root.parent / "skills").exists())

    def test_wrong_alias_is_preserved(self):
        self.claude.symlink_to("elsewhere.md")
        self.assertIn("unexpected", self.setup_project(status=1))
        self.assertEqual(self.claude.readlink(), Path("elsewhere.md"))
        self.assertFalse(self.agents.exists())

    def test_links_and_examples(self):
        docs = self.root / "docs"
        docs.mkdir()
        (docs / "a b.md").touch()
        (self.root / "logo(1).svg").touch()
        (docs / "guide.md").write_text(
            "[file](a%20b.md#part) [space](<a b.md>) ![image](/logo(1).svg)\n"
            "[web](https://example.org) [section](#heading) [email](mailto:a@b)\n"
            "[ref]: ../logo(1).svg\n"
            "[^1]: Some explanation here.\n"
            "`docs/a-<name>.md` `docs/*.md` `[example](missing)`\n"
            "~~~~md\n[example](missing)\n~~~\n`src/missing.py`\n~~~~\n"
        )
        self.check("--docs-only")
        (docs / "bad.md").write_text(
            "[missing](broken.md) ![image](lost.png)\n"
            "[ref]: unknown.md\n"
            "`src/missing.py:12` `./missing.txt`\n"
        )
        messages = self.check("--docs-only", status=1)
        for path in ("broken.md", "lost.png", "unknown.md", "src/missing.py:12", "./missing.txt"):
            self.assertIn(path, messages)
        self.assertIn("docs/bad.md:3:", messages)
        self.check("--docs-only", "--exclude", "docs/bad.md")

    def test_inline_backticks_do_not_hide_later_links(self):
        (self.root / "guide.md").write_text("```npm test``` runs it.\n\n[gone](missing.md)")
        self.assertIn("guide.md:3: missing or external path: missing.md",
                      self.check("--docs-only", status=1))

    def test_invalid_encoding_preserves_other_findings(self):
        (self.root / "a.md").write_text("[before](missing.md)")
        (self.root / "b.md").write_bytes(b"caf\xe9")
        (self.root / "c.md").write_text("[after](gone.md)")
        messages = self.check("--docs-only", status=1)
        for finding in ("a.md:1:", "b.md: invalid UTF-8", "c.md:1:"):
            self.assertIn(finding, messages)

    def test_skip_only_claude_worktrees(self):
        worktree = self.root / ".claude/worktrees/x"
        worktree.mkdir(parents=True)
        (worktree / "guide.md").write_text("[gone](missing.md)")
        self.check("--docs-only")
        (self.root / ".claude/guide.md").write_text("[gone](missing.md)")
        self.assertIn(".claude/guide.md:1:", self.check("--docs-only", status=1))

    def test_duplicate_skill_names_report_both_locations(self):
        self.setup_project()
        first = self.skills / "original"
        second = self.root / "skills/copy"
        first.mkdir()
        second.mkdir(parents=True)
        (first / "SKILL.md").write_text("---\nname: demo\ndescription: Original\n---\n")
        (second / "SKILL.md").write_text(
            "---\ndescription: copy\nname: 'demo' # shared\n---\n[bad](gone.md)")
        for options in ((), ("--docs-only",)):
            messages = self.check(*options, status=1)
            self.assertIn("skills/copy/SKILL.md:3: duplicate skill name", messages)
            self.assertIn("demo", messages)
            self.assertIn(".agents/skills/original/SKILL.md:2", messages)
            self.assertIn("gone.md", messages)
        self.check("--exclude", "skills/copy")
        self.check("--docs-only", "--exclude", "skills/copy/SKILL.md")

    def test_skill_names_ignore_examples_nested_fields_and_aliases(self):
        demo = self.root / "SKILL.md"
        demo.write_text('---\nname: "demo"\ndescription: Demo\n---\n')
        (self.root / "notes.md").write_text("---\nname: demo\n---\n")
        (self.root / "alias").symlink_to(".")
        for folder, contents in [
            ("nested", "---\nmetadata:\n  name: demo\n---\nname: demo"),
            ("example", "# Example\n---\nname: demo\n---"),
            ("incomplete", "---\nname: demo"),
            ("vendor", "---\nname: demo\n---"),
        ]:
            (self.root / folder).mkdir()
            (self.root / folder / "SKILL.md").write_text(contents)
        messages = self.check("--docs-only", status=1)
        self.assertNotIn("duplicate skill name", messages)
        self.assertIn("missing skill name", messages)
        self.assertIn("missing skill frontmatter", messages)
        self.assertIn("unterminated skill frontmatter", messages)
        self.assertNotIn("vendor/", messages)

    def test_missing_skill_reference_and_generated_paths(self):
        self.setup_project()
        demo = self.skills / "demo"
        demo.mkdir()
        (demo / "SKILL.md").write_text("---\nname: demo\ndescription: Demo\n---\n`references/guide.md`")
        self.assertIn("references/guide.md", self.check(status=1))
        (demo / "references").mkdir()
        guide = demo / "references/guide.md"
        guide.write_text("`references/guide.md` `docs/output.md`")
        self.assertIn("docs/output.md", self.check(status=1))
        self.check("--allow-missing", "docs/output.md")

    def test_allow_missing_is_root_relative_and_exact(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/example.md").write_text("[generated](../output.md)")
        self.check("--docs-only", "--allow-missing", "output.md")
        self.assertIn("output.md", self.check("--docs-only", "--allow-missing", "out.md", status=1))

    def test_package_commands_are_optional_and_never_executed(self):
        (self.root / "package.json").write_text('{"scripts":{"build":"touch forbidden"}}')
        (self.root / "start.mjs").touch()
        (self.root / "README.md").write_text(
            "`npm run build` and `pnpm run build` and `node start.mjs`\n"
            "`npm run --silent build`\n"
            "~~~bash\nyarn run build\nbun run build\nbun run ./start.mjs\n~~~\n"
            "~~~ts\nnpm run bogus\n~~~\n"
            "`bun run scripts/<name>.ts` and `npm run <name>`\n"
        )
        self.check("--docs-only", "--package-scripts")
        self.assertFalse((self.root / "forbidden").exists())
        (self.root / "README.md").write_text(
            "`npm run typo`\n~~~sh\nbun run gone.ts\nnode missing.cjs\n~~~"
        )
        self.check("--docs-only")
        messages = self.check("--docs-only", "--package-scripts", status=1)
        for name in ("typo", "gone.ts", "missing.cjs"):
            self.assertIn(name, messages)

    def test_looping_entry_point_does_not_abort_scan(self):
        (self.root / "package.json").write_text("{}")
        (self.root / "loop.js").symlink_to("loop.js")
        (self.root / "README.md").write_text("`node loop.js`\n[bad](gone.md)")
        messages = self.check("--docs-only", "--package-scripts", status=1)
        self.assertIn("missing or external entry point: loop.js", messages)
        self.assertIn("gone.md", messages)

    def test_existing_external_targets_are_rejected(self):
        (self.root.parent / "outside.md").touch()
        (self.root / "link").symlink_to("../outside.md")
        (self.root / "README.md").write_text("[escape](../outside.md) [alias](link)")
        messages = self.check("--docs-only", status=1)
        self.assertIn("outside.md", messages)
        self.assertIn("path: link", messages)


if __name__ == "__main__":
    unittest.main()

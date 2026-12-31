"""Exercise the CLI on disposable projects, including migrations and failure cases."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().with_name("check_guidance.py")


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
        result = subprocess.run(
            [sys.executable, str(CHECK), *options, str(self.root)],
            capture_output=True, text=True, cwd=self.root,
        )
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        return result.stderr

    def test_default_is_read_only_and_setup_is_repeatable(self):
        self.assertIn("AGENTS.md", self.check(status=1))
        self.assertEqual(list(self.root.iterdir()), [])
        self.check("--setup")
        self.agents.write_text("custom guidance")
        self.check("--setup")
        self.check()
        self.assertEqual(self.claude.read_text(), "custom guidance")
        self.assertEqual(self.claude.readlink(), Path("AGENTS.md"))
        self.assertEqual(self.aliases.readlink(), Path("../.agents/skills"))
        self.assertTrue((self.skills / ".gitkeep").is_file())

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
        self.check("--setup")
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
        self.assertIn("reconcile", self.check("--setup", status=1))
        self.assertEqual(self.agents.read_text(), "separate")
        self.assertEqual(self.claude.read_text(), "keep")
        self.agents.unlink()
        self.check("--setup")
        self.assertEqual(self.agents.read_text(), "keep")

    def test_conflicting_skills_stop_setup_before_any_edits(self):
        self.claude.write_text("original")
        self.aliases.mkdir(parents=True)
        unique = self.aliases / "local"
        unique.mkdir()
        (unique / "SKILL.md").write_text("unique")
        self.assertIn("reconcile", self.check("--setup", status=1))
        self.assertFalse(self.agents.exists())
        self.assertFalse(self.claude.is_symlink())
        self.assertEqual((unique / "SKILL.md").read_text(), "unique")

    def test_parent_links_cannot_redirect_setup(self):
        (self.root / ".agents").symlink_to("..")
        self.assertIn(".agents", self.check("--setup", status=1))
        self.assertFalse(self.agents.exists())
        self.assertFalse((self.root.parent / "skills").exists())

    def test_wrong_alias_is_preserved(self):
        self.claude.symlink_to("elsewhere.md")
        self.assertIn("unexpected", self.check("--setup", status=1))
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

    def test_missing_skill_reference_and_generated_paths(self):
        self.check("--setup")
        demo = self.skills / "demo"
        demo.mkdir()
        (demo / "SKILL.md").write_text("`references/guide.md`")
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

    def test_existing_external_targets_are_rejected(self):
        (self.root.parent / "outside.md").touch()
        (self.root / "link").symlink_to("../outside.md")
        (self.root / "README.md").write_text("[escape](../outside.md) [alias](link)")
        messages = self.check("--docs-only", status=1)
        self.assertIn("outside.md", messages)
        self.assertIn("path: link", messages)


if __name__ == "__main__":
    unittest.main()

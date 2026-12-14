import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest


HOOK = Path(__file__).resolve().parents[1] / "binaries" / "prepare-commit-msg"
LEGACY_HOOK_REV = "d8c8002b2ec4b5c385883323a3ec94d7513a9601"
LEGACY_PREPROCESS = (
    "lambda x: ' '.join([l.strip() for l in x.splitlines() if l.strip()])"
    ".replace('https://redmine.risclog.de/issues/', '#')"
)


class ChangelogHookTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self.env.update(
            HOME=str(self.root),
            XDG_CONFIG_HOME=str(self.root / "config"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_EDITOR="true",
        )
        self.git("init", "--template=")
        (self.repo / ".git/hooks").mkdir()
        self.git("config", "user.name", "Hook Test")
        self.git("config", "user.email", "hook@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.stage("CHANGES.rst", "Existing\n")
        self.git("commit", "-m", "Initial")
        if rendered_config := os.environ.get("CHANGELOG_TEST_GIT_CONFIG"):
            shutil.copyfile(rendered_config, self.root / ".gitconfig")
        else:
            self.git("config", "--global", "changelog.filename", "CHANGES.rst")
            self.git("config", "--global", "changelog.preprocess", LEGACY_PREPROCESS)
            for event in ("pre-commit", "prepare-commit-msg"):
                self.git(
                    "config", "--global", "--add", "hook.risclog-changelog.event", event,
                )
            self.git(
                "config", "--global", "hook.risclog-changelog.command",
                shlex.join([sys.executable, str(HOOK), "--migrate-local-legacy"]),
            )

    def git(self, *args, check=True):
        return subprocess.run(
            ["git", *args], cwd=self.repo, env=self.env,
            capture_output=True, text=True, check=check,
        )

    def stage(self, filename, content):
        (self.repo / filename).write_text(content)
        self.git("--literal-pathspecs", "add", "--", filename)

    def stage_changelog(self):
        self.stage(
            "CHANGES.rst",
            "Existing\n\n- Fix https://redmine.risclog.de/issues/46937\n"
            "  with continuation.\n",
        )

    def commit(self, *args):
        self.git("commit", *args)
        return self.git("log", "-1", "--format=%B").stdout.strip()

    def run_hook(self, *sources, check=True):
        message = self.repo / "message"
        message.write_text("\n# Original comment\n")
        result = self.git(
            "hook", "run", "prepare-commit-msg", "--", str(message),
            *sources, check=check,
        )
        return result, message.read_text()

    def test_existing_repository_without_local_hook(self):
        self.assertFalse((self.repo / ".git/hooks/prepare-commit-msg").exists())
        self.stage_changelog()
        self.assertEqual(self.commit(), "Fix #46937 with continuation.")

    def test_template_symlink_and_updated_copy_are_idempotent(self):
        for kind in ("symlink", "copy"):
            with self.subTest(kind=kind):
                local_hook = self.repo / ".git/hooks/prepare-commit-msg"
                if kind == "symlink":
                    template = self.root / "template/hooks"
                    template.mkdir(parents=True)
                    (template / "prepare-commit-msg").symlink_to(HOOK)
                    self.git("init", "--template=" + str(template.parent))
                    self.assertTrue(local_hook.is_symlink())
                else:
                    shutil.copy2(HOOK, local_hook)
                self.stage_changelog()
                _, message = self.run_hook()
                self.assertEqual(
                    message,
                    "Fix #46937 with continuation.\n# Original comment\n",
                )
                local_hook.unlink()

    def test_other_hooks_and_custom_prepare_hook_still_run(self):
        hooks = self.repo / ".git/hooks"
        for event in ("pre-commit", "prepare-commit-msg"):
            hook = hooks / event
            hook.write_text(f"#!/bin/sh\nprintf '{event}\\n' >> events\n")
            hook.chmod(0o755)
        self.git("config", "--global", "hook.other.event", "prepare-commit-msg")
        self.git(
            "config", "--global", "hook.other.command",
            "printf 'configured\\n' >> events; :",
        )
        self.stage_changelog()
        self.assertEqual(self.commit(), "Fix #46937 with continuation.")
        self.assertEqual(
            (self.repo / "events").read_text().splitlines(),
            ["pre-commit", "configured", "prepare-commit-msg"],
        )

    def test_same_size_custom_hook_is_not_moved(self):
        self.stage_changelog()
        local_hook = self.repo / ".git/hooks/prepare-commit-msg"
        size = len(self.install_legacy_hook(local_hook))
        custom = b"#!/bin/sh\nprintf custom > custom-ran\n#".ljust(size - 1) + b"\n"
        local_hook.write_bytes(custom)

        self.assertEqual(self.commit(), "Fix #46937 with continuation.")
        self.assertEqual(local_hook.read_bytes(), custom)
        self.assertEqual((self.repo / "custom-ran").read_text(), "custom")

    def install_legacy_hook(self, path, mode=0o755):
        path.write_bytes(subprocess.check_output(
            ["git", "show", f"{LEGACY_HOOK_REV}:binaries/prepare-commit-msg"],
            cwd=HOOK.parent, env=self.env,
        ))
        path.chmod(mode)
        return path.read_bytes()

    def test_legacy_copy_is_backed_up_before_first_commit(self):
        self.stage_changelog()
        local_hook = self.repo / ".git/hooks/prepare-commit-msg"
        previous_backup = local_hook.with_name("prepare-commit-msg.legacy-previous")
        previous_backup.write_text("existing backup")
        fixture = self.install_legacy_hook(local_hook)

        self.assertEqual(self.commit(), "Fix #46937 with continuation.")
        self.assertFalse(local_hook.exists())
        backup, = set(local_hook.parent.glob("prepare-commit-msg.legacy-*")) - {previous_backup}
        self.assertEqual(backup.read_bytes(), fixture)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o755)
        self.assertEqual(previous_backup.read_text(), "existing backup")

    def test_only_effective_executable_legacy_hook_is_moved(self):
        self.stage_changelog()
        inactive = self.repo / ".git/hooks/prepare-commit-msg"
        fixture = self.install_legacy_hook(inactive)
        hooks = self.repo / "custom hooks"
        hooks.mkdir()
        self.git("config", "core.hooksPath", "custom hooks")
        target = hooks / "legacy-source"
        target.write_bytes(fixture)
        target.chmod(0o644)
        custom_hook = hooks / inactive.name
        custom_hook.symlink_to(target.name)

        _, message = self.run_hook()
        self.assertTrue(custom_hook.is_symlink())
        self.assertEqual(message, "Fix #46937 with continuation.\n# Original comment\n")

        target.chmod(0o755)
        self.assertEqual(self.commit(), "Fix #46937 with continuation.")
        self.assertEqual(inactive.read_bytes(), fixture)
        self.assertFalse(custom_hook.is_symlink())
        backup, = hooks.glob("prepare-commit-msg.legacy-*")
        self.assertTrue(backup.is_symlink())
        self.assertEqual(backup.readlink(), Path(target.name))
        self.assertEqual(target.read_bytes(), fixture)

    def test_no_verify_backs_up_legacy_before_asking_for_retry(self):
        self.stage_changelog()
        local_hook = self.repo / ".git/hooks/prepare-commit-msg"
        fixture = self.install_legacy_hook(local_hook)

        result = self.git("commit", "--no-verify", "-m", "Explicit", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("retry the commit", result.stderr)
        self.assertFalse(local_hook.exists())
        backup, = local_hook.parent.glob("prepare-commit-msg.legacy-*")
        self.assertEqual(backup.read_bytes(), fixture)
        self.assertEqual(self.commit("--no-verify", "-m", "Explicit"), "Explicit")

    def test_external_hooks_directory_requires_manual_migration(self):
        self.stage_changelog()
        hooks = self.root / "shared-hooks"
        hooks.mkdir()
        local_hook = hooks / "prepare-commit-msg"
        fixture = self.install_legacy_hook(local_hook)
        self.git("config", "core.hooksPath", str(hooks))

        result = self.git("commit", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("manually; it is outside this repository", result.stderr)
        self.assertEqual(list(hooks.iterdir()), [local_hook])
        self.assertEqual(local_hook.read_bytes(), fixture)

    def test_existing_hooks_path_is_preserved(self):
        hooks = self.repo / "custom-hooks"
        hooks.mkdir()
        hook = hooks / "prepare-commit-msg"
        hook.write_text("#!/bin/sh\nprintf custom > custom-ran\n")
        hook.chmod(0o755)
        self.git("config", "core.hooksPath", str(hooks))
        self.stage_changelog()
        self.assertEqual(self.commit(), "Fix #46937 with continuation.")
        self.assertEqual((self.repo / "custom-ran").read_text(), "custom")

    def test_explicit_messages_are_unchanged(self):
        self.stage_changelog()
        self.assertEqual(self.commit("-m", "Explicit"), "Explicit")
        self.stage("CHANGES.rst", "Existing\n- Another change\n")
        (self.repo / "explicit").write_text("From file\n")
        self.assertEqual(self.commit("-F", "explicit"), "From file")

    def test_other_message_sources_are_unchanged(self):
        self.stage_changelog()
        for source in ("message", "template", "merge", "squash", "commit"):
            with self.subTest(source=source):
                _, message = self.run_hook(source)
                self.assertEqual(message, "\n# Original comment\n")

    def test_unstaged_or_absent_changelog_does_not_change_message(self):
        (self.repo / "CHANGES.rst").write_text("Existing\n- Unstaged\n")
        _, message = self.run_hook()
        self.assertEqual(message, "\n# Original comment\n")
        self.git("config", "changelog.filename", "missing")
        _, message = self.run_hook()
        self.assertEqual(message, "\n# Original comment\n")

    def test_filename_is_literal_data(self):
        for filename in ("--output=owned", "changes; touch owned", ":(glob)*"):
            with self.subTest(filename=filename):
                self.stage(filename, "- Literal file\n")
                self.git("config", "changelog.filename", filename)
                _, message = self.run_hook()
                self.assertEqual(message, "Literal file\n# Original comment\n")
                self.assertFalse((self.repo / "owned").exists())

    def test_preprocess_is_data(self):
        self.stage_changelog()
        self.git(
            "config", "changelog.preprocess",
            "__import__('pathlib').Path('owned').touch()",
        )
        result, message = self.run_hook(check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported changelog.preprocess", result.stderr)
        self.assertEqual(message, "\n# Original comment\n")
        self.assertFalse((self.repo / "owned").exists())

    def test_diff_helpers_are_not_executed(self):
        self.stage_changelog()
        self.stage(".gitattributes", "CHANGES.rst diff=unsafe\n")
        self.git("config", "diff.external", "touch owned")
        self.git("config", "diff.unsafe.command", "touch owned")
        self.git("config", "diff.unsafe.textconv", "touch owned")
        self.env["GIT_EXTERNAL_DIFF"] = "touch owned"
        _, message = self.run_hook()
        self.assertEqual(message, "Fix #46937 with continuation.\n# Original comment\n")
        self.assertFalse((self.repo / "owned").exists())

    def test_multiline_default_and_plus_prefixed_addition(self):
        self.git("config", "--global", "--unset", "changelog.preprocess")
        self.stage("CHANGES.rst", "Existing\n- First\n  continuation\n+++literal\n")
        _, message = self.run_hook()
        self.assertEqual(
            message, "First\ncontinuation\n+++literal\n# Original comment\n",
        )

    def test_git_errors_are_not_treated_as_missing_config(self):
        self.stage_changelog()
        with (self.repo / ".git/config").open("a") as config:
            config.write("\n[invalid\n")
        message = self.repo / "message"
        message.write_text("unchanged")
        result = subprocess.run(
            [sys.executable, str(HOOK), str(message)],
            cwd=self.repo, env=self.env, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("prepare-commit-msg:", result.stderr)
        self.assertEqual(message.read_text(), "unchanged")

    def test_diff_errors_leave_message_unchanged(self):
        broken_index = self.repo / "broken-index"
        broken_index.write_text("invalid index")
        self.env["GIT_INDEX_FILE"] = str(broken_index)
        result, message = self.run_hook(check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("prepare-commit-msg:", result.stderr)
        self.assertEqual(message, "\n# Original comment\n")


if __name__ == "__main__":
    unittest.main()

"""Tests for the `afk` hook, run as a command with the hook's JSON on stdin, as Claude Code does.

Each test runs in a temporary git repo, with a temporary HOME.
Run from this folder: python3 -m unittest test_afk
"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class HookCase(unittest.TestCase):
    """A temporary git repo as the session's working directory, and a temporary HOME.

    The test class sets `HOOK`, the name of the hook it runs from this folder.
    """

    HOOK = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.repo = self.tmp / "project"
        self.repo.mkdir()
        # Neither the machine's git config nor a git hook running the suite reaches the repo.
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, HOME=str(self.home))
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, env=self.env)

    def run_hook(self, stdin):
        """Runs the hook in the repo with `stdin` as its input."""
        return subprocess.run(
            [str(HERE / self.HOOK)], input=stdin, cwd=self.repo, capture_output=True, text=True, env=self.env
        )

    def hook(self, event, **fields):
        """Runs the hook on `event`, with the common fields and `fields` as its input."""
        payload = {
            "session_id": "test",
            "transcript_path": str(self.home / "transcript.jsonl"),
            "cwd": str(self.repo),
            "permission_mode": "default",
            "hook_event_name": event,
            **fields,
        }
        return self.run_hook(json.dumps(payload))

    def assertSilent(self, result):
        """The hook let everything through: exit 0, nothing printed."""
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

    def assertDenied(self, result):
        """The hook denied the tool call, in the PreToolUse decision format. Returns the reason."""
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "deny")
        return output["permissionDecisionReason"]

    def prompt(self, text, **fields):
        """Runs the hook on a UserPromptSubmit of `text`."""
        return self.hook("UserPromptSubmit", prompt=text, prompt_id="p1", **fields)


REPORT_TEMPLATE = """# AFK report: main, 2026-11-22

**Status:** {status}
Away rules: ~/.claude/skills/afk/SKILL.md

## Decisions taken for you
- Kept the old name: the spec does not say. Undo: rename it.

## Left for you
- Approve the branch.
"""


class Afk(HookCase):
    """The `afk` hook, wired on UserPromptSubmit, PreToolUse on AskUserQuestion and Stop."""

    HOOK = "afk"

    def write_report(self, status):
        (self.repo / "AFK-REPORT.md").write_text(REPORT_TEMPLATE.format(status=status))

    def status(self):
        lines = (self.repo / "AFK-REPORT.md").read_text().splitlines()
        return next(line for line in lines if line.startswith("**Status:**"))

    def ask(self, **fields):
        question = {"question": "Which one?", "header": "Pick", "options": [], "multiSelect": False}
        return self.hook(
            "PreToolUse",
            tool_name="AskUserQuestion",
            tool_input={"questions": [question]},
            tool_use_id="toolu_test",
            **fields,
        )

    def stop(self, active=False, **fields):
        fields = {"last_assistant_message": "Done.", "background_tasks": [], "session_crons": [], **fields}
        return self.hook("Stop", stop_hook_active=active, **fields)

    def test_with_a_running_report_a_question_is_denied_and_stop_is_blocked_with_their_reasons(self):
        self.write_report("running")

        self.assertEqual(
            self.assertDenied(self.ask()),
            "the user is away (/afk): decide by the away rules and log the decision",
        )

        result = self.stop()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {"decision": "block", "reason": "AFK-REPORT.md still says running: finish the report"},
        )

    def test_the_report_is_found_at_the_repo_root_from_a_subfolder(self):
        self.write_report("running")
        subfolder = self.repo / "a" / "b"
        subfolder.mkdir(parents=True)
        self.assertEqual(json.loads(self.stop(cwd=str(subfolder)).stdout)["decision"], "block")

    def test_stop_goes_through_when_a_stop_hook_is_already_active(self):
        self.write_report("running")
        self.assertSilent(self.stop(active=True))
        self.assertEqual(self.status(), "**Status:** running")

    def test_stop_goes_through_while_background_work_will_wake_the_turn(self):
        self.write_report("running")
        task = {"id": "a1", "type": "subagent", "status": "running", "description": "Task 01", "agent_type": "claude"}
        self.assertSilent(self.stop(background_tasks=[task]))

    def test_stop_goes_through_when_background_work_is_not_a_list(self):
        self.write_report("running")
        for odd in ["a1", None, {"id": "a1"}]:
            with self.subTest(background_tasks=odd):
                self.assertSilent(self.stop(background_tasks=odd))

    def test_stop_is_blocked_with_an_empty_or_missing_list_of_background_work(self):
        self.write_report("running")
        no_list = self.hook("Stop", stop_hook_active=False, last_assistant_message="Done.")
        for result in [self.stop(background_tasks=[]), no_list]:
            self.assertEqual(json.loads(result.stdout)["decision"], "block")

    def test_a_prompt_turns_running_into_interrupted_after_which_the_other_hooks_let_everything_through(self):
        self.write_report("running")
        self.assertSilent(self.prompt("I'm back, what happened?"))
        self.assertEqual(self.status(), "**Status:** interrupted")
        self.assertIn("## Decisions taken for you", (self.repo / "AFK-REPORT.md").read_text())
        self.assertSilent(self.ask())
        self.assertSilent(self.stop())

    def test_a_message_claude_code_sends_on_its_own_leaves_the_report_running(self):
        self.write_report("running")
        for text in [
            "<task-notification>\n<task-id>b1</task-id>\n<status>completed</status>\n</task-notification>",
            'Another Claude session sent a message:\n<agent-message from="a1">\n[Subagent hand-back] Done.',
        ]:
            with self.subTest(text=text[:20]):
                self.assertSilent(self.prompt(text))
                self.assertEqual(self.status(), "**Status:** running")

    def test_with_no_report_the_three_hooks_do_nothing(self):
        self.assertSilent(self.prompt("hello"))
        self.assertSilent(self.ask())
        self.assertSilent(self.stop())
        self.assertFalse((self.repo / "AFK-REPORT.md").exists())

    def test_with_a_finished_report_the_three_hooks_do_nothing(self):
        for status in ["done", "interrupted"]:
            with self.subTest(status=status):
                self.write_report(status)
                self.assertSilent(self.prompt("hello"))
                self.assertSilent(self.ask())
                self.assertSilent(self.stop())
                self.assertEqual(self.status(), f"**Status:** {status}")

    def test_unexpected_input_lets_everything_through(self):
        self.write_report("running")
        outside = self.tmp / "outside"
        outside.mkdir()
        for result in [
            self.stop(cwd=str(outside)),
            self.stop(cwd=str(self.tmp / "missing")),
            self.ask(cwd=None),
            self.hook("PostToolUse", tool_name="AskUserQuestion"),
        ]:
            self.assertSilent(result)
        for stdin in ["", "not json", "[]"]:
            with self.subTest(stdin=stdin):
                self.assertSilent(self.run_hook(stdin))
        self.assertEqual(self.status(), "**Status:** running")


if __name__ == "__main__":
    unittest.main()

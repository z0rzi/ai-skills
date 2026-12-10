"""Tests for the `draw-sketches` hook, run as a command with the hook's JSON on stdin, as Claude Code does.

Each test runs in a temporary git repo, with a temporary HOME.
Run from this folder: python3 -m unittest test_draw_sketches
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


ROUND = """Two questions on the report.

👀 🔥 **Q4** - **Prices**: A client opens the report at 14:05. What do they see?

➡️ The new price

> 👀 📝 **4a. The report rebuilds at night**
> It is cheaper.

---

🏷️ **Q5** - **Name**: What is it called?"""

BIG_PICTURE = "\n\n👀 **Big picture**: redrawn with your last answers."


class DrawSketches(HookCase):
    """The `draw-sketches` hook, wired on Stop by the `sketching` skill."""

    HOOK = "draw-sketches"

    def stop(self, message, active=False):
        return self.hook("Stop", stop_hook_active=active, last_assistant_message=message, background_tasks=[])

    def assertContinued(self, result):
        """The hook continued the turn, without an error. Returns what it tells the griller."""
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "Stop")
        return output["additionalContext"]

    def test_a_round_that_announces_the_big_picture_has_its_drawer_started(self):
        for message in ["🔥 **Q5** - **Its name?**" + BIG_PICTURE, ROUND + BIG_PICTURE]:
            with self.subTest(message=message[:20]):
                self.assertEqual(self.assertContinued(self.stop(message)), "Start the drawer.")

    def test_a_round_with_eyes_on_its_question_lines_only_ends_the_turn(self):
        self.assertSilent(self.stop(ROUND))

    def test_a_message_with_no_big_picture_coming_ends_the_turn(self):
        for message in [
            (ROUND + BIG_PICTURE).replace("👀 ", ""),
            "The Big picture is on the page. Q4 👀 got none.",
            "I'll keep 👀 on **3 files**.",
            "The **Big picture** is up to date.",
            "",
        ]:
            with self.subTest(message=message[:20]):
                self.assertSilent(self.stop(message))

    def record(self, *attachments):
        """Writes the transcript: what Claude Code records of a hook's request or a message mid-turn."""
        entries = [{"type": "attachment", "attachment": attachment} for attachment in attachments]
        lines = [json.dumps(entry, ensure_ascii=False) + "\n" for entry in [*entries, {"type": "last-prompt"}]]
        (self.home / "transcript.jsonl").write_text("".join(lines), encoding="utf-8")

    def test_a_turn_already_continued_goes_on_again_only_if_the_user_answered_since(self):
        announced = ROUND + BIG_PICTURE
        asked = {"type": "hook_additional_context", "content": [self.assertContinued(self.stop(announced))]}
        answer = {"type": "queued_command", "commandMode": "prompt", "prompt": "Q4: show me\u2028with other amounts"}
        report = {"type": "queued_command", "commandMode": "task-notification", "prompt": "<task-notification>"}

        self.record(answer, asked)
        self.assertSilent(self.stop(announced, active=True))

        self.record(asked, report)
        self.assertSilent(self.stop(announced, active=True))

        self.record(asked, answer)
        self.assertEqual(self.assertContinued(self.stop(announced, active=True)), "Start the drawer.")

    def test_a_turn_continued_by_another_hook_still_gets_its_drawer(self):
        self.record({"type": "hook_additional_context", "content": ["Finish the report."]})
        self.assertContinued(self.stop(ROUND + BIG_PICTURE, active=True))

    def test_a_turn_already_continued_ends_when_its_transcript_cannot_be_read(self):
        self.assertSilent(self.stop(ROUND + BIG_PICTURE, active=True))

    def test_unexpected_input_ends_the_turn(self):
        self.assertSilent(self.stop(None))
        self.assertSilent(self.hook("Stop", stop_hook_active=False))
        for stdin in ["", "not json", "[]"]:
            with self.subTest(stdin=stdin):
                self.assertSilent(self.run_hook(stdin))


if __name__ == "__main__":
    unittest.main()

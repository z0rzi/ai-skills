"""Tests for the `tickets` script, run as a command against a Tracker in temporary git repos.

Run from this folder: python3 -m unittest
"""

import datetime
import os
import random
import re
import runpy
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "tickets"

# The variable that seeds the draw of `tickets new`.
SEED = "TICKETS_SEED"

PROJECT_PART_PATH = "docs/agents/ticket-tracker.md"
PROJECT_PART = """\
---
areas: [map, recording]
---
# Ticket tracker
"""


def ticket(key=1, fields=None, body="", title=None):
    """The text of a Ticket: conforming by default, each argument changes one thing.

    `key` is what follows `T-` in its ID, a number or a word: 38, "ivi8".
    """
    values = {
        "category": "bug",
        "triage": "needs-triage",
        "priority": "",
        "origin": "agent",
        "filed": "2026-11-02",
        "blocked_by": "[]",
    }
    values.update(fields or {})
    lines = [f"{key}: {value}".rstrip() for key, value in values.items() if value is not None]
    heading = title if title is not None else f"# T-{key}: the map loses its position"
    return "---\n" + "\n".join(lines) + f"\n---\n{heading}\n\nWhat happens.\n{body}"


READY = {"triage": "ready-to-implement", "priority": "next"}
TO_SPEC = {**READY, "triage": "ready-to-spec"}
BRIEF = "\n## Brief\n\nMake it stay.\n\n- [ ] the position survives a restart\n"


def task(number=1, fields=None, body=None):
    """The text of a Task: conforming by default, its criterion ticked once it is `done`."""
    values = {"status": "open", "blocked_by": "[]"}
    values.update(fields or {})
    if body is None:
        body = "\n- [x] it works\n" if values["status"] == "done" else "\n- [ ] it works\n"
    lines = [f"{key}: {value}".rstrip() for key, value in values.items() if value is not None]
    return (
        "---\n"
        + "\n".join(lines)
        + f"\n---\n# {number:02d}: one step\n\n**What to build:** the step.\n{body}"
    )


SPEC = "---\ndate: 2026-11-20\ncloses: []\n---\n# Last camera\n"
# A `done` Task with a criterion left unticked, which the standard does not allow.
UNTICKED = "\n- [x] it works\n- [ ] the map opens where it was left\n"


class TrackerCase(unittest.TestCase):
    """A temporary project repo holding a project part and an empty Tracker.

    `SHAPE` says where its `docs/` is versioned, and `self.worklist` is that repo:
    - "tracked": `docs/` is a folder tracked in the project's repo;
    - "own": `docs/` is the root of its own repo, ignored by the project;
    - "linked": `docs` is an ignored link to a subfolder of a bigger repo;
    - "linked-own": `docs` is an ignored link to a repo of its own, kept elsewhere.
    """

    SHAPE = "tracked"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "project"
        # Neither the machine's git config nor a git hook running the suite reaches the repos.
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        self.env.pop(SEED, None)
        self.init(self.repo)
        self.worklist = self.lay_out()
        self.write(PROJECT_PART_PATH, PROJECT_PART)

    def init(self, path):
        path.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(path)], check=True, env=self.env)

    def lay_out(self):
        """Puts `docs/` where the shape says, and returns the repo that versions it."""
        if self.SHAPE == "tracked":
            return self.repo
        if self.SHAPE == "own":
            self.write(".gitignore", "docs\n")
            self.init(self.repo / "docs")
            return self.repo / "docs"
        self.write(".gitignore", "docs\n")
        if self.SHAPE == "linked":
            repo = self.tmp / "notes"
            docs = repo / "projects/app/docs"
            docs.mkdir(parents=True)
        else:
            repo = docs = self.tmp / "app-notes"
        self.init(repo)
        (self.repo / "docs").symlink_to(docs)
        return repo

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def tickets(self, *args, cwd=None, env=None):
        return subprocess.run(
            [str(SCRIPT), *args],
            cwd=cwd or self.repo,
            capture_output=True,
            text=True,
            env={**self.env, **(env or {})},
        )

    def new(
        self,
        title="The map loses its position",
        area="map",
        category="bug",
        origin="agent",
        seed=None,
        cwd=None,
    ):
        return self.tickets(
            *("new", "--area", area, "--category", category, "--origin", origin, title),
            cwd=cwd,
            env={SEED: seed} if seed else None,
        )

    def assertFiled(self, result, area, slug):
        """`new` filed one Ticket there, under a drawn ID. Returns its key."""
        self.assertEqual(result.returncode, 0, result.stderr)
        path = rf"docs/tickets/{area}/T-([a-z]{{3,4}}[1-9][0-9]?)-{slug}\.md\n"
        self.assertRegex(result.stdout, rf"\A{path}\Z")
        self.assertTrue(self.exists(result.stdout.strip()))
        return re.fullmatch(path, result.stdout).group(1)

    def git(self, *args, date=None, repo=None, check=True):
        """Runs git in the project's repo, or in `repo`."""
        env = dict(self.env)
        if date:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
        return subprocess.run(
            ["git", "-C", str(repo or self.repo), *identity, *args],
            check=check,
            capture_output=True,
            text=True,
            env=env,
        )

    def commit(self, message="work", date=None):
        """Commits everything, in the project's repo and in the Worklist repo."""
        for repo in dict.fromkeys([self.repo, self.worklist]):
            self.git("add", "-A", repo=repo)
            self.git("commit", "-q", "--allow-empty", "-m", message, date=date, repo=repo)

    def commit_work(self, name="more", repo=None):
        """One commit adding a file, in the project's repo or in `repo`: work to merge."""
        folder = repo or self.repo
        (folder / f"{name}.txt").write_text(f"{name}\n")
        self.git("add", f"{name}.txt", repo=folder)
        self.git("commit", "-q", "-m", name, repo=folder)

    def exists(self, path):
        return (self.repo / path).exists()


class NewTest(TrackerCase):
    def test_writes_the_ticket_under_its_area_and_prints_its_path(self):
        result = self.new("The map loses its position", area="map")

        key = self.assertFiled(result, "map", "the-map-loses-its-position")
        text = (self.repo / result.stdout.strip()).read_text()
        self.assertIn(f"\n# T-{key}: The map loses its position\n", text)

    def test_leaves_nothing_but_the_ticket(self):
        result = self.new()

        files = [path for path in (self.repo / "docs/tickets").rglob("*") if path.is_file()]
        self.assertEqual(files, [self.repo / result.stdout.strip()])

    def test_the_new_ticket_has_the_needs_triage_label_and_what_was_given(self):
        result = self.new(category="enhancement", origin="owner")

        text = (self.repo / result.stdout.strip()).read_text()
        frontmatter = text.split("---\n")[1].splitlines()
        self.assertIn("triage: needs-triage", frontmatter)
        self.assertIn("category: enhancement", frontmatter)
        self.assertIn("origin: owner", frontmatter)
        self.assertIn(f"filed: {datetime.date.today().isoformat()}", frontmatter)
        self.assertNotIn("size", [line.split(":")[0] for line in frontmatter])
        self.assertIn("priority:", frontmatter)
        self.assertIn("blocked_by: []", frontmatter)

    def test_an_idea_is_filed_at_priority_later(self):
        result = self.new(category="idea")

        text = (self.repo / result.stdout.strip()).read_text()
        self.assertIn("\npriority: later\n", text)

    def test_the_same_seed_files_the_same_id_in_two_identical_trackers(self):
        first = self.new(seed="7").stdout
        (self.repo / first.strip()).unlink()

        self.assertEqual(self.new(seed="7").stdout, first)

    def test_with_no_seed_two_runs_file_two_ids(self):
        # An ID given back by chance here is as rare as once in 1,600,000 runs of the suite.
        first = self.new().stdout
        (self.repo / first.strip()).unlink()

        self.assertNotEqual(self.new().stdout, first)

    def test_the_same_seed_twice_in_one_tracker_files_two_ids(self):
        first = self.assertFiled(self.new("First", seed="7"), "map", "first")
        second = self.assertFiled(self.new("Second", seed="7"), "map", "second")

        self.assertNotEqual(first, second)

    def test_an_id_is_drawn_again_wherever_its_ticket_is(self):
        drawn = self.new(seed="7")
        key = self.assertFiled(drawn, "map", "the-map-loses-its-position")
        (self.repo / drawn.stdout.strip()).unlink()

        for case, area, fields in [
            ("rejected", "map", {"triage": "rejected"}),
            ("in another Area", "recording", {}),
        ]:
            with self.subTest(case):
                holder = self.write(f"docs/tickets/{area}/T-{key}-other.md", ticket(key, fields))
                result = self.new(seed="7")

                other = self.assertFiled(result, "map", "the-map-loses-its-position")
                self.assertNotEqual(other, key)
                holder.unlink()
                (self.repo / result.stdout.strip()).unlink()

    def test_never_writes_over_what_has_the_ticket_s_path(self):
        first = self.new(seed="7").stdout.strip()
        # A link to nothing is no Ticket file, and writing to it would create its target.
        target = self.tmp / "elsewhere.md"
        (self.repo / first).unlink()
        (self.repo / first).symlink_to(target)

        second = self.new(seed="7")

        self.assertFiled(second, "map", "the-map-loses-its-position")
        self.assertNotEqual(second.stdout.strip(), first)
        self.assertFalse(target.exists())

    def test_a_counter_file_left_over_is_neither_read_nor_moved_by_new(self):
        self.write("docs/tickets/.next-id", "49\n")

        self.assertFiled(self.new(), "map", "the-map-loses-its-position")

        self.assertEqual((self.repo / "docs/tickets/.next-id").read_text(), "49\n")

    def test_the_slug_keeps_only_plain_letters_and_digits(self):
        result = self.new("Préférences: écrasées après l'hydratation (2 fois) !")

        self.assertFiled(result, "map", "preferences-ecrasees-apres-l-hydratation-2-fois")

    def test_a_long_slug_is_cut_between_words(self):
        result = self.new("one two three four five six seven eight nine ten eleven twelve thirteen")

        self.assertFiled(
            result, "map", "one-two-three-four-five-six-seven-eight-nine-ten-eleven"
        )

    def test_works_from_a_subfolder_of_the_repo(self):
        subfolder = self.repo / "src/deep"
        subfolder.mkdir(parents=True)

        result = self.new("Deep", cwd=subfolder)

        self.assertFiled(result, "map", "deep")

    def test_refuses_an_area_the_project_part_does_not_list(self):
        result = self.new(area="elevation")

        self.assertEqual(result.returncode, 2)
        self.assertIn("elevation", result.stderr)
        self.assertFalse((self.repo / "docs/tickets/elevation").exists())

    def test_refuses_a_repo_with_no_project_part(self):
        (self.repo / "docs/agents/ticket-tracker.md").unlink()

        result = self.new()

        self.assertEqual(result.returncode, 2)
        self.assertIn("docs/agents/ticket-tracker.md", result.stderr)

    def test_refuses_outside_a_git_repo(self):
        with tempfile.TemporaryDirectory() as outside:
            result = self.tickets("check", cwd=outside)

        self.assertEqual(result.returncode, 2)
        self.assertIn("git", result.stderr)

    def test_reads_areas_written_one_per_line(self):
        self.write(
            "docs/agents/ticket-tracker.md",
            "---\nareas:\n  - map\n  - app-shell   # the frame around everything\n---\n",
        )

        result = self.new(area="app-shell")

        self.assertEqual(result.returncode, 0, result.stderr)


VOWEL, CONSONANT = "[aeiou]", "[bcdfgjklmnprstvz]"
# The shapes of a drawn word, and how many words each has: 5 vowels, 16 consonants, and an `h`
# that may also open a `helo`.
SHAPES = {
    "VCV": (f"{VOWEL}{CONSONANT}{VOWEL}", 400),
    "VCCV": (f"{VOWEL}({CONSONANT})\\1{VOWEL}", 400),
    "CVC": (f"{CONSONANT}{VOWEL}{CONSONANT}", 1280),
    "CVVC": (f"{CONSONANT}({VOWEL})\\1{CONSONANT}", 1280),
    "CVCV": (f"(?:h|{CONSONANT}){VOWEL}{CONSONANT}{VOWEL}", 6800),
    "VCVC": (f"{VOWEL}{CONSONANT}{VOWEL}{CONSONANT}", 6400),
}


def shape(word):
    """The shape of a drawn word that this one has, like `CVCV`, or None."""
    shapes = [name for name, (pattern, _) in SHAPES.items() if re.fullmatch(pattern, word)]
    return shapes[0] if shapes else None


class DrawTest(unittest.TestCase):
    """The draw of a word ID, called in the script itself: a command draws one key at a time."""

    @classmethod
    def setUpClass(cls):
        # Reads the script without compiling it to a file, and without running a command.
        cls.script = runpy.run_path(str(SCRIPT), run_name="tickets")
        # Enough for each word of three letters to come about 15 times.
        cls.keys = cls.draw(250_000)
        cls.words = [key.rstrip("0123456789") for key in cls.keys]

    @classmethod
    def draw(cls, count, seed=38):
        generator = random.Random(seed)
        return [cls.script["draw_key"](generator) for _ in range(count)]

    def test_every_word_has_one_of_the_shapes(self):
        self.assertEqual({word for word in set(self.words) if shape(word) is None}, set())

    def test_each_shape_comes_as_often_as_its_share_of_the_words(self):
        shapes = Counter()
        for word, times in Counter(self.words).items():
            shapes[shape(word)] += times

        self.assertEqual(set(shapes), set(SHAPES))
        words = sum(count for _, count in SHAPES.values())
        for name, (_, count) in SHAPES.items():
            share = shapes[name] / len(self.words)
            # The rude words, a few in each hundred of a shape, make it a little rarer.
            self.assertAlmostEqual(share / (count / words), 1, delta=0.05, msg=name)

    def test_every_word_of_three_letters_is_drawn(self):
        vowels, consonants = "aeiou", "bcdfgjklmnprstvz"
        three = {a + b + c for a in vowels for b in consonants for c in vowels}
        three |= {a + b + c for a in consonants for b in vowels for c in consonants}

        drawn = {word for word in self.words if len(word) == 3}
        self.assertEqual(drawn, three - self.script["RUDE_WORDS"])

    def test_the_number_is_between_1_and_99_with_no_leading_zero(self):
        numbers = {key[len(word) :] for key, word in zip(self.keys, self.words)}

        self.assertEqual(numbers, {str(number) for number in range(1, 100)})

    def test_the_same_seed_gives_the_same_keys(self):
        self.assertEqual(self.draw(50, seed=7), self.draw(50, seed=7))
        self.assertNotEqual(self.draw(50, seed=7), self.draw(50, seed=8))

    def test_the_rude_list_holds_only_words_the_shapes_can_give(self):
        rude = self.script["RUDE_WORDS"]

        self.assertEqual({word for word in rude if shape(word) is None}, set())

    def test_the_rude_list_holds_french_and_english_words(self):
        self.assertLessEqual({"con", "cul", "bite", "pute"}, self.script["RUDE_WORDS"])
        self.assertLessEqual({"cum", "fag", "anus", "coon"}, self.script["RUDE_WORDS"])

    def test_no_draw_gives_a_rude_word(self):
        self.assertEqual(set(self.words) & self.script["RUDE_WORDS"], set())


class CheckCase(TrackerCase):
    def assertConforms(self):
        result = self.tickets("check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assertViolation(self, path, message):
        """`check` fails with exactly one line, about that path and saying that message."""
        result = self.tickets("check")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 1, result.stdout)
        self.assertTrue(lines[0].startswith(path + ": "), lines[0])
        self.assertIn(message, lines[0])


class CheckTicketTest(CheckCase):
    PATH = "docs/tickets/map/T-1-the-map-loses-its-position.md"
    SPEC = "docs/work/last-camera/spec.md"
    # Keys that are neither a number nor one to four letters then a number from 1 to 99.
    MALFORMED = ["ab", "abcde1", "ab123", "ab07", "ab0", "AB1", "1ab"]

    def test_an_empty_tracker_conforms(self):
        self.assertConforms()

    def test_a_list_where_one_value_is_expected(self):
        for field in ["triage", "priority", "category", "filed"]:
            with self.subTest(field=field):
                self.write(self.PATH, ticket(1, {field: "[rejected, now]"}))
                self.assertViolation(self.PATH, f"`{field}`")

    def test_a_file_that_is_not_utf8(self):
        self.write(self.PATH, ticket(1))
        with open(self.repo / self.PATH, "ab") as file:
            file.write(b"\xff\xfe\n")

        self.assertViolation(self.PATH, "UTF-8")

    def test_a_comment_after_a_value_holding_an_apostrophe(self):
        self.write(self.PATH, ticket(1, {"from": "don't-know", "priority": "now  # it's urgent"}))

        self.assertConforms()

    def test_a_ticket_sits_directly_in_its_area_folder(self):
        self.write("docs/tickets/map/old/T-1-a.md", ticket(1))

        self.assertViolation("docs/tickets/map/old/T-1-a.md", "Area")

    def test_a_ticket_filed_by_new_conforms(self):
        self.new()
        self.new(category="idea", area="recording")

        self.assertConforms()

    def test_a_worklist_using_every_label_conforms(self):
        self.write(self.PATH, ticket(1))
        self.write("docs/tickets/map/T-2-b.md", ticket(2, {"triage": "needs-investigation"}))
        self.write(
            "docs/tickets/map/T-3-c.md",
            ticket(3, {"triage": "needs-human"}, "\n## Waiting on\n\nThe API key.\n"),
        )
        self.write(
            "docs/tickets/recording/T-4-d.md",
            ticket(4, {"triage": "needs-grilling"}, "\n## Open decisions\n\n- which?\n"),
        )
        self.write("docs/tickets/recording/T-5-e.md", ticket(5, READY, BRIEF))
        self.write(
            "docs/tickets/recording/T-6-f.md",
            ticket(6, {"triage": "rejected"}, "\n## Rejected\n\nDuplicate of T-5.\n"),
        )
        self.write("docs/tickets/recording/T-7-g.md", ticket(7, TO_SPEC, BRIEF))

        self.assertConforms()

    def test_reports_one_line_per_violation(self):
        self.write(self.PATH, ticket(1, {"category": "feature", "origin": "robot"}))
        self.write("docs/tickets/map/T-2-b.md", ticket(2, {"priority": "urgent"}))

        result = self.tickets("check")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(result.stdout.splitlines()), 3, result.stdout)

    def test_unknown_field(self):
        self.write(self.PATH, ticket(1, {"from": "last-camera"}))
        self.assertConforms()

        self.write(self.PATH, ticket(1, {"assignee": "someone"}))
        self.assertViolation(self.PATH, "assignee")

    def test_field_values(self):
        cases = [
            ("category", "idea", "feature"),
            ("triage", "needs-investigation", "ready"),
            ("priority", "now", "urgent"),
            ("priority", "", "Now"),
            ("origin", "owner", "robot"),
            ("filed", "2026-02-28", "2026-02-30"),
            ("filed", "2026-11-02", "yesterday"),
        ]
        for field, good, bad in cases:
            with self.subTest(field=field, good=good):
                self.write(self.PATH, ticket(1, {field: good}))
                self.assertConforms()
            with self.subTest(field=field, bad=bad):
                self.write(self.PATH, ticket(1, {field: bad}))
                self.assertViolation(self.PATH, f"`{field}`")

    def test_a_field_the_ticket_must_have(self):
        for field in ["category", "origin", "filed"]:
            with self.subTest(field=field, how="empty"):
                self.write(self.PATH, ticket(1, {field: ""}))
                self.assertViolation(self.PATH, f"`{field}` is empty")
            with self.subTest(field=field, how="missing"):
                self.write(self.PATH, ticket(1, {field: None}))
                self.assertViolation(self.PATH, f"`{field}` is empty")

    def test_triage_is_never_empty(self):
        self.write(self.PATH, ticket(1, {"triage": "needs-triage"}))
        self.assertConforms()

        self.write(self.PATH, ticket(1, {"triage": ""}))
        self.assertViolation(self.PATH, "`triage` is empty")

        self.write(self.PATH, ticket(1, {"triage": None}))
        self.assertViolation(self.PATH, "`triage` is empty")

    def test_a_comment_after_a_value_is_not_part_of_it(self):
        self.write(self.PATH, ticket(1, {"priority": "now                # now | next | later"}))

        self.assertConforms()

    def test_frontmatter_that_cannot_be_read(self):
        self.write(self.PATH, "# T-1: no frontmatter at all\n")
        self.assertViolation(self.PATH, "no frontmatter")

        self.write(self.PATH, ticket(1).replace("origin: agent", "origin agent"))
        self.assertViolation(self.PATH, "origin agent")

    def test_required_last_section_per_label(self):
        cases = [
            ("needs-human", "Waiting on", "\nThe API key.\n"),
            ("needs-grilling", "Open decisions", "\n- which?\n"),
            ("rejected", "Rejected", "\nDuplicate of T-5.\n"),
            ("ready-to-implement", "Brief", "\n- [ ] it stays\n"),
            ("ready-to-spec", "Brief", "\n- [ ] it stays\n"),
        ]
        for label, section, content in cases:
            fields = {"triage": label}
            with self.subTest(label=label, fixture="conforming"):
                self.write(self.PATH, ticket(1, fields, f"\n## Notes\n\nSeen twice.\n\n## {section}\n{content}"))
                self.assertConforms()
            with self.subTest(label=label, fixture="section missing"):
                self.write(self.PATH, ticket(1, fields, "\n## Notes\n\nSeen twice.\n"))
                self.assertViolation(self.PATH, f"`## {section}`")
            with self.subTest(label=label, fixture="section not last"):
                self.write(self.PATH, ticket(1, fields, f"\n## {section}\n{content}\n## Notes\n\nSeen twice.\n"))
                self.assertViolation(self.PATH, f"`## {section}`")
            with self.subTest(label=label, fixture="section empty"):
                self.write(self.PATH, ticket(1, fields, f"\n## {section}\n\n"))
                self.assertViolation(self.PATH, f"`## {section}`")

    def test_a_heading_inside_a_code_block_is_not_a_section(self):
        body = "\n## Waiting on\n\nA config like:\n\n```markdown\n## Example\n```\n"
        self.write(self.PATH, ticket(1, {"triage": "needs-human"}, body))

        self.assertConforms()

    def test_a_ready_ticket_needs_an_acceptance_criterion(self):
        for fields in [READY, TO_SPEC]:
            with self.subTest(fields["triage"]):
                self.write(
                    self.PATH, ticket(1, fields, "\n## Brief\n\nMake it stay.\n\n- [x] it stays\n")
                )
                self.assertConforms()

                self.write(self.PATH, ticket(1, fields, "\n## Brief\n\nMake it stay.\n\n- somehow\n"))
                self.assertViolation(self.PATH, "acceptance criterion")

                self.write(
                    self.PATH, ticket(1, fields, "\n- [ ] too early\n\n## Brief\n\nMake it stay.\n")
                )
                self.assertViolation(self.PATH, "acceptance criterion")

    def test_ids_are_unique(self):
        self.write(self.PATH, ticket(1))
        self.write("docs/tickets/recording/T-2-other.md", ticket(2))
        self.assertConforms()

        self.write("docs/tickets/recording/T-1-other.md", ticket(1))
        (self.repo / "docs/tickets/recording/T-2-other.md").unlink()
        self.assertViolation("docs/tickets/recording/T-1-other.md", self.PATH)

    def test_a_counter_file_left_over_is_ignored(self):
        self.write("docs/tickets/map/T-50-a.md", ticket(50))
        self.assertConforms()

        for left in ["51\n", "7\n", "soon\n", "²\n", ""]:
            with self.subTest(left):
                self.write("docs/tickets/.next-id", left)
                self.assertConforms()

    def test_the_area_folder_is_listed_in_the_project_part(self):
        self.write("docs/tickets/recording/T-1-a.md", ticket(1))
        self.assertConforms()

        self.write("docs/tickets/elevation/T-2-b.md", ticket(2))
        self.write("docs/tickets/elevation/T-3-c.md", ticket(3))
        self.assertViolation("docs/tickets/elevation", "Area")

    def test_a_ticket_sits_in_an_area_folder(self):
        self.write("docs/tickets/T-1-a.md", ticket(1))

        self.assertViolation("docs/tickets/T-1-a.md", "Area")

    def test_the_file_name_carries_the_id(self):
        self.write("docs/tickets/map/T-1-a.md", ticket(1))
        self.assertConforms()

        self.write("docs/tickets/map/notes.md", ticket(2))
        self.assertViolation("docs/tickets/map/notes.md", "not named T-<id>-<slug>.md")

    def test_the_title_carries_the_id(self):
        self.write(self.PATH, ticket(1, title="# T-1: any words"))
        self.assertConforms()

        self.write(self.PATH, ticket(1, title="# T-2: another number"))
        self.assertViolation(self.PATH, "# T-1: ")

        self.write(self.PATH, ticket(1, title="Just words"))
        self.assertViolation(self.PATH, "# T-1: ")

    def test_blocked_by_resolves_to_an_open_ticket(self):
        self.write("docs/tickets/recording/T-2-b.md", ticket(2))
        self.write(self.PATH, ticket(1, {"blocked_by": "[T-2]"}))
        self.assertConforms()

        self.write(self.PATH, ticket(1, {"blocked_by": "\n  - T-2"}))
        self.assertConforms()

        self.write(self.PATH, ticket(1, {"blocked_by": "[T-2, T-7]"}))
        self.assertViolation(self.PATH, "T-7")

        self.write(self.PATH, ticket(1, {"blocked_by": '["[[T-2-b]]"]'}))
        self.assertViolation(self.PATH, "[[T-2-b]]")

        self.write(self.PATH, ticket(1, {"blocked_by": "T-2"}))
        self.assertViolation(self.PATH, "`blocked_by`")

    def test_blocked_by_a_rejected_ticket_does_not_resolve(self):
        self.write(
            "docs/tickets/recording/T-2-b.md",
            ticket(2, {"triage": "rejected"}, "\n## Rejected\n\nNot worth it.\n"),
        )
        self.write(self.PATH, ticket(1, {"blocked_by": "[T-2]"}))

        self.assertViolation(self.PATH, "T-2")

    def test_a_list_of_tickets_names_each_one_once(self):
        self.write("docs/tickets/recording/T-2-b.md", ticket(2))
        self.write("docs/tickets/recording/T-ivi8-c.md", ticket("ivi8"))
        cases = [
            ("[T-2, T-2]", "T-2"),
            ("[T-2, T-ivi8, T-02, T-2]", "T-2"),
            ("[T-ivi8, T-2, T-ivi8]", "T-ivi8"),
        ]
        for value, repeated in cases:
            with self.subTest(value=value, where="blocked_by"):
                self.write(self.PATH, ticket(1, {"blocked_by": value}))
                self.assertViolation(self.PATH, f"`blocked_by` names {repeated} more than once")
                self.write(self.PATH, ticket(1))
            with self.subTest(value=value, where="closes"):
                path = self.write(self.SPEC, SPEC.replace("closes: []", f"closes: {value}"))
                self.assertViolation(self.SPEC, f"`closes` names {repeated} more than once")
                path.unlink()

    def test_numbers_and_words_block_each_other_and_close_together(self):
        self.write("docs/tickets/map/T-38-a.md", ticket(38, {"blocked_by": "[T-ivi8]"}))
        self.write("docs/tickets/recording/T-ivi8-b.md", ticket("ivi8", {"blocked_by": "[T-38]"}))
        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-38, T-ivi8]"))

        self.assertConforms()

    def test_a_word_is_one_to_four_letters_then_one_or_two_digits(self):
        for key in ["a1", "ko3", "tolu52", "zzzz99"]:
            with self.subTest(key=key):
                path = self.write(f"docs/tickets/map/T-{key}-a.md", ticket(key))
                self.write(self.PATH, ticket(1, {"blocked_by": f"[T-{key}]"}))
                self.assertConforms()
                path.unlink()

    def test_a_key_of_another_shape_is_refused(self):
        for key in self.MALFORMED:
            with self.subTest(key=key, where="file name"):
                path = self.write(f"docs/tickets/map/T-{key}-a.md", ticket(key))
                self.assertViolation(f"docs/tickets/map/T-{key}-a.md", "not named")
                path.unlink()
            with self.subTest(key=key, where="title"):
                path = self.write("docs/tickets/map/T-ab1-a.md", ticket(key))
                self.assertViolation("docs/tickets/map/T-ab1-a.md", "# T-ab1: ")
                path.unlink()
            with self.subTest(key=key, where="blocked_by"):
                path = self.write(self.PATH, ticket(1, {"blocked_by": f"[T-{key}]"}))
                self.assertViolation(self.PATH, f"`T-{key}`, which is not a Ticket ID")
                path.unlink()
            with self.subTest(key=key, where="closes"):
                path = self.write(self.SPEC, SPEC.replace("closes: []", f"closes: [T-{key}]"))
                self.assertViolation(self.SPEC, f"`T-{key}`, which is not a Ticket ID")
                path.unlink()

    def test_a_word_that_names_no_open_ticket_does_not_resolve(self):
        self.write(self.PATH, ticket(1, {"blocked_by": "[T-ivi8]"}))

        self.assertViolation(self.PATH, "T-ivi8, which is not an open Ticket")

    def test_the_title_of_a_word_ticket_carries_its_id(self):
        path = "docs/tickets/map/T-ivi8-a.md"
        for title in ["# T-ivi9: another word", "# T-8: a number", "Just words"]:
            with self.subTest(title=title):
                self.write(path, ticket("ivi8", title=title))
                self.assertViolation(path, "# T-ivi8: ")

    def test_word_ids_are_unique(self):
        self.write("docs/tickets/map/T-ivi8-a.md", ticket("ivi8"))
        self.write("docs/tickets/recording/T-ivi8-b.md", ticket("ivi8"))

        self.assertViolation(
            "docs/tickets/recording/T-ivi8-b.md", "T-ivi8 is also docs/tickets/map/T-ivi8-a.md"
        )


class CheckMapTest(CheckCase):
    """The `## Map` section of a Ticket: the aspects of a feature, each line ending on its state."""

    PATH = "docs/tickets/map/T-1-the-map-loses-its-position.md"
    DECISIONS = "\n## Open decisions\n\n- which?\n"
    # A Map holding every state but `open`.
    SETTLED = (
        "\n## Map\n\n"
        "1. Which languages: decided\n"
        "2. Right-to-left: out of scope\n"
        "3. Old data: not applicable, because nothing is stored: it is all drawn\n"
        "4. How translators get new strings: moved to T-52\n"
        "5. A word drawn: moved to T-ivi8\n"
    )

    def test_a_ready_ticket_has_no_open_line(self):
        for fields in [READY, TO_SPEC]:
            with self.subTest(fields["triage"]):
                self.write(self.PATH, ticket(1, fields, self.SETTLED + BRIEF))
                self.assertConforms()

                self.write(self.PATH, ticket(1, fields, self.SETTLED + "6. Tests: open\n" + BRIEF))
                self.assertViolation(self.PATH, "`6. Tests: open`")

    def test_each_open_line_is_reported(self):
        lines = "6. Tests: open\n7. Docs: decided\n8. Errors: open\n"
        self.write(self.PATH, ticket(1, TO_SPEC, self.SETTLED + lines + BRIEF))

        result = self.tickets("check")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(result.stdout.splitlines()), 2, result.stdout)
        self.assertIn("`6. Tests: open`", result.stdout)
        self.assertIn("`8. Errors: open`", result.stdout)

    def test_a_line_wrapped_in_the_file_is_one_line(self):
        wrapped = "6. Text coming from the backend, emails\n   and push messages: open\n"
        self.write(self.PATH, ticket(1, READY, self.SETTLED + wrapped + BRIEF))

        self.assertViolation(
            self.PATH, "`6. Text coming from the backend, emails and push messages: open`"
        )

    def test_a_reason_ending_on_open_leaves_the_line_open(self):
        line = "6. Tests: not applicable, because: open\n"
        self.write(self.PATH, ticket(1, READY, self.SETTLED + line + BRIEF))

        self.assertViolation(self.PATH, "`6. Tests:")

    def test_a_ticket_still_to_grill_may_have_open_lines(self):
        body = self.SETTLED + "6. Tests: open\n" + self.DECISIONS
        self.write(self.PATH, ticket(1, {"triage": "needs-grilling"}, body))

        self.assertConforms()

    def test_a_line_ends_on_a_known_state_under_any_label(self):
        labels = [
            ({"triage": "needs-triage"}, ""),
            ({"triage": "needs-investigation"}, ""),
            ({"triage": "needs-human"}, "\n## Waiting on\n\nThe API key.\n"),
            ({"triage": "needs-grilling"}, self.DECISIONS),
            (READY, BRIEF),
            (TO_SPEC, BRIEF),
            ({"triage": "rejected"}, "\n## Rejected\n\nDuplicate of T-5.\n"),
        ]
        for fields, section in labels:
            with self.subTest(fields["triage"]):
                self.write(self.PATH, ticket(1, fields, self.SETTLED + section))
                self.assertConforms()

                self.write(self.PATH, ticket(1, fields, self.SETTLED + "6. Tests: later\n" + section))
                self.assertViolation(self.PATH, "`6. Tests: later`")

    def test_what_is_no_state(self):
        for end in [
            "",
            ":",
            " open",
            ": opened",
            ": decided, mostly",
            ": not applicable",
            ": not applicable, because",
            ": moved",
            ": moved to another Ticket",
            ": moved to T-",
        ]:
            with self.subTest(end):
                body = self.SETTLED + f"6. Tests{end}\n" + self.DECISIONS
                self.write(self.PATH, ticket(1, {"triage": "needs-grilling"}, body))
                self.assertViolation(self.PATH, f"`6. Tests{end}`")

    def test_a_map_inside_a_code_block_is_no_map(self):
        body = "\n```\n## Map\n1. Tests: open\n2. Docs: later\n```\n" + BRIEF
        self.write(self.PATH, ticket(1, READY, body))

        self.assertConforms()

    def test_a_bullet_in_the_map_is_reported_under_any_label(self):
        for fields, section in [(TO_SPEC, BRIEF), ({"triage": "needs-grilling"}, self.DECISIONS)]:
            for bullet in ["- Errors: open", "* Errors: decided", "  + Errors"]:
                with self.subTest(fields["triage"], bullet=bullet):
                    self.write(self.PATH, ticket(1, fields, self.SETTLED + bullet + "\n" + section))
                    self.assertViolation(self.PATH, f"`{bullet.strip()}`")

    def test_a_paragraph_in_the_map_is_allowed(self):
        body = "\n## Map\n\nValidated by the user.\n\n1. Tests: decided\n\nNothing else.\n"
        self.write(self.PATH, ticket(1, TO_SPEC, body + BRIEF))

        self.assertConforms()

    def test_a_second_map_is_reported(self):
        self.write(self.PATH, ticket(1, TO_SPEC, self.SETTLED + self.SETTLED + BRIEF))

        self.assertViolation(self.PATH, "2 `## Map` sections")

    def test_the_labels_section_stays_last_below_the_map(self):
        fields = {"triage": "needs-grilling"}
        self.write(self.PATH, ticket(1, fields, self.SETTLED + self.DECISIONS))
        self.assertConforms()

        self.write(self.PATH, ticket(1, fields, self.DECISIONS + self.SETTLED))
        self.assertViolation(self.PATH, "`## Open decisions`")


class CheckProjectPartTest(CheckCase):
    PATH = "docs/agents/ticket-tracker.md"

    def test_numbers_are_whole_and_above_zero(self):
        part = "---\nareas: [map]\nend_gates: [code-review]\nsoft_cap: {}\nstale_days: 30\ndiff_threshold: 12\n---\n"
        self.write(self.PATH, part.format(3))
        self.assertConforms()

        self.write(self.PATH, part.format("many"))
        self.assertViolation(self.PATH, "`soft_cap`")

        self.write(self.PATH, part.format(0))
        self.assertViolation(self.PATH, "`soft_cap`")

    def test_at_least_one_area(self):
        self.write(self.PATH, "---\nareas: []\n---\n")

        self.assertViolation(self.PATH, "`areas`")

    def test_end_gates_is_a_list(self):
        self.write(self.PATH, "---\nareas: [map]\nend_gates:\n  - code-review\n  - npm run verify\n---\n")
        self.assertConforms()

        self.write(self.PATH, "---\nareas: [map]\nend_gates: code-review\n---\n")
        self.assertViolation(self.PATH, "`end_gates`")

    def test_squash_on_close_is_true_or_false(self):
        part = "---\nareas: [map]\nsquash_on_close: {}\n---\n"
        for value in ("true", "false", ""):
            with self.subTest(value=value):
                self.write(self.PATH, part.format(value))
                self.assertConforms()
        for value in ("yes", "0", "[true]"):
            with self.subTest(value=value):
                self.write(self.PATH, part.format(value))
                self.assertViolation(self.PATH, "`squash_on_close` must be true or false")

    def test_unknown_field(self):
        self.write(self.PATH, "---\nareas: [map]\nsoft-cap: 3\n---\n")

        self.assertViolation(self.PATH, "`soft-cap`")


class CheckWorkFolderTest(CheckCase):
    SPEC = "docs/work/last-camera/spec.md"
    TASK = "docs/work/last-camera/01-remember-the-camera.md"

    def test_a_work_folder_with_a_spec_a_plan_and_tasks_conforms(self):
        self.write(self.SPEC, SPEC)
        self.write("docs/work/last-camera/plan.md", "# Plan\n\nTwo steps.\n")
        self.write(self.TASK, task(1))
        self.write("docs/work/last-camera/02-restore-it.md", task(2, {"status": "done"}))

        self.assertConforms()

    def test_a_work_folder_with_a_task_has_a_spec(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1))
        self.assertConforms()

        (self.repo / self.SPEC).unlink()
        self.assertViolation("docs/work/last-camera", "spec.md")

    def test_a_work_folder_of_free_form_files_needs_no_spec(self):
        self.write("docs/work/full-check/notes.md", "What the check found.\n")
        self.write("docs/work/full-check/screens/home.png", "an image\n")

        self.assertConforms()

    def test_the_spec_has_a_date(self):
        self.write(self.SPEC, "---\ndate: 2026-11-20\n---\n# Last camera\n")
        self.assertConforms()

        self.write(self.SPEC, "---\ncloses: []\n---\n# Last camera\n")
        self.assertViolation(self.SPEC, "`date`")

        self.write(self.SPEC, "---\ndate: 20 November\ncloses: []\n---\n# Last camera\n")
        self.assertViolation(self.SPEC, "`date`")

        self.write(self.SPEC, "# Last camera\n")
        self.assertViolation(self.SPEC, "no frontmatter")

    def test_closes_resolves_to_an_open_ticket(self):
        self.write("docs/tickets/map/T-14-a.md", ticket(14))
        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-14]"))
        self.assertConforms()

        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-14, T-15]"))
        self.assertViolation(self.SPEC, "T-15")

        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [14]"))
        self.assertViolation(self.SPEC, "`14`")

        self.write(self.SPEC, SPEC.replace("closes: []", "closes: T-14"))
        self.assertViolation(self.SPEC, "`closes`")

    def test_closes_does_not_resolve_to_a_rejected_ticket(self):
        self.write(
            "docs/tickets/map/T-14-a.md",
            ticket(14, {"triage": "rejected"}, "\n## Rejected\n\nNot worth it.\n"),
        )
        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-14]"))

        self.assertViolation(self.SPEC, "T-14")

    def test_every_task_has_an_acceptance_criterion(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1, body="\n- [ ] the camera is restored\n- [x] tests pass\n"))
        self.assertConforms()

        self.write(self.TASK, task(1, body="\n- restore the camera\n"))
        self.assertViolation(self.TASK, "acceptance criterion")

        self.write(self.TASK, task(1, body="\n```markdown\n- [ ] only an example\n```\n"))
        self.assertViolation(self.TASK, "acceptance criterion")

    def test_a_task_holds_no_user_criterion(self):
        self.write(self.SPEC, SPEC)
        for box in ["[ ]", "[x]"]:
            with self.subTest(box=box):
                body = f"\n- [ ] it works\n- {box} **User:** it looks right\n"
                self.write(self.TASK, task(1, body=body))
                self.assertViolation(self.TASK, "`**User:**`")

    def test_task_status(self):
        self.write(self.SPEC, SPEC)
        for status in ["open", "claimed", "done"]:
            with self.subTest(status=status):
                self.write(self.TASK, task(1, {"status": status}))
                self.assertConforms()
        for status in ["closed", "", None]:
            with self.subTest(status=status):
                self.write(self.TASK, task(1, {"status": status}))
                self.assertViolation(self.TASK, "`status`")

    def test_task_blocked_by_resolves_to_a_task_of_the_same_folder(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1))
        other = "docs/work/last-camera/02-restore-it.md"
        for blocked_by in ["[1]", "[01]", '["01"]']:
            with self.subTest(blocked_by=blocked_by):
                self.write(other, task(2, {"blocked_by": blocked_by}))
                self.assertConforms()

        self.write("docs/work/offline-maps/spec.md", SPEC)
        self.write("docs/work/offline-maps/03-download.md", task(3))
        self.write(other, task(2, {"blocked_by": "[1, 3]"}))
        self.assertViolation(other, "03")

        self.write(other, task(2, {"blocked_by": "[T-1]"}))
        self.assertViolation(other, "T-1")

        self.write(other, task(2, {"blocked_by": "1"}))
        self.assertViolation(other, "`blocked_by`")

    def test_a_task_may_carry_extra_fields(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1, {"final_check": "true"}))

        self.assertConforms()

    def test_the_task_title_carries_its_number(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1))
        self.assertConforms()

        self.write(self.TASK, task(2))
        self.assertViolation(self.TASK, "# 01: ")

    def test_task_numbers_are_unique_in_a_folder(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1))
        self.write("docs/work/offline-maps/spec.md", SPEC)
        self.write("docs/work/offline-maps/01-download.md", task(1))
        self.assertConforms()

        self.write("docs/work/last-camera/01-restore-it.md", task(1))
        self.assertViolation("docs/work/last-camera/01-restore-it.md", self.TASK)

    def test_task_frontmatter_that_cannot_be_read(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, "# 01: one step\n\n- [ ] it works\n")

        self.assertViolation(self.TASK, "no frontmatter")

    def test_a_task_number_has_two_digits(self):
        self.write(self.SPEC, SPEC)
        self.write("docs/work/last-camera/notes.md", "Free notes.\n")
        self.assertConforms()

        self.write("docs/work/last-camera/1-remember.md", task(1))
        self.assertViolation("docs/work/last-camera/1-remember.md", "NN-<slug>.md")

    def test_a_folder_named_like_a_task_is_not_one(self):
        self.write(self.SPEC, SPEC)
        (self.repo / "docs/work/last-camera/01-assets.md").mkdir()

        self.assertConforms()

    def test_a_task_blocked_by_something_that_is_not_plain_digits(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1, {"blocked_by": "[²]"}))

        self.assertViolation(self.TASK, "`blocked_by`")


def days_ago(days):
    moment = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    return moment.strftime("%Y-%m-%dT%H:%M:%S+00:00")


class TableCase(TrackerCase):
    TICKET = "docs/tickets/map/T-1-the-map-loses-its-position.md"
    SPEC = "docs/work/last-camera/spec.md"

    def table(self, *ids):
        result = self.tickets("table", *ids)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def rows(self, *ids):
        """The table's rows by their first cell, headers aside."""
        rows = {}
        for line in self.table(*ids).splitlines():
            if line.startswith("| ") and not line.startswith("| ---"):
                cells = [cell.strip() for cell in line.strip("|").split(" | ")]
                rows[cells[0]] = cells
        return rows

    def section(self, name):
        """The lines printed under one heading of the table: the `Next:` line ends the last."""
        lines, inside = [], False
        for line in self.table().splitlines():
            if line.startswith("Next: "):
                inside = False
            elif line.startswith("## "):
                inside = line == f"## {name}"
            elif inside and line.strip():
                lines.append(line)
        return lines

    def flags(self, ticket_id="T-1"):
        return self.rows()[ticket_id][4]

    def next_skill(self, first_cell):
        return self.rows()[first_cell][-1]


class TableTicketTest(TableCase):
    def test_a_ticket_row_shows_its_id_title_label_and_priority(self):
        self.write(self.TICKET, ticket(1, READY, BRIEF))

        self.assertEqual(
            self.rows()["T-1"][:4],
            ["T-1", "the map loses its position", "ready-to-implement", "next"],
        )

    def test_the_columns_of_the_tickets(self):
        self.write(self.TICKET, ticket(1))

        self.assertEqual(
            self.rows()["ID"], ["ID", "Title", "Label", "Priority", "Flags", "Next"]
        )

    def test_a_rejected_ticket_is_not_listed(self):
        self.write(self.TICKET, ticket(1, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n"))

        self.assertNotIn("T-1", self.rows())

    def test_tickets_at_now_come_first(self):
        self.write(self.TICKET, ticket(1, {"priority": "later"}))
        self.write("docs/tickets/map/T-2-b.md", ticket(2, {"priority": "now"}))
        self.write("docs/tickets/recording/T-3-c.md", ticket(3, {"priority": "next"}))

        self.assertEqual(list(self.rows())[1:], ["T-2", "T-3", "T-1"])

    def test_a_ticket_with_nothing_to_report_has_no_flag(self):
        self.write(self.TICKET, ticket(1))

        self.assertEqual(self.flags(), "-")

    def test_a_ticket_blocked_by_an_open_ticket_is_flagged_blocked(self):
        self.write(self.TICKET, ticket(1, {"blocked_by": "[T-2]"}))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))

        self.assertEqual(self.flags("T-1"), "blocked by T-2")
        self.assertEqual(self.flags("T-2"), "-")

    def test_a_ticket_named_in_a_specs_closes_is_flagged_in_progress(self):
        self.write(self.TICKET, ticket(1))
        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-1]"))

        self.assertEqual(self.flags(), "in progress in last-camera")

    def test_a_word_ticket_has_the_row_and_the_flags_of_a_numbered_one(self):
        self.write(
            "docs/tickets/map/T-ivi8-a.md", ticket("ivi8", {**READY, "blocked_by": "[T-38]"}, BRIEF)
        )
        self.write("docs/tickets/map/T-38-b.md", ticket(38, {"blocked_by": "[T-kal3]"}))
        self.write("docs/tickets/map/T-kal3-c.md", ticket("kal3"))
        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-kal3]"))

        rows = self.rows()
        self.assertEqual(
            rows["T-ivi8"],
            [
                "T-ivi8",
                "the map loses its position",
                "ready-to-implement",
                "next",
                "blocked by T-38",
                "/implement T-ivi8",
            ],
        )
        self.assertEqual(rows["T-38"][4], "blocked by T-kal3")
        self.assertEqual(rows["T-kal3"][4], "in progress in last-camera")
        self.assertEqual(rows["last-camera"][4], "T-kal3")

    def test_tickets_of_one_priority_come_oldest_filed_first(self):
        for key, filed in [("2", "2026-11-20"), ("kal3", "2026-10-31"), ("10", "2025-12-01")]:
            self.write(f"docs/tickets/map/T-{key}-x.md", ticket(key, {"filed": filed}))

        self.assertEqual(list(self.rows())[1:], ["T-10", "T-kal3", "T-2"])

    def test_priority_comes_before_the_date_filed(self):
        self.write(self.TICKET, ticket(1, {"priority": "next", "filed": "2026-10-20"}))
        self.write("docs/tickets/map/T-2-b.md", ticket(2, {"priority": "now", "filed": "2026-11-20"}))

        self.assertEqual(list(self.rows())[1:], ["T-2", "T-1"])

    def test_a_ticket_without_a_valid_date_comes_after_the_dated_ones(self):
        for key, filed in [(1, ""), (2, "[2026-10-01]"), (3, "2026-02-30"), (4, "2026-11-20")]:
            self.write(f"docs/tickets/map/T-{key}-x.md", ticket(key, {"filed": filed}))

        self.assertEqual(list(self.rows())[1:], ["T-4", "T-1", "T-2", "T-3"])

    def test_numbers_filed_the_same_day_come_in_their_order_then_words(self):
        for key in ["kal3", "10", "ivi8", "9"]:
            self.write(f"docs/tickets/map/T-{key}-x.md", ticket(key))

        self.assertEqual(list(self.rows())[1:], ["T-9", "T-10", "T-ivi8", "T-kal3"])

    def test_given_a_word_id_it_prints_only_that_row(self):
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/map/T-ivi8-b.md", ticket("ivi8"))

        self.assertEqual(list(self.rows("T-ivi8")), ["ID", "T-ivi8"])

    def test_an_id_may_be_given_in_any_case_with_or_without_its_prefix(self):
        for key in [38, "ivi8", "tolu52"]:
            self.write(f"docs/tickets/map/T-{key}-x.md", ticket(key))

        for given, shown in [
            *((form, "T-ivi8") for form in ["ivi8", "IVI8", "T-ivi8", "t-IVI8", "Tivi8", "tivi8"]),
            *((form, "T-38") for form in ["38", "T38", "t38", "t-38", "T-38"]),
            *((form, "T-tolu52") for form in ["tolu52", "Tolu52", "T-tolu52", "ttolu52"]),
        ]:
            with self.subTest(given):
                self.assertEqual(list(self.rows(given)), ["ID", shown])

    def test_given_what_names_no_ticket_it_stops_and_repeats_it(self):
        self.write("docs/tickets/map/T-ivi8-a.md", ticket("ivi8"))

        for given in ["zul4", "T9", "t-zul4", "T--ivi8", "T ivi8", "ivi", "ivi08", "last-camera"]:
            with self.subTest(given):
                result = self.tickets("table", "--", given)

                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, f"tickets: no Ticket {given} in the Tracker\n")

    def test_a_leading_t_that_reads_as_prefix_or_as_letter_of_two_tickets_stops(self):
        self.write("docs/tickets/map/T-ivi8-a.md", ticket("ivi8"))
        self.write("docs/tickets/map/T-tivi8-b.md", ticket("tivi8"))

        result = self.tickets("table", "tivi8")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("T-tivi8 or T-ivi8", result.stderr)
        for given in ["T-tivi8", "T-ivi8", "ivi8"]:
            with self.subTest(given):
                self.assertEqual(len(self.rows(given)), 2)

    def test_a_ticket_with_no_commit_for_the_stale_delay_is_flagged_stale(self):
        self.write(self.TICKET, ticket(1))
        self.commit(date=days_ago(91))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        self.commit(date=days_ago(89))
        self.write("docs/tickets/map/T-3-c.md", ticket(3))

        self.assertEqual(self.flags("T-1"), "stale")
        self.assertEqual(self.flags("T-2"), "-")
        self.assertEqual(self.flags("T-3"), "-")

    def test_a_later_commit_on_the_file_makes_the_ticket_fresh_again(self):
        self.write(self.TICKET, ticket(1))
        self.commit(date=days_ago(200))
        self.write(self.TICKET, ticket(1, {"priority": "later"}))
        self.commit(date=days_ago(3))

        self.assertEqual(self.flags(), "-")

    def test_the_project_part_changes_the_stale_delay(self):
        self.write(self.TICKET, ticket(1))
        self.commit(date=days_ago(30))
        self.assertEqual(self.flags(), "-")

        self.write("docs/agents/ticket-tracker.md", "---\nareas: [map]\nstale_days: 20\n---\n")
        self.assertEqual(self.flags(), "stale")

    def test_a_ticket_can_carry_several_flags(self):
        self.write(self.TICKET, ticket(1, {"blocked_by": "[T-2]"}))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-1]"))
        self.commit(date=days_ago(120))

        self.assertEqual(self.flags("T-1"), "blocked by T-2, in progress in last-camera, stale")

    def test_given_ticket_ids_it_prints_only_those_rows(self):
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        self.write("docs/tickets/recording/T-3-c.md", ticket(3))
        self.write(self.SPEC, SPEC)

        self.assertEqual(list(self.rows("T-3", "T-1")), ["ID", "T-1", "T-3"])
        self.assertNotIn("##", self.table("T-3"))

    def test_a_field_holding_a_list_is_shown_as_a_state_for_check(self):
        self.write(self.TICKET, ticket(1, {"triage": "[ready-to-implement]", "priority": "[now]"}, BRIEF))

        self.assertEqual(self.rows()["T-1"][2:], ["-", "-", "-", "`tickets check`"])

    def test_given_an_id_that_is_no_ticket_it_stops(self):
        self.write(self.TICKET, ticket(1))

        result = self.tickets("table", "T-9")

        self.assertEqual(result.returncode, 2)
        self.assertIn("T-9", result.stderr)


class TableLadderTest(TableCase):
    """One test for each row of the spec's next-skill ladder."""

    TASK = "docs/work/last-camera/01-remember-the-camera.md"

    def test_needs_triage_goes_to_quiz_triage(self):
        self.write(self.TICKET, ticket(1))

        self.assertEqual(self.next_skill("T-1"), "/quiz-triage")

    def test_needs_investigation_goes_to_triage_with_its_id(self):
        self.write(self.TICKET, ticket(1, {"triage": "needs-investigation"}))

        self.assertEqual(self.next_skill("T-1"), "/triage T-1")

    def test_needs_human_goes_to_the_user(self):
        self.write(self.TICKET, ticket(1, {"triage": "needs-human"}, "\n## Waiting on\n\nA key.\n"))

        self.assertEqual(self.next_skill("T-1"), "the user")

    def test_needs_grilling_with_a_point_worth_more_brainstorming_goes_to_brainstorm(self):
        body = (
            "\n## Open decisions\n\n- Where?: *fine for grilling*\n"
            "- Which approach?: *worth more brainstorming*\n"
        )
        self.write(self.TICKET, ticket(1, {"triage": "needs-grilling"}, body))

        self.assertEqual(self.next_skill("T-1"), "/brainstorm T-1")

    def test_needs_grilling_with_every_point_fine_for_grilling_goes_to_grill(self):
        body = (
            "\n## Open decisions\n\nSettled: it lives in the map.\n\n"
            "- Where?: *fine for grilling*\n- Which key?: *fine for grilling*\n"
        )
        self.write(self.TICKET, ticket(1, {"triage": "needs-grilling"}, body))

        self.assertEqual(self.next_skill("T-1"), "/grill T-1")

    def test_ready_to_implement_goes_to_implement_with_its_id(self):
        self.write(self.TICKET, ticket(1, READY, BRIEF))

        self.assertEqual(self.next_skill("T-1"), "/implement T-1")

    def test_ready_to_spec_goes_to_to_spec_with_its_id(self):
        self.write(self.TICKET, ticket(1, TO_SPEC, BRIEF))

        self.assertEqual(self.next_skill("T-1"), "/to-spec T-1")

    def test_a_work_folder_with_a_spec_and_no_tasks_goes_back_to_to_spec(self):
        self.write(self.SPEC, SPEC)

        self.assertEqual(self.next_skill("last-camera"), "/to-spec last-camera")

    def test_a_work_folder_with_open_tasks_goes_to_implement_spec(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1, {"status": "done"}))
        self.write("docs/work/last-camera/02-restore-it.md", task(2))

        self.assertEqual(self.next_skill("last-camera"), "/implement-spec")

    def test_a_work_folder_with_every_task_done_goes_to_the_users_approval(self):
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1, {"status": "done"}))
        self.write("docs/work/last-camera/02-restore-it.md", task(2, {"status": "done"}))

        self.assertEqual(self.next_skill("last-camera"), "the user's approval, then the Close-out")


class TableWorkFolderTest(TableCase):
    def test_a_work_folder_row_counts_its_open_claimed_and_done_tasks(self):
        self.write(self.SPEC, SPEC)
        for number, status in enumerate(["open", "open", "open", "claimed", "done", "done"], 1):
            path = f"docs/work/last-camera/{number:02d}-step.md"
            self.write(path, task(number, {"status": status}))
        self.write("docs/work/last-camera/plan.md", "# Plan\n")
        self.write("docs/work/offline-maps/spec.md", SPEC)

        rows = self.rows()
        self.assertEqual(rows["last-camera"][:4], ["last-camera", "3", "1", "2"])
        self.assertEqual(rows["offline-maps"][:4], ["offline-maps", "0", "0", "0"])

    def test_a_work_folder_with_no_spec_is_listed_with_no_next_skill(self):
        self.write("docs/work/full-check/notes.md", "What the check found.\n")

        self.assertEqual(self.rows()["full-check"], ["full-check", "0", "0", "0", "-", "-"])

    def test_a_work_folder_row_names_the_tickets_it_closes(self):
        self.write(self.TICKET, ticket(1))
        self.write(self.SPEC, SPEC.replace("closes: []", "closes: [T-1]"))

        self.assertEqual(self.rows()["last-camera"][4], "T-1")


class TableSignalsTest(TableCase):
    def test_with_nothing_unfinished_it_says_so(self):
        self.commit()

        self.assertEqual(self.section("Unfinished work"), ["None."])

    def test_reports_claimed_tasks_by_their_address(self):
        self.write(self.SPEC, SPEC)
        self.write("docs/work/last-camera/01-a.md", task(1))
        self.write("docs/work/last-camera/02-b.md", task(2, {"status": "claimed"}))
        self.commit()

        self.assertEqual(self.section("Unfinished work"), ["- claimed Task: last-camera/02"])

    def test_reports_worklist_files_that_are_not_committed(self):
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/map/T-2-gone.md", ticket(2))
        self.write(self.SPEC, SPEC)
        self.write("docs/notes.md", "Not a Worklist file.\n")
        self.commit()
        self.write(self.TICKET, ticket(1, {"priority": "now"}))
        (self.repo / "docs/tickets/map/T-2-gone.md").unlink()
        self.write("docs/tickets/recording/T-3-new.md", ticket(3))
        self.write("docs/work/last-camera/01-a.md", task(1))
        self.write("docs/notes.md", "Changed.\n")
        self.write("src/app.py", "code\n")

        self.assertEqual(
            self.section("Unfinished work"),
            [
                "- uncommitted: docs/tickets/map/T-1-the-map-loses-its-position.md",
                "- uncommitted: docs/tickets/map/T-2-gone.md",
                "- uncommitted: docs/tickets/recording/T-3-new.md",
                "- uncommitted: docs/work/last-camera/01-a.md",
            ],
        )

    def test_a_ticket_filed_by_hand_shows_as_uncommitted(self):
        self.commit()
        path = self.new().stdout.strip()

        self.assertEqual(
            self.section("Unfinished work"),
            [f"- uncommitted: {path}"],
        )

    def test_reports_branches_not_merged_into_the_default_branch(self):
        self.commit()
        self.git("branch", "-M", "main")
        self.git("branch", "merged-work")
        self.git("checkout", "-q", "-b", "last-camera")
        self.commit_work()
        self.git("checkout", "-q", "main")

        self.assertEqual(
            self.section("Unfinished work"),
            [
                "- branch not merged into main: last-camera",
                "- branch merged into main: merged-work",
            ],
        )

    def test_the_default_branch_can_be_master(self):
        self.commit()
        self.git("branch", "-M", "master")
        self.git("checkout", "-q", "-b", "last-camera")
        self.commit_work()

        self.assertEqual(
            self.section("Unfinished work"), ["- branch not merged into master: last-camera"]
        )

    def test_reports_worktrees_besides_the_main_one(self):
        self.commit()
        self.git("branch", "-M", "main")
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        path = Path(other.name).resolve() / "side"
        self.git("worktree", "add", "-q", "--detach", str(path))

        self.assertEqual(self.section("Unfinished work"), [f"- worktree: {path}"])

    def test_reports_a_leftover_afk_report(self):
        self.commit()
        self.write("AFK-REPORT.md", "# Report\n")

        self.assertEqual(self.section("Unfinished work"), ["- leftover AFK-REPORT.md"])

    def test_reports_an_afk_report_left_in_the_main_worktree(self):
        self.commit()
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        side = Path(other.name).resolve() / "side"
        self.git("worktree", "add", "-q", "--detach", str(side))
        self.write("AFK-REPORT.md", "# Report\n")

        result = self.tickets("table", cwd=side)

        self.assertIn("- leftover AFK-REPORT.md\n", result.stdout)


class TableWarningsTest(TableCase):
    def test_with_nothing_to_warn_about_it_says_so(self):
        self.write(self.TICKET, ticket(1, {"triage": "needs-investigation", "priority": "now"}))

        self.assertEqual(self.section("Warnings"), ["None."])

    def test_warns_on_the_untriaged_count(self):
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        self.write("docs/tickets/map/T-3-c.md", ticket(3, {"triage": "needs-investigation"}))

        self.assertEqual(self.section("Warnings"), ["- 2 Tickets are untriaged: run /quiz-triage"])

    def at_now(self, count):
        for number in range(1, count + 1):
            fields = {"triage": "needs-investigation", "priority": "now"}
            self.write(f"docs/tickets/map/T-{number}-x.md", ticket(number, fields))

    def test_five_tickets_at_now_fit_the_default_soft_cap(self):
        self.at_now(5)

        self.assertEqual(self.section("Warnings"), ["None."])

    def test_warns_when_more_tickets_than_the_soft_cap_are_at_now(self):
        self.at_now(6)

        self.assertEqual(
            self.section("Warnings"), ["- 6 Tickets are at priority `now`: the soft cap is 5"]
        )

    def test_the_project_part_changes_the_soft_cap(self):
        self.write("docs/agents/ticket-tracker.md", "---\nareas: [map]\nsoft_cap: 2\n---\n")
        self.at_now(3)

        self.assertEqual(
            self.section("Warnings"), ["- 3 Tickets are at priority `now`: the soft cap is 2"]
        )


class TableNumbersTest(TableCase):
    def test_the_numbers_default_to_5_90_days_and_8(self):
        self.assertEqual(
            self.section("Numbers"),
            [
                "- soft cap: 5",
                "- stale delay: 90 days",
                "- diff threshold: 8 files",
                "- squash on close: yes",
            ],
        )

    def test_the_project_part_changes_the_numbers(self):
        self.write(
            "docs/agents/ticket-tracker.md",
            "---\nareas: [map]\nsoft_cap: 3\nstale_days: 30\ndiff_threshold: 12\n---\n",
        )

        self.assertEqual(
            self.section("Numbers"),
            [
                "- soft cap: 3",
                "- stale delay: 30 days",
                "- diff threshold: 12 files",
                "- squash on close: yes",
            ],
        )

    def test_the_project_part_turns_the_squash_off(self):
        self.write("docs/agents/ticket-tracker.md", "---\nareas: [map]\nsquash_on_close: false\n---\n")

        self.assertEqual(self.section("Numbers")[-1], "- squash on close: no")


class NextCase(TableCase):
    WAITING = "\n## Waiting on\n\nA key.\n"

    def next_line(self, *ids):
        """The table's last line, which must follow an empty one."""
        lines = self.table(*ids).splitlines()
        self.assertEqual(lines[-2], "")
        return lines[-1]

    def assert_next(self, command, *ids):
        """The line recommends that command, and gives a reason."""
        self.assertRegex(self.next_line(*ids), rf"^Next: {command}: \S")

    def ready(self, key, priority="next", **fields):
        values = {**READY, "priority": priority, **fields}
        self.write(f"docs/tickets/map/T-{key}-x.md", ticket(key, values, BRIEF))

    def to_spec(self, key, priority="next", **fields):
        self.ready(key, priority, triage="ready-to-spec", **fields)

    def off_ladder(self, key, priority="next", **fields):
        """A Ticket whose label the standard does not know."""
        self.ready(key, priority, triage="ready", **fields)

    def waiting(self, key, **fields):
        values = {"triage": "needs-human", **fields}
        self.write(f"docs/tickets/map/T-{key}-x.md", ticket(key, values, self.WAITING))

    def folder(self, slug, *statuses, closes=""):
        self.write(f"docs/work/{slug}/spec.md", SPEC.replace("closes: []", f"closes: [{closes}]"))
        for number, status in enumerate(statuses, 1):
            self.write(f"docs/work/{slug}/{number:02d}-step.md", task(number, {"status": status}))


class NextTest(NextCase):
    """The ranking of the whole Worklist: a test per rule and per tie-break."""

    def test_an_empty_worklist_goes_to_brainstorm(self):
        self.assertEqual(self.next_line(), "Next: /brainstorm: the Worklist is empty")

    def test_a_worklist_of_rejected_tickets_only_is_empty(self):
        self.write(self.TICKET, ticket(1, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n"))

        self.assert_next("/brainstorm")

    def test_the_line_comes_after_the_numbers(self):
        lines = self.table().splitlines()

        self.assertEqual(lines[-3], "- squash on close: yes")
        self.assertEqual(sum(line.startswith("Next:") for line in lines), 1)

    def test_a_stale_tracker_comes_first_with_its_count(self):
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        self.ready(3, "now")
        self.folder("last-camera", "done")

        self.assertEqual(
            self.next_line(), "Next: /quiz-triage: 2 Tickets are untriaged, the Tracker is stale"
        )

    def test_one_untriaged_ticket_is_counted_in_the_singular(self):
        self.write(self.TICKET, ticket(1))

        self.assertEqual(
            self.next_line(), "Next: /quiz-triage: 1 Ticket is untriaged, the Tracker is stale"
        )

    def test_a_work_folder_with_no_spec_is_never_the_next_step(self):
        self.write("docs/work/full-check/notes.md", "What the check found.\n")
        self.assertEqual(self.next_line(), "Next: /brainstorm: the Worklist is empty")

        self.ready(1, "now")
        self.assert_next("/implement T-1")

    def test_a_work_folder_comes_before_a_ticket(self):
        self.ready(1, "now")
        self.folder("last-camera")

        self.assert_next("/to-spec last-camera")

    def test_a_work_folder_with_every_task_done_goes_to_implement_spec(self):
        self.folder("last-camera", "done", "done")

        self.assertEqual(
            self.next_line(),
            "Next: /implement-spec last-camera: every Task of last-camera is done, "
            "what is left is the review, the End gates and your approval",
        )

    def test_a_work_folder_with_every_task_done_comes_before_one_with_a_claimed_task(self):
        self.folder("a-claimed", "claimed", "done")
        self.folder("b-done", "done")

        self.assert_next("/implement-spec b-done")

    def test_a_work_folder_with_a_claimed_task_comes_before_one_with_open_tasks(self):
        self.folder("a-open", "open", "done")
        self.folder("b-claimed", "open", "claimed")

        self.assertEqual(
            self.next_line(),
            "Next: /implement-spec b-claimed: b-claimed has a claimed Task "
            "(1 open, 1 claimed, 0 done)",
        )

    def test_a_work_folder_with_open_tasks_comes_before_one_with_no_tasks(self):
        self.folder("a-empty")
        self.folder("b-open", "open", "done")

        self.assertEqual(
            self.next_line(),
            "Next: /implement-spec b-open: b-open has Tasks to build (1 open, 0 claimed, 1 done)",
        )

    def test_a_work_folder_with_no_tasks_goes_back_to_to_spec(self):
        self.folder("last-camera")

        self.assertEqual(
            self.next_line(), "Next: /to-spec last-camera: last-camera has a spec and no Tasks yet"
        )

    def test_work_folders_in_the_same_state_come_in_the_tables_order(self):
        self.folder("b-open", "open")
        self.folder("a-open", "open")

        self.assert_next("/implement-spec a-open")

    def test_a_ticket_ready_to_implement_goes_to_implement(self):
        self.ready(1, "now")

        self.assertEqual(
            self.next_line(),
            "Next: /implement T-1: T-1 is `ready-to-implement`, priority `now`, "
            "with no flag",
        )

    def test_a_ticket_ready_to_spec_goes_to_to_spec_with_its_id(self):
        self.to_spec(1)

        self.assertEqual(
            self.next_line(),
            "Next: /to-spec T-1: T-1 is `ready-to-spec`, priority `next`, with no flag",
        )

    def test_a_ticket_to_investigate_goes_to_triage(self):
        self.write(self.TICKET, ticket(1, {"triage": "needs-investigation"}))

        self.assertEqual(
            self.next_line(), "Next: /triage T-1: T-1 is `needs-investigation`, with no flag"
        )

    def test_a_ticket_to_grill_goes_to_grill(self):
        fields = {"triage": "needs-grilling", "priority": "later"}
        body = "\n## Open decisions\n\n- Where?: *fine for grilling*\n"
        self.write(self.TICKET, ticket(1, fields, body))

        self.assertEqual(
            self.next_line(),
            "Next: /grill T-1: T-1 is `needs-grilling`, priority `later`, "
            "with no flag",
        )

    def test_a_ticket_with_a_point_worth_more_brainstorming_goes_to_brainstorm(self):
        fields = {"triage": "needs-grilling", "priority": "later"}
        body = (
            "\n## Open decisions\n\n- Where?: *fine for grilling*\n"
            "- Is a map the right tool at all?: *Worth more brainstorming*.\n"
        )
        self.write(self.TICKET, ticket(1, fields, body))

        self.assertEqual(
            self.next_line(),
            "Next: /brainstorm T-1: T-1 is `needs-grilling`, priority `later`, "
            "with no flag, and a point is worth more brainstorming",
        )

    def test_a_point_settled_out_of_brainstorming_no_longer_sends_to_brainstorm(self):
        body = (
            "\nLanded: worth more brainstorming once, now settled.\n"
            "\n## Open decisions\n\n- Where? (no longer worth more brainstorming, see above)\n"
            "- Which key?: *not worth more brainstorming*\n"
        )
        self.write(self.TICKET, ticket(1, {"triage": "needs-grilling"}, body))

        self.assert_next("/grill T-1")

    def test_tickets_come_by_priority(self):
        self.ready(1, "later")
        self.ready(2, "next")
        self.ready(3, "now")

        self.assert_next("/implement T-3")

    def test_a_ticket_with_no_priority_comes_after_later(self):
        self.write(self.TICKET, ticket(1, {"triage": "needs-investigation"}))
        self.ready(2, "later")

        self.assert_next("/implement T-2")

    def test_tickets_of_one_priority_come_in_the_tables_order(self):
        self.ready(7, "now")
        self.to_spec(4, "now")

        self.assert_next("/to-spec T-4")

    def test_of_two_tickets_of_one_priority_the_older_filed_one_is_named(self):
        self.ready(1, filed="2026-11-20")
        self.ready("kal3", filed="2026-10-31")

        self.assert_next("/implement T-kal3")

    def test_a_blocked_ticket_is_passed_over(self):
        self.ready(1, "now", blocked_by="[T-2]")
        self.ready(2, "later")

        self.assert_next("/implement T-2")

    def test_a_ticket_in_progress_is_passed_over_for_its_work_folder(self):
        self.ready(1, "now")
        self.ready(2, "later")
        self.folder("last-camera", "open", closes="T-1")

        self.assert_next("/implement-spec last-camera")

    def test_a_stale_ticket_is_passed_over(self):
        self.ready(1, "now")
        self.commit(date=days_ago(120))
        self.ready(2, "later")

        self.assert_next("/implement T-2")

    def test_a_ticket_waiting_on_the_user_is_passed_over(self):
        self.waiting(1, priority="now")
        self.ready(2, "later")

        self.assert_next("/implement T-2")

    def test_a_ticket_off_the_ladder_goes_to_triage(self):
        self.off_ladder(1)
        self.waiting(2)

        self.assertEqual(
            self.next_line(),
            "Next: /triage T-1: T-1 is off the ladder, `tickets check` says what is wrong with it",
        )

    def test_a_ticket_with_a_skill_comes_before_one_off_the_ladder(self):
        self.off_ladder(1, "now")
        self.ready(2, "later")

        self.assert_next("/implement T-2")

    def test_tickets_off_the_ladder_come_in_the_tables_order(self):
        self.off_ladder(1, "later")
        self.off_ladder(2, "now")

        self.assert_next("/triage T-2")

    def test_tickets_that_only_wait_go_to_quiz_triage(self):
        self.waiting(1)

        self.assertEqual(
            self.next_line(),
            "Next: /quiz-triage: nothing open leads to a skill, "
            "a triage pass goes back over every open Ticket",
        )

    def test_a_work_folder_comes_before_a_ticket_off_the_ladder(self):
        self.off_ladder(1, "now")
        self.folder("last-camera")

        self.assert_next("/to-spec last-camera")

    def test_tickets_that_are_only_stale_go_to_quiz_triage(self):
        self.ready(1, "now")
        self.commit(date=days_ago(120))

        self.assert_next("/quiz-triage")

    def test_tickets_that_only_block_each_other_go_to_quiz_triage(self):
        self.ready(1, blocked_by="[T-2]")
        self.ready(2, blocked_by="[T-1]")

        self.assert_next("/quiz-triage")

    def test_a_work_folder_off_the_ladder_goes_to_quiz_triage(self):
        self.write("docs/work/last-camera/01-step.md", task(1))

        self.assert_next("/quiz-triage")

    def test_a_work_folder_off_the_ladder_is_passed_over(self):
        self.write("docs/work/a-broken/01-step.md", task(1))
        self.folder("b-empty")

        self.assert_next("/to-spec b-empty")


class NextCleanupTest(NextCase):
    """Rule 3: a local branch merged into the default branch goes to /cleanup."""

    def setUp(self):
        super().setUp()
        self.commit()
        self.git("branch", "-M", "main")

    def merged(self, name):
        """A branch whose one commit is merged into main."""
        self.git("checkout", "-q", "-b", name)
        self.commit_work(name)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", f"merge {name}", name)

    def two_commits(self, name):
        """A branch of two commits, not merged: main is checked out again."""
        self.git("checkout", "-q", "-b", name)
        self.commit_work(f"{name}-1")
        self.commit_work(f"{name}-2")
        self.git("checkout", "-q", "main")

    def test_a_merged_branch_goes_to_cleanup(self):
        self.merged("old-camera")

        self.assertEqual(
            self.next_line(),
            "Next: /cleanup old-camera: branch old-camera is merged into main",
        )

    def test_a_worktree_on_a_merged_branch_goes_to_cleanup_and_names_the_worktree(self):
        self.merged("old-camera")
        side = self.tmp / "project-old-camera"
        self.git("worktree", "add", "-q", str(side), "old-camera")

        self.assertEqual(
            self.next_line(),
            "Next: /cleanup old-camera: branch old-camera is merged into main, "
            f"its worktree is {side}",
        )
        self.assertIn(f"- worktree: {side} (on old-camera, merged into main)", self.table())

    def test_a_work_folder_comes_before_a_merged_branch(self):
        self.merged("old-camera")
        self.folder("last-camera", "open")

        self.assert_next("/implement-spec last-camera")

    def test_a_merged_branch_comes_before_a_ticket(self):
        self.merged("old-camera")
        self.ready(1, "now")

        self.assert_next("/cleanup old-camera")

    def test_a_squash_merged_branch_goes_to_cleanup(self):
        self.two_commits("old-camera")
        self.git("merge", "-q", "--squash", "old-camera")
        self.git("commit", "-q", "-m", "squash old-camera")

        self.assert_next("/cleanup old-camera")

    def test_a_cherry_picked_branch_goes_to_cleanup(self):
        self.two_commits("old-camera")
        self.git("cherry-pick", "old-camera~1", "old-camera")

        self.assert_next("/cleanup old-camera")

    def test_a_stale_tracker_comes_before_a_merged_branch(self):
        self.merged("old-camera")
        self.write(self.TICKET, ticket(1))

        self.assert_next("/quiz-triage")

    def test_a_merged_branch_whose_work_folder_is_still_there_is_passed_over(self):
        self.merged("last-camera")
        self.write("docs/work/last-camera/01-step.md", task(1))

        self.assert_next("/quiz-triage")

    def test_a_branch_with_work_to_merge_is_passed_over(self):
        self.two_commits("last-camera")

        self.assert_next("/brainstorm")

    def test_a_merged_branch_a_built_ticket_waits_on_is_passed_over(self):
        self.merged("fix-map")
        waiting = "\n## Waiting on\n\nApproval of the build: 1a2b3c4..5d6e7f8 on fix-map\n"
        values = {"triage": "needs-human", "priority": "next"}
        self.write(self.TICKET, ticket(1, values, BRIEF + waiting))

        self.assert_next("/implement T-1")

    def test_a_merged_branch_a_built_ticket_on_another_branch_waits_on_goes_to_cleanup(self):
        self.merged("old-camera")
        waiting = "\n## Waiting on\n\nApproval of the build: 1a2b3c4..5d6e7f8 on main\n"
        values = {"triage": "needs-human", "priority": "next"}
        self.write(self.TICKET, ticket(1, values, BRIEF + waiting))

        self.assert_next("/cleanup old-camera")


class NextForTicketsTest(NextCase):
    """Given Ticket IDs: the line for those Tickets, against the whole Worklist."""

    def test_the_line_follows_the_rows(self):
        self.ready(1)

        lines = self.table("T-1").splitlines()

        self.assertTrue(lines[-3].startswith("| T-1 |"))
        self.assertEqual(lines[-2], "")
        self.assertTrue(lines[-1].startswith("Next: /implement T-1: "))

    def test_it_is_the_given_ticket_and_not_the_first_of_the_worklist(self):
        self.ready(1, "now")
        self.ready(2, "later")
        self.folder("last-camera", "open")

        self.assertEqual(
            self.next_line("T-2"),
            "Next: /implement T-2: T-2 is `ready-to-implement`, priority `later`, "
            "with no flag",
        )

    def test_a_stale_tracker_still_comes_first_and_names_the_tickets_that_wait(self):
        self.ready(1)
        self.ready(2)
        self.write("docs/tickets/map/T-3-c.md", ticket(3))

        self.assertEqual(
            self.next_line("T-2", "T-1"),
            "Next: /quiz-triage: 1 Ticket is untriaged, the Tracker is stale, "
            "T-1 T-2 wait behind it",
        )

    def test_a_stale_tracker_names_one_ticket_in_the_singular_and_no_rejected_one(self):
        self.ready(1)
        self.write(
            "docs/tickets/map/T-2-x.md", ticket(2, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n")
        )
        self.write("docs/tickets/map/T-3-c.md", ticket(3))

        self.assertEqual(
            self.next_line("T-1", "T-2"),
            "Next: /quiz-triage: 1 Ticket is untriaged, the Tracker is stale, T-1 waits behind it",
        )
        self.assertEqual(
            self.next_line("T-2"),
            "Next: /quiz-triage: 1 Ticket is untriaged, the Tracker is stale",
        )

    def test_of_several_tickets_the_first_by_priority_is_named(self):
        self.ready(1, "later")
        self.ready(2, "now")
        self.ready(3, "next")

        self.assert_next("/implement T-2", "T-1", "T-2", "T-3")

    def test_of_several_tickets_of_one_priority_the_first_in_the_tables_order_is_named(self):
        self.ready(1)
        self.ready(2)

        self.assert_next("/implement T-1", "T-2", "T-1")

    def test_a_blocked_ticket_stands_in_through_its_first_open_blocker(self):
        self.ready(1, "now", blocked_by="[T-9, T-3, T-2]")
        self.ready(2, "next")
        self.to_spec(3, "later")

        self.assertEqual(
            self.next_line("T-1"),
            "Next: /to-spec T-3: T-1 is blocked by T-3: T-3 is `ready-to-spec`, "
            "priority `later`, with no flag",
        )

    def test_a_blocker_is_followed_from_a_word_to_a_number_and_back(self):
        self.ready("ivi8", blocked_by="[T-38]")
        self.ready(38, blocked_by="[T-kal3]")
        self.ready("kal3")

        self.assertEqual(
            self.next_line("T-ivi8"),
            "Next: /implement T-kal3: T-ivi8 is blocked by T-38: T-38 is blocked by T-kal3: "
            "T-kal3 is `ready-to-implement`, priority `next`, with no flag",
        )
        self.assert_next("/implement T-kal3")

    def test_word_tickets_that_block_each_other_are_a_loop(self):
        self.ready("ivi8", blocked_by="[T-kal3]")
        self.ready("kal3", blocked_by="[T-ivi8]")

        self.assertIn("in a loop", self.next_line("T-ivi8"))

    def test_a_blocker_that_is_blocked_stands_in_through_its_own_blocker(self):
        self.ready(1, blocked_by="[T-2]")
        self.ready(2, blocked_by="[T-3]")
        self.ready(3)

        self.assert_next("/implement T-3", "T-1")

    def test_a_ticket_in_progress_stands_in_through_its_work_folder(self):
        self.to_spec(1)
        self.folder("last-camera", "open", "done", closes="T-1")

        self.assertEqual(
            self.next_line("T-1"),
            "Next: /implement-spec last-camera: T-1 is in progress in last-camera: "
            "last-camera has Tasks to build (1 open, 0 claimed, 1 done)",
        )

    def test_a_ticket_off_the_ladder_goes_to_triage(self):
        self.off_ladder(1)
        self.ready(2)

        self.assert_next("/triage T-1", "T-1")

    def test_a_ticket_with_a_skill_comes_before_one_off_the_ladder(self):
        self.off_ladder(1, "now")
        self.ready(2, "later")

        self.assert_next("/implement T-2", "T-1", "T-2")

    def test_of_several_tickets_off_the_ladder_the_first_in_the_tables_order_is_named(self):
        self.off_ladder(1, "later")
        self.off_ladder(2, "now")

        self.assert_next("/triage T-2", "T-1", "T-2")

    def test_a_ticket_blocked_by_one_off_the_ladder_goes_to_triage_of_the_blocker(self):
        self.ready(1, "now", blocked_by="[T-2]")
        self.off_ladder(2)
        self.ready(3, "later")

        self.assert_next("/triage T-2", "T-1")
        self.assert_next("/implement T-3", "T-1", "T-3")

    def test_a_ticket_blocked_and_in_progress_stands_in_through_its_blocker(self):
        self.ready(1, blocked_by="[T-2]")
        self.ready(2)
        self.folder("last-camera", "open", closes="T-1")

        self.assert_next("/implement T-2", "T-1")

    def test_a_ticket_in_several_work_folders_stands_in_through_the_one_finishing_first(self):
        self.to_spec(1)
        self.folder("a-empty", closes="T-1")
        self.folder("b-done", "done", closes="T-1")
        self.write("docs/work/c-broken/01-step.md", task(1))

        self.assert_next("/implement-spec b-done", "T-1")

    def test_a_stale_ticket_leads_to_no_skill_even_blocked(self):
        self.ready(1, blocked_by="[T-2]")
        self.commit(date=days_ago(120))
        self.ready(2)

        self.assertRegex(self.next_line("T-1"), r"^Next: /implement T-2: T-1 is stale, ")

    def test_tickets_that_lead_to_no_skill_fall_back_on_the_whole_worklist(self):
        self.waiting(1)
        self.write(
            "docs/tickets/map/T-2-x.md", ticket(2, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n")
        )
        self.ready(3)

        self.assertEqual(
            self.next_line("T-1", "T-2"),
            "Next: /implement T-3: T-1 waits on the user, T-2 is rejected; on the whole "
            "Worklist, T-3 is `ready-to-implement`, priority `next`, with no flag",
        )

    def test_a_stale_ticket_leads_to_no_skill(self):
        self.ready(1)
        self.commit(date=days_ago(120))
        self.ready(2)

        self.assertRegex(
            self.next_line("T-1"),
            r"^Next: /implement T-2: T-1 is stale, yours to decide; on the whole Worklist, T-2 ",
        )

    def test_a_ticket_blocked_by_one_that_waits_leads_to_no_skill(self):
        self.ready(1, blocked_by="[T-2]")
        self.waiting(2)

        self.assertEqual(
            self.next_line("T-1"),
            "Next: /quiz-triage: T-1 is blocked by T-2: T-2 waits on the user; on the whole "
            "Worklist, nothing open leads to a skill, "
            "a triage pass goes back over every open Ticket",
        )

    def test_tickets_blocking_each_other_lead_to_no_skill(self):
        self.ready(1, blocked_by="[T-2]")
        self.ready(2, blocked_by="[T-1]")

        self.assertRegex(
            self.next_line("T-1"),
            r"^Next: /quiz-triage: T-1 is blocked by T-2: T-2 is blocked by T-1, in a loop; ",
        )

    def test_a_ticket_in_a_work_folder_off_the_ladder_leads_to_no_skill(self):
        self.to_spec(1)
        self.write(
            "docs/work/last-camera/spec.md", "---\ndate: 2026-11-20\ncloses: [T-1]\n---\n# Spec\n"
        )
        self.write("docs/work/last-camera/01-step.md", task(1, {"status": "started"}))

        self.assertRegex(
            self.next_line("T-1"),
            r"^Next: /quiz-triage: T-1 is in progress in last-camera, which is off the ladder; ",
        )


class BuiltTicketTest(NextCase):
    """A Ticket `/implement` built and reported: `needs-human`, its Brief kept, awaiting approval."""

    APPROVAL = "Approval of the build: 1a2b3c4..5d6e7f8 on main"

    def built(self, waiting=APPROVAL, brief=BRIEF, **fields):
        body = f"{brief}\n## Waiting on\n\n{waiting}\n"
        values = {"triage": "needs-human", "priority": "next", **fields}
        self.write(self.TICKET, ticket(1, values, body))

    def test_goes_to_implement_because_it_awaits_the_users_approval(self):
        self.built()

        self.assertEqual(self.next_skill("T-1"), "/implement T-1")
        self.assertEqual(
            self.next_line(),
            "Next: /implement T-1: T-1 is built, awaits your approval: 1a2b3c4..5d6e7f8 on main",
        )

    def test_guard_lets_it_through_and_names_the_build(self):
        self.built()

        result = self.tickets("guard", "T-1")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout,
            "T-1: the map loses its position\n"
            "built, awaits your approval: 1a2b3c4..5d6e7f8 on main\n",
        )

    def test_check_accepts_its_brief_above_its_waiting_on(self):
        self.built()

        result = self.tickets("check")

        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_check_reports_an_approval_line_not_in_its_form(self):
        self.built(waiting="Approval of the build: 5d6e7f8 on main")

        result = self.tickets("check")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout,
            f"{self.TICKET}: the approval line must read "
            "`Approval of the build: <first>..<last> on <branch>`\n",
        )
        self.assertEqual(self.next_skill("T-1"), "the user")

    def test_without_the_line_it_still_waits_on_the_user_and_guard_refuses_it(self):
        self.built(waiting="The user's decision on the colour.")

        self.assertEqual(self.next_skill("T-1"), "the user")
        self.assertRegex(self.next_line(), r"^Next: /quiz-triage: ")
        result = self.tickets("guard", "T-1")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("T-1 is `needs-human`, not `ready-to-implement`", result.stdout)

    def test_the_line_under_another_section_is_not_read(self):
        self.built(brief=BRIEF + f"\n{self.APPROVAL}\n", waiting="A key.")

        self.assertEqual(self.next_skill("T-1"), "the user")
        self.assertEqual(self.tickets("guard", "T-1").returncode, 1)

    def test_guard_refuses_it_with_no_criterion_in_the_brief_above_its_waiting_on(self):
        self.built(brief="\n## Brief\n\nMake it stay.\n")

        result = self.tickets("guard", "T-1")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout,
            "T-1 has no acceptance criterion (a `- [ ]` line under `## Brief`, just above "
            "`## Waiting on`)\n",
        )

    def test_guard_still_refuses_it_in_a_work_folder(self):
        self.built()
        self.folder("last-camera", "open", closes="T-1")

        result = self.tickets("guard", "T-1")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("in progress in the Work folder last-camera", result.stdout)

    def test_it_comes_before_a_ticket_to_build_whatever_their_priorities(self):
        self.built(priority="later")
        self.ready(2, "now")

        self.assert_next("/implement T-1")
        self.assert_next("/implement T-1", "T-2", "T-1")

    def test_a_work_folder_still_comes_first(self):
        self.built()
        self.folder("last-camera", "open")

        self.assert_next("/implement-spec last-camera")

    def test_given_alone_it_leads_to_implement(self):
        self.built()
        self.ready(2, "now")

        self.assert_next("/implement T-1", "T-1")


class CloseCase(TrackerCase):
    TICKET = "docs/tickets/map/T-1-the-map-loses-its-position.md"
    FOLDER = "docs/work/last-camera"
    SPEC = FOLDER + "/spec.md"
    PLAN = FOLDER + "/plan.md"
    TASKS = [FOLDER + "/01-remember-the-camera.md", FOLDER + "/02-restore-it.md"]
    ARCHIVE = "docs/specs-archives/2026-11-20-last-camera.md"

    def work_folder(self, statuses=("done", "done"), closes="[T-1]"):
        """A Work folder closing T-1, beside T-2 which it does not close."""
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/recording/T-2-other.md", ticket(2))
        self.write(self.SPEC, SPEC.replace("closes: []", f"closes: {closes}"))
        self.write(self.PLAN, "# Plan\n")
        for number, (path, status) in enumerate(zip(self.TASKS, statuses), 1):
            self.write(path, task(number, {"status": status}))
        self.commit()

    def close(self, *args):
        return self.tickets("close", *args)

    def assertClosed(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assertCheckPasses(self):
        result = self.tickets("check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def files(self):
        return sorted(
            path.relative_to(self.repo).as_posix()
            for path in (self.repo / "docs").rglob("*")
            if path.is_file()
        )


class CloseWorkFolderTest(CloseCase):
    def test_refuses_while_a_task_is_not_done_and_changes_nothing(self):
        for statuses in (("done", "open"), ("claimed", "done")):
            with self.subTest(statuses=statuses):
                self.work_folder(statuses)
                before = self.files()

                result = self.close("last-camera")

                self.assertEqual(result.returncode, 1)
                not_done = "02" if statuses[1] == "open" else "01"
                self.assertIn(f"last-camera/{not_done}", result.stderr)
                self.assertEqual(self.files(), before)

    def test_refuses_while_a_criterion_is_not_ticked_and_changes_nothing(self):
        self.work_folder()
        self.write(self.TASKS[0], task(1, {"status": "done"}, "\n- [ ] it works\n* [ ] it lasts\n"))
        self.write(self.TASKS[1], task(2, {"status": "done"}, UNTICKED))
        self.commit()
        before = self.files()

        result = self.close("last-camera")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stderr.splitlines(),
            [
                f"tickets: {self.TASKS[0]}: acceptance criterion not ticked: it works",
                f"tickets: {self.TASKS[0]}: acceptance criterion not ticked: it lasts",
                f"tickets: {self.TASKS[1]}: acceptance criterion not ticked: "
                "the map opens where it was left",
            ],
        )
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.files(), before)

    def test_closes_once_the_criterion_is_ticked_and_committed(self):
        self.work_folder()
        self.write(self.TASKS[1], task(2, {"status": "done"}, UNTICKED))
        self.commit()
        refused = self.close("last-camera")
        self.write(self.TASKS[1], task(2, {"status": "done"}, UNTICKED.replace("[ ]", "[X]")))
        self.commit()

        result = self.close("last-camera")

        self.assertEqual(refused.returncode, 1)
        self.assertClosed(result)
        self.assertFalse(self.exists(self.FOLDER))

    def test_closes_whatever_the_user_checks_of_the_plan_say(self):
        self.work_folder()
        checks = "\n## User checks\n\n- [ ] open the map: it shows where it was left\n"
        self.write(self.PLAN, "# Plan\n" + checks)
        self.commit()

        self.assertClosed(self.close("last-camera"))

        self.assertFalse(self.exists(self.FOLDER))

    def test_an_unticked_box_in_a_code_block_is_not_a_criterion(self):
        self.work_folder()
        example = "\n- [x] it works\n\n```markdown\n- [ ] an example\n```\n"
        self.write(self.TASKS[0], task(1, {"status": "done"}, example))
        self.commit()

        self.assertClosed(self.close("last-camera"))

    def test_deletes_the_tickets_in_closes_the_tasks_and_the_plan(self):
        self.work_folder()

        self.assertClosed(self.close("last-camera"))

        self.assertFalse(self.exists(self.TICKET))
        self.assertFalse(self.exists(self.FOLDER))
        self.assertTrue(self.exists("docs/tickets/recording/T-2-other.md"))

    def test_moves_the_spec_to_the_archive_under_its_date(self):
        self.work_folder()
        spec = (self.repo / self.SPEC).read_text()

        self.assertClosed(self.close("last-camera"))

        self.assertEqual((self.repo / self.ARCHIVE).read_text(), spec)

    def test_says_what_it_did(self):
        self.work_folder()

        result = self.close("last-camera")

        self.assertEqual(
            result.stdout.splitlines(),
            [
                f"deleted {self.TICKET}",
                f"deleted {self.TASKS[0]}",
                f"deleted {self.TASKS[1]}",
                f"deleted {self.PLAN}",
                f"archived {self.SPEC} as {self.ARCHIVE}",
            ],
        )

    def test_a_ticket_named_twice_in_closes_is_deleted_once(self):
        for closes in ("[T-1, T-1]", "[T-1, T-01]"):
            with self.subTest(closes=closes):
                self.work_folder(closes=closes)

                result = self.close("last-camera")

                self.assertClosed(result)
                self.assertEqual(
                    result.stdout.splitlines(),
                    [
                        f"deleted {self.TICKET}",
                        f"deleted {self.TASKS[0]}",
                        f"deleted {self.TASKS[1]}",
                        f"deleted {self.PLAN}",
                        f"archived {self.SPEC} as {self.ARCHIVE}",
                    ],
                )
                self.assertFalse(self.exists(self.FOLDER))
                self.assertCheckPasses()
                (self.repo / self.ARCHIVE).unlink()

    def test_the_worklist_conforms_after_the_close_out(self):
        self.work_folder()

        self.assertClosed(self.close("last-camera"))

        self.assertCheckPasses()

    def test_a_closed_ticket_no_longer_blocks_the_others(self):
        self.work_folder()
        other = "docs/tickets/recording/T-2-other.md"
        self.write(other, ticket(2, {"blocked_by": "[T-1, T-3]"}))
        self.write("docs/tickets/map/T-3-c.md", ticket(3, {"blocked_by": "\n  - T-1  # first"}))

        result = self.close("last-camera")

        self.assertClosed(result)
        self.assertIn("blocked_by: [T-3]\n", (self.repo / other).read_text())
        self.assertIn("blocked_by: []\n", (self.repo / "docs/tickets/map/T-3-c.md").read_text())
        self.assertIn("removed T-1 from `blocked_by` in docs/tickets/map/T-3-c.md", result.stdout)
        self.assertCheckPasses()

    def test_a_blocker_list_keeps_its_other_items_and_its_line_endings(self):
        self.work_folder()
        other = self.repo / "docs/tickets/recording/T-2-other.md"
        text = ticket(2, {"blocked_by": "\n  - T-01\n  - T-3"}).replace("\n", "\r\n")
        other.write_bytes(text.encode())
        self.write("docs/tickets/map/T-3-c.md", ticket(3))

        self.assertClosed(self.close("last-camera"))

        self.assertEqual(other.read_bytes(), text.replace("  - T-01\r\n", "").encode())
        self.assertCheckPasses()

    def test_a_closed_ticket_leaves_the_closes_of_another_spec(self):
        self.work_folder()
        other = "docs/work/offline-maps/spec.md"
        self.write(other, SPEC.replace("closes: []", "closes: [T-1, T-2]"))

        result = self.close("last-camera")

        self.assertClosed(result)
        self.assertIn("closes: [T-2]\n", (self.repo / other).read_text())
        self.assertCheckPasses()

    def test_refuses_while_a_file_it_would_delete_is_not_committed(self):
        self.work_folder()
        self.write(self.TASKS[1], task(2, {"status": "done"}, "\n- [x] it works, twice\n"))
        before = self.files()

        result = self.close("last-camera")

        self.assertEqual(result.returncode, 1)
        self.assertIn(self.TASKS[1], result.stderr)
        self.assertNotIn(self.TASKS[0], result.stderr)
        self.assertEqual(self.files(), before)

    def test_takes_the_slug_with_a_trailing_slash(self):
        self.work_folder()

        self.assertClosed(self.close("last-camera/"))

        self.assertTrue(self.exists(self.ARCHIVE))

    def test_leaves_other_files_of_the_work_folder_and_says_so(self):
        self.work_folder()
        self.write(self.FOLDER + "/notes.md", "Free notes.\n")

        result = self.close("last-camera")

        self.assertClosed(result)
        self.assertTrue(self.exists(self.FOLDER + "/notes.md"))
        self.assertTrue(self.exists(self.ARCHIVE))
        self.assertIn(f"left {self.FOLDER}/notes.md", result.stdout)

    def test_refuses_a_work_folder_with_no_task(self):
        self.work_folder()
        for path in self.TASKS:
            (self.repo / path).unlink()

        result = self.close("last-camera")

        self.assertEqual(result.returncode, 1)
        self.assertIn('tickets close last-camera --abandon "<reason>"', result.stderr)
        self.assertTrue(self.exists(self.TICKET))
        self.assertTrue(self.exists(self.SPEC))

    def test_refuses_when_the_archive_already_holds_that_spec(self):
        self.work_folder()
        self.write(self.ARCHIVE, "An older one.\n")

        result = self.close("last-camera")

        self.assertEqual(result.returncode, 2)
        self.assertIn(self.ARCHIVE, result.stderr)
        self.assertTrue(self.exists(self.TICKET))
        self.assertEqual((self.repo / self.ARCHIVE).read_text(), "An older one.\n")

    def test_refuses_a_spec_with_no_usable_date(self):
        self.work_folder()
        self.write(self.SPEC, "---\ndate: soon\ncloses: [T-1]\n---\n# Last camera\n")

        result = self.close("last-camera")

        self.assertEqual(result.returncode, 2)
        self.assertIn("date", result.stderr)
        self.assertTrue(self.exists(self.TICKET))
        self.assertTrue(self.exists(self.TASKS[0]))

    def test_refuses_a_slug_that_is_no_work_folder(self):
        result = self.close("offline-maps")

        self.assertEqual(result.returncode, 2)
        self.assertIn("offline-maps", result.stderr)

    def test_a_rejected_ticket_in_closes_is_kept(self):
        self.work_folder()
        self.write(self.TICKET, ticket(1, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n"))

        result = self.close("last-camera")

        self.assertClosed(result)
        self.assertTrue(self.exists(self.TICKET))
        self.assertIn("kept T-1", result.stdout)


class CloseWordTicketTest(CloseCase):
    """The Close-out where the Tickets have a word for ID, beside a numbered one."""

    WORD = "docs/tickets/map/T-ivi8-a.md"
    OTHER = "docs/tickets/recording/T-38-b.md"

    def setUp(self):
        super().setUp()
        self.write(self.WORD, ticket("ivi8"))
        self.write(self.OTHER, ticket(38, {"blocked_by": "[T-ivi8, T-kal3]"}))
        self.write("docs/tickets/map/T-kal3-c.md", ticket("kal3"))

    def test_closes_that_ticket_and_takes_its_id_out_of_the_lists(self):
        self.commit()

        result = self.close("T-ivi8")

        self.assertClosed(result)
        self.assertEqual(
            result.stdout.splitlines(),
            [f"deleted {self.WORD}", f"removed T-ivi8 from `blocked_by` in {self.OTHER}"],
        )
        self.assertIn("blocked_by: [T-kal3]", (self.repo / self.OTHER).read_text())
        self.assertCheckPasses()

    def test_refuses_a_ticket_that_a_work_folder_closes(self):
        self.work_folder(closes="[T-ivi8]")

        result = self.close("T-ivi8")

        self.assertEqual(result.returncode, 1)
        self.assertIn("T-ivi8 is closed by the Work folder last-camera", result.stderr)
        self.assertTrue(self.exists(self.WORD))

    def test_refuses_an_id_that_is_no_ticket(self):
        result = self.close("T-zul4")

        self.assertEqual(result.returncode, 2)
        self.assertIn("no Ticket T-zul4 in the Tracker", result.stderr)

    def test_takes_the_id_in_any_case_with_or_without_its_prefix(self):
        self.commit()

        for given, path in [
            *((form, self.WORD) for form in ["ivi8", "T-ivi8", "t-IVI8", "Tivi8"]),
            *((form, self.OTHER) for form in ["38", "T38", "t-38", "T-38"]),
        ]:
            with self.subTest(given):
                result = self.close(given)

                self.assertClosed(result)
                self.assertEqual(result.stdout.splitlines()[0], f"deleted {path}")
                self.git("checkout", "-q", "--", "docs")

    def test_an_id_in_any_form_that_is_no_ticket_and_no_folder_stops(self):
        for given in ["zul4", "T9", "t-zul4", "T-9"]:
            with self.subTest(given):
                result = self.close(given)

                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stderr, f"tickets: no Ticket {given} in the Tracker\n")

    def test_what_is_not_an_id_is_the_name_of_a_work_folder(self):
        for given in ["last-camera", "T--ivi8", "ivi08"]:
            with self.subTest(given):
                result = self.close(given)

                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stderr, f"tickets: no Work folder docs/work/{given}\n")

    def folder_named(self, name, closes="[]"):
        """A Work folder of that name, its work done."""
        self.write(f"docs/work/{name}/spec.md", SPEC.replace("closes: []", f"closes: {closes}"))
        self.write(f"docs/work/{name}/01-step.md", task(1, {"status": "done"}))
        self.commit()

    def test_a_work_folder_named_like_an_id_is_closed_when_no_ticket_has_that_id(self):
        for name in ["zul4", "99", "t-5"]:
            with self.subTest(name):
                self.folder_named(name)

                self.assertClosed(self.close(name))

                self.assertTrue(self.exists(f"docs/specs-archives/2026-11-20-{name}.md"))
                self.assertTrue(self.exists(self.WORD))

    def test_a_name_that_is_both_a_ticket_and_a_work_folder_closes_neither(self):
        for name, ticket_id in [("ivi8", "T-ivi8"), ("38", "T-38"), ("tivi8", "T-ivi8")]:
            with self.subTest(name):
                self.folder_named(name)
                before = self.files()

                result = self.close(name)

                self.assertEqual(result.returncode, 2)
                self.assertIn(f"`{ticket_id}`", result.stderr)
                self.assertIn(f"`{name}/`", result.stderr)
                self.assertEqual(self.files(), before)

    def test_the_prefix_names_the_ticket_and_a_final_slash_the_work_folder(self):
        self.folder_named("ivi8")

        self.assertClosed(self.close("ivi8/"))
        self.assertTrue(self.exists("docs/specs-archives/2026-11-20-ivi8.md"))
        self.assertTrue(self.exists(self.WORD))

        self.git("checkout", "-q", "--", "docs")
        self.assertClosed(self.close("T-ivi8"))
        self.assertFalse(self.exists(self.WORD))
        self.assertTrue(self.exists("docs/work/ivi8/spec.md"))

    def test_a_work_folder_named_after_the_ticket_it_closes_is_what_the_name_means(self):
        self.folder_named("ivi8", closes="[T-ivi8]")

        self.assertClosed(self.close("ivi8"))

        self.assertTrue(self.exists("docs/specs-archives/2026-11-20-ivi8.md"))
        self.assertFalse(self.exists(self.WORD))

    def test_abandon_takes_the_work_folder_whatever_ticket_shares_its_name(self):
        self.folder_named("ivi8")

        self.assertClosed(self.close("ivi8", "--abandon", "dropped"))

        self.assertFalse(self.exists("docs/work/ivi8"))
        self.assertTrue(self.exists(self.WORD))

    def test_abandon_refuses_a_ticket_in_any_form(self):
        self.commit()

        for given in ["T-ivi8", "ivi8", "T38"]:
            with self.subTest(given):
                result = self.close(given, "--abandon", "dropped")

                self.assertEqual(result.returncode, 2)
                self.assertIn("`--abandon` is for a Work folder", result.stderr)

    def test_closing_the_work_folder_deletes_it_and_the_numbered_one(self):
        self.work_folder(closes="[T-ivi8, T-38]")

        self.assertClosed(self.close("last-camera"))

        self.assertFalse(self.exists(self.WORD))
        self.assertFalse(self.exists(self.OTHER))
        self.assertTrue(self.exists("docs/tickets/map/T-kal3-c.md"))
        self.assertTrue(self.exists(self.TICKET))
        self.assertCheckPasses()


class CloseFreeFormFolderTest(CloseCase):
    """A Work folder with no spec and no Task: notes kept while some work went on."""

    FOLDER = "docs/work/full-check"
    NOTES = [FOLDER + "/notes.md", FOLDER + "/screens/home.png"]

    def setUp(self):
        super().setUp()
        for path in self.NOTES:
            self.write(path, "found\n")
        self.commit()

    def test_deletes_the_folder_and_archives_nothing(self):
        result = self.close("full-check")

        self.assertClosed(result)
        self.assertFalse(self.exists(self.FOLDER))
        self.assertFalse(self.exists("docs/specs-archives"))
        self.assertEqual(
            result.stdout.splitlines(), [f"deleted {path}" for path in sorted(self.NOTES)]
        )
        self.assertCheckPasses()

    def test_refuses_while_a_file_is_not_committed(self):
        self.write(self.NOTES[0], "found more\n")

        result = self.close("full-check")

        self.assertEqual(result.returncode, 1)
        self.assertIn(self.NOTES[0], result.stderr)
        self.assertTrue(self.exists(self.NOTES[1]))

    def test_refuses_to_abandon_it(self):
        result = self.close("full-check", "--abandon", "dropped")

        self.assertEqual(result.returncode, 2)
        self.assertIn("tickets close full-check", result.stderr)
        self.assertTrue(self.exists(self.NOTES[0]))


class CloseTicketTest(CloseCase):
    def test_deletes_that_ticket_only(self):
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/recording/T-2-other.md", ticket(2, {"blocked_by": "[T-1]"}))
        self.commit()

        result = self.close("T-1")

        self.assertClosed(result)
        self.assertFalse(self.exists(self.TICKET))
        self.assertTrue(self.exists("docs/tickets/recording/T-2-other.md"))
        self.assertEqual(result.stdout.splitlines()[0], f"deleted {self.TICKET}")
        self.assertCheckPasses()

    def test_refuses_an_id_that_is_no_ticket(self):
        result = self.close("T-9")

        self.assertEqual(result.returncode, 2)
        self.assertIn("T-9", result.stderr)

    def test_refuses_a_ticket_that_a_work_folder_closes(self):
        self.work_folder()

        result = self.close("T-1")

        self.assertEqual(result.returncode, 1)
        self.assertIn("last-camera", result.stderr)
        self.assertTrue(self.exists(self.TICKET))

    def test_refuses_a_ticket_that_is_not_committed(self):
        self.write(self.TICKET, ticket(1))

        result = self.close("T-1")

        self.assertEqual(result.returncode, 1)
        self.assertIn(self.TICKET, result.stderr)
        self.assertTrue(self.exists(self.TICKET))

    def test_stops_on_an_id_carried_by_two_files(self):
        self.write(self.TICKET, ticket(1))
        self.write("docs/tickets/recording/T-1-twin.md", ticket(1))
        self.commit()

        result = self.close("T-1")

        self.assertEqual(result.returncode, 2)
        self.assertTrue(self.exists(self.TICKET))
        self.assertTrue(self.exists("docs/tickets/recording/T-1-twin.md"))

    def test_refuses_a_rejected_ticket(self):
        self.write(self.TICKET, ticket(1, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n"))

        result = self.close("T-1")

        self.assertEqual(result.returncode, 1)
        self.assertIn("rejected", result.stderr)
        self.assertTrue(self.exists(self.TICKET))


class CloseAbandonTest(CloseCase):
    REASON = 'Superseded: the "follow" mode covers it'

    def test_archives_the_spec_marked_abandoned_with_the_reason(self):
        self.work_folder(("done", "open"))

        self.assertClosed(self.close("--abandon", self.REASON, "last-camera"))

        archived = (self.repo / self.ARCHIVE).read_text()
        self.assertEqual(
            archived,
            "---\ndate: 2026-11-20\ncloses: [T-1]\nstatus: abandoned\n"
            'reason: "Superseded: the \\"follow\\" mode covers it"\n---\n# Last camera\n',
        )

    def test_abandons_a_work_folder_with_a_criterion_not_ticked(self):
        self.work_folder()
        self.write(self.TASKS[1], task(2, {"status": "done"}, UNTICKED))
        self.commit()

        self.assertClosed(self.close("last-camera", "--abandon", self.REASON))

        self.assertFalse(self.exists(self.FOLDER))
        self.assertTrue(self.exists(self.TICKET))

    def test_deletes_the_tasks_and_the_plan_and_leaves_the_tickets(self):
        self.work_folder(("done", "open"))

        self.assertClosed(self.close("last-camera", "--abandon", self.REASON))

        self.assertFalse(self.exists(self.FOLDER))
        self.assertTrue(self.exists(self.TICKET))
        self.assertTrue(self.exists("docs/tickets/recording/T-2-other.md"))
        self.assertCheckPasses()

    def test_abandons_a_work_folder_that_has_no_task_yet(self):
        self.write(self.SPEC, SPEC)
        self.commit()

        self.assertClosed(self.close("last-camera", "--abandon", self.REASON))

        self.assertTrue(self.exists(self.ARCHIVE))
        self.assertFalse(self.exists(self.FOLDER))

    def test_refuses_an_empty_reason(self):
        self.work_folder()

        result = self.close("last-camera", "--abandon", "  ")

        self.assertEqual(result.returncode, 2)
        self.assertIn("reason", result.stderr)
        self.assertTrue(self.exists(self.SPEC))

    def test_refuses_to_abandon_a_ticket(self):
        self.write(self.TICKET, ticket(1))

        result = self.close("T-1", "--abandon", self.REASON)

        self.assertEqual(result.returncode, 2)
        self.assertTrue(self.exists(self.TICKET))


class GuardTest(TrackerCase):
    """`guard`: whether /implement may build a Ticket by itself."""

    TICKET = "docs/tickets/map/T-1-the-map-loses-its-position.md"

    def guard(self, fields=None, body=BRIEF):
        self.write(self.TICKET, ticket(1, {**READY, **(fields or {})}, body))
        return self.tickets("guard", "T-1")

    def assertRefused(self, result, *words):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 1, result.stdout)
        for word in words:
            self.assertIn(word, lines[0])

    def test_passes_a_ready_ticket_and_prints_its_title(self):
        result = self.guard()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "T-1: the map loses its position\n")

    def test_passes_a_ready_word_ticket_and_prints_its_title(self):
        self.write("docs/tickets/map/T-ivi8-a.md", ticket("ivi8", READY, BRIEF))

        result = self.tickets("guard", "T-ivi8")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "T-ivi8: the map loses its position\n")

    def test_takes_the_id_in_any_case_with_or_without_its_prefix(self):
        for key in [38, "ivi8"]:
            self.write(f"docs/tickets/map/T-{key}-x.md", ticket(key, READY, BRIEF))

        for given, shown in [
            *((form, "T-ivi8") for form in ["ivi8", "T-ivi8", "t-IVI8", "Tivi8"]),
            *((form, "T-38") for form in ["38", "T38", "t-38", "T-38"]),
        ]:
            with self.subTest(given):
                result = self.tickets("guard", given)

                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout, f"{shown}: the map loses its position\n")

    def test_stops_on_what_names_no_ticket_and_repeats_it(self):
        self.write(self.TICKET, ticket(1, READY, BRIEF))

        for given in ["zul4", "T9", "T-9", "T--1", "last-camera"]:
            with self.subTest(given):
                result = self.tickets("guard", given)

                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stderr, f"tickets: no Ticket {given} in the Tracker\n")

    def test_refuses_a_word_ticket_that_is_blocked_and_in_progress(self):
        self.write(
            "docs/tickets/map/T-ivi8-a.md",
            ticket("ivi8", {**READY, "blocked_by": "[T-38, T-kal3]"}, BRIEF),
        )
        self.write("docs/tickets/map/T-38-b.md", ticket(38))
        self.write("docs/tickets/map/T-kal3-c.md", ticket("kal3"))
        self.write("docs/work/last-camera/spec.md", SPEC.replace("closes: []", "closes: [T-ivi8]"))

        result = self.tickets("guard", "T-ivi8")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "T-ivi8 is blocked by T-38 T-kal3, still open",
                "T-ivi8 is in progress in the Work folder last-camera, which builds it",
            ],
        )

    def test_refuses_a_label_that_is_not_ready_to_implement(self):
        result = self.guard({"triage": "needs-triage"})

        self.assertRefused(result, "T-1", "`needs-triage`", "`ready-to-implement`")

    def test_refuses_a_ticket_to_spec_naming_its_label(self):
        result = self.guard(TO_SPEC)

        self.assertRefused(result, "T-1 is `ready-to-spec`, not `ready-to-implement`")

    def test_refuses_a_ticket_blocked_by_an_open_ticket(self):
        self.write("docs/tickets/recording/T-2-other.md", ticket(2))
        self.write("docs/tickets/recording/T-3-third.md", ticket(3))

        self.assertRefused(self.guard({"blocked_by": "[T-2, T-3]"}), "blocked by T-2 T-3")

    def test_a_rejected_blocker_does_not_block(self):
        rejected = ticket(2, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n")
        self.write("docs/tickets/recording/T-2-other.md", rejected)

        self.assertEqual(self.guard({"blocked_by": "[T-2]"}).returncode, 0)

    def test_refuses_a_ticket_without_acceptance_criteria(self):
        result = self.guard(body="\n## Brief\n\nMake it stay.\n")

        self.assertRefused(result, "no acceptance criterion")

    def test_says_every_reason_at_once(self):
        self.write("docs/tickets/recording/T-2-other.md", ticket(2))

        result = self.guard({"triage": "needs-triage", "blocked_by": "[T-2]"}, "")

        self.assertEqual(result.returncode, 1)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 3, result.stdout)
        for line, word in zip(lines, ["`needs-triage`", "blocked by T-2", "criterion"]):
            self.assertIn(word, line)

    def test_refuses_a_rejected_ticket(self):
        result = self.guard({"triage": "rejected"}, BRIEF + "\n## Rejected\n\nNo.\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("T-1 is `rejected`: it will not be done", result.stdout.splitlines())

    def test_refuses_a_ticket_that_a_work_folder_closes(self):
        self.write("docs/work/last-camera/spec.md", SPEC.replace("closes: []", "closes: [T-1]"))

        self.assertRefused(self.guard(), "in progress in the Work folder last-camera")

    def test_reads_the_criteria_in_the_last_section_as_check_does(self):
        result = self.guard(body=BRIEF + "\n## Notes\n\nLater.\n")

        self.assertRefused(result, "no acceptance criterion")

    def test_stops_on_an_id_carried_by_two_files(self):
        self.write("docs/tickets/recording/T-1-twin.md", ticket(1, READY, BRIEF))

        result = self.guard()

        self.assertEqual(result.returncode, 2)
        self.assertIn("docs/tickets/recording/T-1-twin.md", result.stderr)

    def test_stops_on_an_id_that_is_no_ticket(self):
        result = self.tickets("guard", "T-9")

        self.assertEqual(result.returncode, 2)
        self.assertIn("T-9", result.stderr)

    def test_refuses_a_ticket_that_cannot_be_read(self):
        self.write(self.TICKET, "# T-1: no frontmatter\n")

        result = self.tickets("guard", "T-1")

        self.assertRefused(result, "no frontmatter", "`tickets check`")


class SharedIdTest(TrackerCase):
    """Two Ticket files under one ID: every command says so, and none acts on that ID."""

    OTHER = "docs/tickets/map/T-5-other.md"

    def pair(self, key, areas=("map", "recording"), second=None):
        """Two ready Tickets under one ID, `second` being the fields and body of the second.
        Returns their paths."""
        paths = [f"docs/tickets/{area}/T-{key}-{name}.md" for area, name in zip(areas, "ab")]
        self.write(paths[0], ticket(key, READY, BRIEF))
        self.write(paths[1], ticket(key, *(second or (READY, BRIEF))))
        return paths

    def warning(self, key, paths):
        return f"warning: T-{key} names two Tickets: {', '.join(paths)}\n"

    def test_table_warns_naming_both_files_then_prints_the_whole_table(self):
        for key, areas in [(1, ("map", "recording")), ("ivi8", ("map", "map"))]:
            with self.subTest(key):
                paths = self.pair(key, areas)

                result = self.tickets("table")

                self.assertEqual(result.returncode, 0, result.stderr)
                warning = self.warning(key, paths)
                self.assertTrue(result.stdout.startswith(warning + "## Tickets\n"), result.stdout)
                self.assertEqual(result.stdout.count(f"\n| T-{key} |"), 2)
                self.assertIn("\nNext: ", result.stdout)
                for path in paths:
                    (self.repo / path).unlink()

    def contents(self):
        """Every file of the Worklist with its text."""
        files = (path for path in (self.repo / "docs").rglob("*") if path.is_file())
        return {path.relative_to(self.repo).as_posix(): path.read_text() for path in files}

    def assertRefuses(self, result, key, paths):
        """The refusal is one line, printed under the warning, and nothing else is."""
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, self.warning(key, paths))
        self.assertEqual(
            result.stderr,
            f"tickets: T-{key} names two Tickets: {', '.join(paths)}: rename one by hand "
            "(file name, title, mentions), then run again\n",
        )

    def test_a_command_given_that_id_refuses_and_changes_no_file(self):
        self.write(self.OTHER, ticket(5, READY, BRIEF))
        for key, typed in [(1, ["T-1", "1"]), ("ivi8", ["T-ivi8", "IVI8"])]:
            paths = self.pair(key)
            self.commit()
            before = self.contents()
            for given in typed:
                for args in (["table"], ["table", "T-5"], ["guard"], ["close"]):
                    with self.subTest(args=args, given=given):
                        self.assertRefuses(self.tickets(*args, given), key, paths)
                        self.assertEqual(self.contents(), before)
            for path in paths:
                (self.repo / path).unlink()

    def test_an_open_ticket_and_a_rejected_one_share_an_id_too(self):
        rejected = {"triage": "rejected"}, "\n## Rejected\n\nNo.\n"
        paths = self.pair(1, second=rejected)
        self.commit()

        self.assertTrue(self.tickets("table").stdout.startswith(self.warning(1, paths)))
        for command in ("table", "guard", "close"):
            with self.subTest(command):
                self.assertRefuses(self.tickets(command, "T-1"), 1, paths)
        self.assertTrue(all(self.exists(path) for path in paths))

    def test_guard_and_close_on_another_ticket_warn_and_do_their_work(self):
        paths = self.pair(1)
        self.write(self.OTHER, ticket(5, READY, BRIEF))
        self.commit()

        guarded = self.tickets("guard", "T-5")
        closed = self.tickets("close", "T-5")

        self.assertEqual(guarded.returncode, 0, guarded.stderr)
        self.assertEqual(
            guarded.stdout, self.warning(1, paths) + "T-5: the map loses its position\n"
        )
        self.assertEqual(closed.returncode, 0, closed.stderr)
        self.assertEqual(closed.stdout, self.warning(1, paths) + f"deleted {self.OTHER}\n")
        self.assertFalse(self.exists(self.OTHER))
        self.assertTrue(all(self.exists(path) for path in paths))

    def work_folder(self, closes):
        self.write("docs/work/last-camera/spec.md", SPEC.replace("closes: []", f"closes: {closes}"))
        self.write("docs/work/last-camera/01-one-step.md", task(1, {"status": "done"}))
        self.commit()

    def test_close_refuses_a_work_folder_that_closes_that_id_and_changes_no_file(self):
        self.write(self.OTHER, ticket(5, READY, BRIEF))
        rejected = {"triage": "rejected"}, "\n## Rejected\n\nNo.\n"
        for second in (None, rejected):
            with self.subTest(second=second):
                paths = self.pair(1, second=second)
                self.work_folder("[T-5, T-1]")
                before = self.contents()

                self.assertRefuses(self.tickets("close", "last-camera"), 1, paths)

                self.assertEqual(self.contents(), before)

    def test_close_on_a_work_folder_that_does_not_close_that_id_warns_and_closes_it(self):
        paths = self.pair(1)
        self.write(self.OTHER, ticket(5, READY, BRIEF))
        self.work_folder("[T-5]")

        result = self.tickets("close", "last-camera")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith(self.warning(1, paths)), result.stdout)
        self.assertFalse(self.exists("docs/work/last-camera"))
        self.assertFalse(self.exists(self.OTHER))
        self.assertTrue(all(self.exists(path) for path in paths))

    def test_a_work_folder_that_closes_that_id_may_still_be_abandoned(self):
        paths = self.pair(1)
        self.work_folder("[T-1]")

        result = self.tickets("close", "last-camera", "--abandon", "superseded")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith(self.warning(1, paths)), result.stdout)
        self.assertFalse(self.exists("docs/work/last-camera"))
        self.assertTrue(all(self.exists(path) for path in paths))

    def test_search_warns_then_prints_its_matches(self):
        paths = self.pair("ivi8")

        result = self.tickets("search", "restart")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(
            result.stdout.startswith(self.warning("ivi8", paths) + "2 of 2 files match `restart`"),
            result.stdout,
        )
        for path in paths:
            self.assertIn(f"\n==> {path}: restart\n", result.stdout)

    def test_every_shared_id_has_its_warning_in_the_order_of_the_ids(self):
        words, tens, twos = self.pair("ivi8"), self.pair(10), self.pair(2)
        third = "docs/tickets/recording/T-2-c.md"
        self.write(third, ticket(2, READY, BRIEF))

        output = self.tickets("table").stdout

        self.assertEqual(
            output[: output.index("## Tickets")],
            f"warning: T-2 names 3 Tickets: {', '.join([*twos, third])}\n"
            + self.warning(10, tens)
            + self.warning("ivi8", words),
        )

    def test_with_no_shared_id_nothing_is_said_of_it(self):
        self.write(self.OTHER, ticket(5, READY, BRIEF))
        self.write("docs/tickets/recording/T-50-b.md", ticket(50))
        self.commit()

        for line in ("table", "table T-5", "search map", "guard T-5", "close T-5"):
            with self.subTest(line):
                result = self.tickets(*line.split())

                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertNotRegex(result.stdout, "warning:|names two")


class DiffTest(TrackerCase):
    """`diff`: how far the work since a commit is from the diff threshold."""

    def setUp(self):
        super().setUp()
        self.commit("base")
        self.git("tag", "base")

    def diff(self, base="base"):
        return self.tickets("diff", base)

    def change(self, *paths):
        for path in paths:
            self.write(path, "changed\n")

    def counted(self, result):
        return [line[2:] for line in result.stdout.splitlines() if line.startswith("- ")]

    def test_counts_nothing_when_nothing_changed(self):
        result = self.diff()

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout, "0 files changed since base, within the diff threshold of 8\n"
        )

    def test_counts_committed_uncommitted_and_new_files(self):
        self.change("src/a.py", "src/b.py")
        self.commit()
        self.change("src/b.py", "src/c.py")
        self.git("add", "src/c.py")
        self.change("src/d.py")

        result = self.diff()

        self.assertEqual(self.counted(result), ["src/a.py", "src/b.py", "src/c.py", "src/d.py"])
        self.assertEqual(result.stdout.splitlines()[0][:16], "4 files changed ")

    def test_counts_a_deleted_file(self):
        self.change("src/a.py")
        self.commit()
        self.git("tag", "later")
        (self.repo / "src/a.py").unlink()

        self.assertEqual(self.counted(self.diff("later")), ["src/a.py"])

    def test_leaves_tests_out(self):
        self.change(
            "tests/helper.py",
            "src/__tests__/map.ts",
            "src/test_map.py",
            "src/map_test.go",
            "src/map.test.ts",
            "src/map.spec.ts",
            "src/map_spec.rb",
            "app/src/test/java/MapChecks.kt",
            "Tests/MapChecks.swift",
            "spec/map.rb",
            "e2e/map.ts",
            "conftest.py",
            "src/latest.py",
            "src/ABTest.tsx",
        )

        self.assertEqual(self.counted(self.diff()), ["src/ABTest.tsx", "src/latest.py"])

    def test_leaves_docs_out(self):
        self.change(
            "docs/tickets/map/T-1-x.md",
            "README.md",
            "pkg/readme.txt",
            "README.zh.md",
            "CHANGELOG.md",
            "src/notes.md",
        )

        self.assertEqual(self.counted(self.diff()), ["src/notes.md"])

    def test_says_one_file_in_the_singular(self):
        self.change("src/a.py")

        self.assertEqual(self.diff().stdout.splitlines()[0][:15], "1 file changed ")

    def test_leaves_ignored_files_out(self):
        self.write(".gitignore", "build/\n")
        self.change("build/out.js")

        self.assertEqual(self.counted(self.diff()), [".gitignore"])

    def test_the_threshold_itself_is_within(self):
        self.change(*(f"src/{number}.py" for number in range(8)))

        result = self.diff()

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("within the diff threshold of 8", result.stdout.splitlines()[0])

    def test_one_file_more_is_past_the_threshold(self):
        self.change(*(f"src/{number}.py" for number in range(9)))

        result = self.diff()

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(
            result.stdout.splitlines()[0],
            "9 files changed since base, past the diff threshold of 8",
        )

    def test_reads_the_threshold_from_the_project_part(self):
        self.write("docs/agents/ticket-tracker.md", "---\nareas: [map]\ndiff_threshold: 2\n---\n")
        self.change("src/a.py", "src/b.py", "src/c.py")

        result = self.diff()

        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("past the diff threshold of 2", result.stdout)

    def test_runs_from_a_subfolder(self):
        self.change("src/a.py", "lib/b.py")

        result = self.tickets("diff", "base", cwd=self.repo / "src")

        self.assertEqual(self.counted(result), ["lib/b.py", "src/a.py"])

    def test_uses_the_default_threshold_in_a_repo_with_no_project_part(self):
        (self.repo / PROJECT_PART_PATH).unlink()
        self.commit("no tracker")
        self.git("tag", "bare")
        self.change(*(f"src/{number}.py" for number in range(9)))

        result = self.diff("bare")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("past the diff threshold of 8", result.stdout)

    def test_stops_on_a_threshold_it_cannot_read(self):
        self.write("docs/agents/ticket-tracker.md", "---\nareas: [map]\ndiff_threshold: many\n---\n")

        result = self.diff()

        self.assertEqual(result.returncode, 2)
        self.assertIn("`diff_threshold`", result.stderr)

    def test_stops_on_a_base_that_is_no_commit(self):
        result = self.diff("nowhere")

        self.assertEqual(result.returncode, 2)
        self.assertIn("nowhere", result.stderr)


def unmarked(text):
    """The code given, `{dot}` read as a dot and `{_}` as nothing: so this file, itself a test
    file, holds no skip or focus marker that `tickets audit` would list in this repo."""
    return text.replace("{dot}", ".").replace("{_}", "")


class AuditTest(TrackerCase):
    """`audit`: what the work since a commit did to the tests and the acceptance criteria."""

    def setUp(self):
        super().setUp()
        self.write("tests/test_map.py", "def test_position():\n    pass\n")
        self.commit("base")
        self.git("tag", "base")

    def audit(self, base="base", cwd=None):
        result = self.tickets("audit", base, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.splitlines()

    def test_lists_a_deleted_test_file(self):
        (self.repo / "tests/test_map.py").unlink()

        self.assertEqual(self.audit(), ["tests/test_map.py: test file deleted"])

    def test_lists_a_test_file_deleted_in_a_commit_and_one_moved_out_of_the_tests(self):
        self.write("src/map.test.ts", "it('keeps the camera', () => {})\n")
        self.commit()
        self.git("tag", "with-ts")
        self.git("rm", "-q", "src/map.test.ts")
        self.commit()
        self.git("mv", "tests/test_map.py", "map_checks.py")

        self.assertEqual(
            self.audit("with-ts"),
            ["src/map.test.ts: test file deleted", "tests/test_map.py: test file deleted"],
        )

    def test_leaves_a_test_file_moved_to_another_test_name_out(self):
        self.git("mv", "tests/test_map.py", "tests/test_camera.py")

        self.assertEqual(self.audit(), [])

    def test_lists_each_skip_or_focus_marker_added_in_a_test_file_with_its_line(self):
        self.write("src/map.test.ts", "it('opens', () => {})\n")
        self.commit()
        self.git("tag", "with-ts")
        self.write(
            "src/map.test.ts",
            unmarked("it{dot}only('opens', () => {})\nx{_}it('moves', () => {})\n"),
        )
        self.commit()
        self.write(
            "tests/test_map.py",
            unmarked("import unittest\n\n@unittest{dot}sk{_}ip('flaky')\ndef test_position():\n    pass\n"),
        )
        self.write("tests/test_camera.py", unmarked("@pytest{dot}mark{dot}skipif(True)\ndef test_camera(): pass\n"))

        self.assertEqual(
            self.audit("with-ts"),
            [
                unmarked("src/map.test.ts:1: skip or focus marker added: it{dot}only('opens', () => {})"),
                unmarked("src/map.test.ts:2: skip or focus marker added: x{_}it('moves', () => {})"),
                unmarked("tests/test_camera.py:1: skip or focus marker added: @pytest{dot}mark{dot}skipif(True)"),
                unmarked("tests/test_map.py:3: skip or focus marker added: @unittest{dot}sk{_}ip('flaky')"),
            ],
        )

    def test_knows_the_markers_of_rspec_minitest_xunit_go_and_jest(self):
        lines = [
            "x{_}it 'moves' do",
            "f{_}it \"zooms\" do",
            "sk{_}ip 'not yet'",
            "pen{_}ding(\"later\")",
            "raise unittest{dot}Skip{_}Test('no network')",
            "[Fact(Sk{_}ip = \"flaky\")]",
            "t{dot}Skipf(\"no %s\", name)",
            "test{dot}failing('known bug', () => {})",
        ]
        self.write("spec/map_spec.rb", unmarked("\n".join(lines) + "\n"))

        found = [line.split(": skip or focus marker added: ")[1] for line in self.audit()]

        self.assertEqual(found, [unmarked(line) for line in lines])

    def test_leaves_markers_out_of_files_that_are_not_tests_and_markers_already_there(self):
        self.write("tests/test_map.py", unmarked("@unittest{dot}sk{_}ip('flaky')\ndef test_position():\n    pass\n"))
        self.commit()
        self.git("tag", "skipped")
        self.write("tests/test_map.py", unmarked("@unittest{dot}sk{_}ip('flaky')\ndef test_position():\n    pass\n\n"))
        self.write("src/model.py", unmarked("queue{dot}sk{_}ip(1)\n"))
        self.write("tests/test_model.py", "def test_fit():\n    model.fit(data)\n")

        self.assertEqual(self.audit("skipped"), [])

    def test_lists_each_criterion_changed_in_a_task_or_a_ticket(self):
        task_path = "docs/work/last-camera/01-remember.md"
        ticket_path = "docs/tickets/map/T-1-the-map.md"
        self.write("docs/work/last-camera/spec.md", SPEC)
        self.write(task_path, task(1, body="\n- [ ] it works\n- [ ] it survives a restart\n"))
        self.write(ticket_path, ticket(1, {**READY}, BRIEF + "- [ ] it keeps the zoom\n"))
        self.commit()
        self.git("tag", "planned")
        self.write(task_path, task(1, body="\n- [x] it works\n- [ ] it survives a quick restart\n"))
        self.write(ticket_path, ticket(1, {**READY}, BRIEF))

        self.assertEqual(
            self.audit("planned"),
            [
                f"{ticket_path}: criterion removed: it keeps the zoom",
                f"{task_path}: criterion removed: it survives a restart",
                f"{task_path}: criterion added: it survives a quick restart",
            ],
        )

    def test_lists_the_criteria_of_a_task_deleted_and_not_those_of_a_new_one(self):
        self.write("docs/work/last-camera/spec.md", SPEC)
        self.write("docs/work/last-camera/01-remember.md", task(1))
        self.commit()
        self.git("tag", "planned")
        (self.repo / "docs/work/last-camera/01-remember.md").unlink()
        self.write("docs/work/last-camera/02-restore.md", task(2, body="\n- [ ] it restores\n"))

        self.assertEqual(
            self.audit("planned"),
            ["docs/work/last-camera/01-remember.md: criterion removed: it works"],
        )

    def test_runs_in_a_repo_with_no_tracker(self):
        (self.repo / PROJECT_PART_PATH).unlink()
        self.commit("no tracker")
        self.git("tag", "bare")
        (self.repo / "tests/test_map.py").unlink()

        self.assertEqual(self.audit("bare"), ["tests/test_map.py: test file deleted"])

    def test_stops_on_a_base_that_is_no_commit(self):
        result = self.tickets("audit", "nowhere")

        self.assertEqual(result.returncode, 2)
        self.assertIn("nowhere", result.stderr)

    def test_of_a_range_lists_what_its_commits_did_and_nothing_after_them(self):
        (self.repo / "tests/test_map.py").unlink()
        self.commit()
        self.git("tag", "last")
        skipped = unmarked("@unittest{dot}sk{_}ip('flaky')\ndef test_later(): pass\n")
        self.write("tests/test_camera.py", skipped)
        self.commit()
        self.write("tests/test_zoom.py", skipped)

        self.assertEqual(self.audit("base..last"), ["tests/test_map.py: test file deleted"])

    def test_of_a_range_reads_the_criteria_as_its_last_commit_left_them(self):
        task_path = "docs/work/last-camera/01-remember.md"
        later = "docs/work/last-camera/02-restore.md"
        self.write("docs/work/last-camera/spec.md", SPEC)
        self.write(task_path, task(1, body="\n- [ ] it works\n"))
        self.commit()
        self.git("tag", "planned")
        self.write(task_path, task(1, body="\n- [ ] it mostly works\n"))
        self.write(later, task(2, body="\n- [ ] it restores\n"))
        self.commit()
        self.git("tag", "last")
        self.write(task_path, task(1, body="\n- [ ] it works at last\n"))
        self.write(later, task(2, body="\n- [ ] it restores the zoom\n"))
        self.commit()

        self.assertEqual(
            self.audit("planned..last"),
            [
                f"{task_path}: criterion removed: it works",
                f"{task_path}: criterion added: it mostly works",
            ],
        )

    def test_stops_on_a_range_whose_end_is_no_commit(self):
        result = self.tickets("audit", "base..nowhere")

        self.assertEqual(result.returncode, 2)
        self.assertIn("nowhere", result.stderr)

    def test_prints_nothing_when_the_work_touched_no_test_and_no_criterion(self):
        self.write("tests/test_map.py", "def test_position():\n    assert True\n")
        self.write("src/map.py", "position = None\n")
        self.write(PROJECT_PART_PATH, PROJECT_PART + "\nMore notes.\n")
        self.commit()
        self.write("src/camera.py", "camera = None\n")

        result = self.tickets("audit", "base")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


class SearchTest(TrackerCase):
    """`search`: every Worklist file holding a keyword, printed in full under its path."""

    HYDRATION = "docs/tickets/map/T-1-hydration.md"
    REJECTED = "docs/tickets/recording/T-2-old-camera.md"
    SPEC = "docs/work/last-camera/spec.md"
    TASK = "docs/work/last-camera/01-one-step.md"

    def setUp(self):
        super().setUp()
        self.write(self.HYDRATION, ticket(1, body="A failed Hydration overwrites them.\n"))
        self.write(self.REJECTED, ticket(2, {"triage": "rejected"}, "\n## Rejected\n\nNo.\n"))
        self.write(self.SPEC, SPEC)
        self.write(self.TASK, task(1))

    def search(self, *keywords):
        result = self.tickets("search", *keywords)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def headers(self, output):
        return re.findall(r"(?m)^==> (.*)$", output)

    def test_prints_a_ticket_holding_a_keyword_whatever_the_case_under_its_path(self):
        output = self.search("HYDRATION")

        self.assertEqual(self.headers(output), [f"{self.HYDRATION}: HYDRATION"])
        text = (self.repo / self.HYDRATION).read_text()
        self.assertIn(f"==> {self.HYDRATION}: HYDRATION\n{text}", output)

    def test_leaves_out_a_ticket_holding_no_keyword(self):
        self.write("docs/tickets/map/T-3-offline.md", ticket(3, title="# T-3: offline tiles"))

        output = self.search("hydration")

        self.assertNotIn("T-3-offline", output)

    def test_searches_rejected_tickets(self):
        output = self.search("rejected")

        self.assertEqual(self.headers(output), [f"{self.REJECTED}: rejected"])

    def test_searches_word_tickets_listed_after_the_numbered_ones_of_their_area(self):
        self.write("docs/tickets/map/T-ivi8-a.md", ticket("ivi8", body="Hydration again.\n"))
        self.write("docs/tickets/map/T-10-b.md", ticket(10, body="Hydration, still.\n"))

        output = self.search("hydration")

        self.assertEqual(
            self.headers(output),
            [
                f"{self.HYDRATION}: hydration",
                "docs/tickets/map/T-10-b.md: hydration",
                "docs/tickets/map/T-ivi8-a.md: hydration",
            ],
        )

    def test_searches_the_spec_and_the_tasks_of_every_work_folder(self):
        self.write("docs/work/offline/spec.md", SPEC.replace("Last camera", "Offline"))
        self.write("docs/work/offline/02-tiles.md", task(2))
        self.write("docs/work/offline/plan.md", "# Plan\n\nLast camera, step by step.\n")

        output = self.search("last camera", "what to build")

        self.assertEqual(
            self.headers(output),
            [
                f"{self.SPEC}: last camera",
                f"{self.TASK}: what to build",
                "docs/work/offline/02-tiles.md: what to build",
            ],
        )

    def test_names_the_keywords_each_file_holds_in_the_order_given(self):
        output = self.search("restart", "overwrites", "failed")

        self.assertEqual(self.headers(output), [f"{self.HYDRATION}: overwrites, failed"])

    def test_opens_on_how_many_files_match_out_of_how_many_searched(self):
        output = self.search("hydration", "what to build", "zeppelin")

        lines = output.splitlines()
        self.assertEqual(
            lines[0],
            "2 of 4 files match `hydration`, `what to build`, `zeppelin`: "
            "2 Tickets (1 rejected), 1 spec, 1 Task searched",
        )
        self.assertEqual(lines[1], "no file holds `zeppelin`")

    def test_with_no_match_says_so_and_how_many_files_it_searched(self):
        output = self.search("zeppelin")

        self.assertEqual(
            output,
            "no file matches `zeppelin`: 4 files searched, "
            "2 Tickets (1 rejected), 1 spec, 1 Task\n",
        )

    def test_a_keyword_given_twice_whatever_the_case_counts_once(self):
        output = self.search("Hydration", "hydration", "FAILED")

        self.assertTrue(output.startswith("1 of 4 files match `Hydration`, `FAILED`: "), output)
        self.assertEqual(self.headers(output), [f"{self.HYDRATION}: Hydration, FAILED"])

    def test_names_a_file_it_cannot_read_and_searches_the_others(self):
        (self.repo / self.TASK).write_bytes(b"---\nstatus: open\n---\n\xff hydration\n")

        output = self.search("hydration")

        self.assertIn(f"\n{self.TASK}: not UTF-8 text, not searched\n", output)
        self.assertEqual(self.headers(output), [f"{self.HYDRATION}: hydration"])

    def test_a_blank_keyword_stops_it(self):
        result = self.tickets("search", "hydration", " ")

        self.assertEqual(result.returncode, 2)
        self.assertIn("keyword", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_it_needs_a_keyword(self):
        self.assertEqual(self.tickets("search").returncode, 2)


class UpgradeCase(TrackerCase):
    """A Tracker from when every Ticket held a `size` field."""

    TICKET = "docs/tickets/map/T-1-the-map-loses-its-position.md"

    def contents(self):
        """The bytes of every file under `docs/`, by path."""
        files = (path for path in (self.repo / "docs").rglob("*") if path.is_file())
        return {path.relative_to(self.repo).as_posix(): path.read_bytes() for path in files}


class UpgradeTest(UpgradeCase):
    """`upgrade`: takes the `size` field out of a Tracker, once."""

    def upgrade(self, code=0):
        result = self.tickets("upgrade")
        self.assertEqual((result.returncode, result.stderr), (code, ""), result.stdout)
        return result.stdout

    def test_takes_the_size_out_of_every_ticket_and_keeps_its_label(self):
        waiting = "\n## Waiting on\n\nA key.\n"
        decisions = "\n## Open decisions\n\n- which?\n"
        rejected = "\n## Rejected\n\nNo.\n"
        cases = [
            ("needs-triage", "", ""),
            ("needs-investigation", "M", ""),
            ("needs-human", "M", waiting),
            ("needs-grilling", "L", decisions),
            ("ready-to-implement", "S", BRIEF),
            ("rejected", "M", rejected),
        ]
        for key, (label, size, body) in enumerate(cases, 1):
            text = ticket(key, {"triage": label, "size": size}, body)
            self.write(f"docs/tickets/map/T-{key}-x.md", text)

        output = self.upgrade()

        for key, (label, _, body) in enumerate(cases, 1):
            with self.subTest(label):
                text = (self.repo / f"docs/tickets/map/T-{key}-x.md").read_text()
                self.assertEqual(text, ticket(key, {"triage": label}, body))
        self.assertEqual(
            output,
            "6 Tickets: `size` removed\n"
            "0 of them, `ready-to-implement` with M: now `ready-to-spec`\n",
        )
        self.assertEqual(self.tickets("check").returncode, 0)

    def test_a_ticket_ready_to_implement_with_m_becomes_ready_to_spec(self):
        self.write(self.TICKET, ticket(1, {**READY, "size": "M"}, BRIEF))

        output = self.upgrade()

        self.assertEqual((self.repo / self.TICKET).read_text(), ticket(1, TO_SPEC, BRIEF))
        self.assertEqual(
            output,
            "1 Ticket: `size` removed\n"
            "1 of them, `ready-to-implement` with M: now `ready-to-spec`\n",
        )

    def test_changes_nothing_else_in_the_file(self):
        body = "# T-1: a title\r\n\r\nsize: M\r\ntriage: ready-to-implement\r\n"
        before = (
            "\ufeff---\r\ncategory: bug\r\nsize: M   # S | M | L\r\n"
            "triage: ready-to-implement   # never empty\r\norigin: agent\r\n---\r\n"
        )
        after = (
            "\ufeff---\r\ncategory: bug\r\n"
            "triage: ready-to-spec   # never empty\r\norigin: agent\r\n---\r\n"
        )
        path = self.write(self.TICKET, "")
        path.write_bytes((before + body).encode())

        self.upgrade()

        self.assertEqual(path.read_bytes().decode(), after + body)

    def test_a_size_written_as_a_list_goes_whole(self):
        text = ticket(1, {"size": ""})
        self.write(self.TICKET, text.replace("size:\n", "size:\n  - S\n  - M\n"))

        self.upgrade()

        self.assertEqual((self.repo / self.TICKET).read_text(), ticket(1))

    def test_run_again_it_changes_no_file_and_says_so(self):
        self.write(self.TICKET, ticket(1, {**READY, "size": "M"}, BRIEF))
        self.upgrade()
        before = self.contents()

        output = self.upgrade()

        self.assertEqual(output, "this Tracker is already upgraded: no Ticket holds `size`\n")
        self.assertEqual(self.contents(), before)

    def test_commits_nothing(self):
        self.write(self.TICKET, ticket(1, {"size": "S"}))
        self.commit()
        head = self.git("rev-parse", "HEAD").stdout

        self.upgrade()

        self.assertEqual(self.git("rev-parse", "HEAD").stdout, head)
        self.assertEqual(self.git("status", "--porcelain").stdout, f" M {self.TICKET}\n")

    def test_names_a_ticket_it_cannot_read_and_leaves_it(self):
        text = ticket(1, {**READY, "size": "M"}, BRIEF).replace("origin: agent", "origin agent")
        self.write(self.TICKET, text)
        self.write("docs/tickets/map/T-2-b.md", ticket(2, {"size": "S"}))

        output = self.upgrade(code=1)

        self.assertEqual((self.repo / self.TICKET).read_text(), text)
        self.assertIn(
            f"{self.TICKET}: unreadable frontmatter line: origin agent, left as it is\n", output
        )
        self.assertIn("1 Ticket: `size` removed\n", output)
        self.assertIn("the upgrade is not complete: 1 Ticket could not be read", output)

    def test_a_ticket_it_cannot_read_keeps_the_tracker_from_being_upgraded(self):
        text = "---\ntriage: ready-to-implement\nsize: M\n\n# T-1: a title\n"
        self.write(self.TICKET, text)

        output = self.upgrade(code=1)

        self.assertEqual((self.repo / self.TICKET).read_text(), text)
        self.assertIn(f"{self.TICKET}: ", output)
        self.assertIn("the upgrade is not complete: 1 Ticket could not be read", output)
        self.assertNotIn("already upgraded", output)


class NotUpgradedTest(UpgradeCase):
    """While one Ticket holds `size`, every command but `upgrade` stops."""

    COMMANDS = [
        ("new", "--area", "map", "--category", "bug", "--origin", "agent", "Offline maps"),
        ("check",),
        ("table",),
        ("table", "T-2"),
        ("guard", "T-2"),
        ("close", "T-2"),
        ("search", "position"),
        ("diff", "HEAD"),
        ("audit", "HEAD"),
    ]

    def assertStopped(self):
        self.commit()
        before = self.contents()
        for command in self.COMMANDS:
            with self.subTest(" ".join(command)):
                result = self.tickets(*command)

                self.assertEqual((result.returncode, result.stdout), (2, ""), result.stderr)
                self.assertEqual(
                    result.stderr,
                    "tickets: this Tracker still has `size`: run `tickets upgrade`\n",
                )
                self.assertEqual(self.contents(), before)

    def test_each_command_stops_on_one_ticket_with_a_size_and_changes_no_file(self):
        self.write(self.TICKET, ticket(1, {"size": "S"}))
        self.write("docs/tickets/map/T-2-b.md", ticket(2, READY, BRIEF))

        self.assertStopped()

    def test_an_empty_size_and_a_rejected_ticket_count_too(self):
        rejected = {"triage": "rejected", "size": ""}, "\n## Rejected\n\nNo.\n"
        self.write(self.TICKET, ticket(1, *rejected))
        self.write("docs/tickets/map/T-2-b.md", ticket(2, READY, BRIEF))

        self.assertStopped()

    def test_the_help_still_prints(self):
        self.write(self.TICKET, ticket(1, {"size": "S"}))

        for command in ([], ["upgrade"]):
            with self.subTest(command):
                result = self.tickets(*command, "--help")

                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertIn("tickets", result.stdout)

    def test_the_commands_run_once_it_is_upgraded(self):
        self.write(self.TICKET, ticket(1, {**READY, "size": "M"}, BRIEF))
        self.tickets("upgrade")

        self.assertEqual(self.tickets("check").returncode, 0)
        self.assertIn("Next: /to-spec T-1: ", self.tickets("table").stdout)


class HelpTest(TrackerCase):
    """`--help`: the script's own reference, which the Tracker standard points to."""

    # Each command, a phrase of its behaviour, and the exit codes it can end on.
    COMMANDS = {
        "new": ("an ID drawn at random", "02"),
        "check": ("one line per violation", "012"),
        "table": ("Next:", "02"),
        "close": ("--abandon", "012"),
        "guard": ("ready-to-implement", "012"),
        "diff": ("diff threshold", "012"),
        "audit": ("nothing when there is none", "02"),
        "search": ("whatever the case", "02"),
        "upgrade": ("commits nothing", "012"),
    }

    def help(self, *args):
        result = self.tickets(*args, "--help")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_names_every_command(self):
        text = self.help()

        for command in self.COMMANDS:
            self.assertRegex(text, rf"(?m)^    {command} ", command)
        self.assertIn("tickets <command> --help", text)

    def test_gives_the_five_parts_of_the_table(self):
        text = self.help()

        for part in ("Tickets", "Work folders", "Unfinished work", "Warnings", "Numbers"):
            self.assertRegex(text, rf"(?m)^  {part}: ", part)
        for flag in ("blocked by <IDs>", "in progress in <slug>", "stale"):
            self.assertIn(flag, text)

    def test_gives_the_ladder(self):
        text = " ".join(self.help().split())

        for state, step in [
            ("needs-triage", "/quiz-triage"),
            ("needs-investigation", "/triage <id>"),
            ("needs-human", "the user"),
            ("needs-grilling", "/grill <id>"),
            ("needs-grilling, to brainstorm", "/brainstorm <id>"),
            ("ready-to-implement", "/implement <id>"),
            ("ready-to-spec", "/to-spec <id>"),
            ("a spec and no Tasks", "/to-spec <slug>"),
            ("a Task not yet done", "/implement-spec"),
            ("every Task done", "the user's approval, then the Close-out"),
        ]:
            self.assertRegex(text, rf"{state} +{step}", state)
        self.assertIn("off the ladder", text)

    def test_gives_the_ranking(self):
        text = " ".join(self.help().split())

        self.assertIn("Next: /<skill> [argument]: <reason>", text)
        rules = [
            "1. A stale Tracker",
            "2. A Work folder on the ladder",
            "3. A local branch merged into the default branch",
            "4. A Ticket with no flag",
            "5. A Ticket off the ladder",
            "6. Anything else still open",
            "7. An empty Worklist: /brainstorm",
        ]
        places = [text.find(rule) for rule in rules]
        self.assertNotIn(-1, places, rules)
        self.assertEqual(places, sorted(places))
        self.assertIn("(/implement-spec <slug>", text)
        self.assertIn("(/to-spec <slug>", text)

    def test_gives_the_cleanup_rule_and_names_merged_branches(self):
        text = " ".join(self.help("table").split())

        for phrase in (
            "/cleanup <branch>",
            "a worktree on a merged branch",
            "squash-merged",
            "whose Work folder is still there",
            "a built Ticket's approval line names",
            "branch merged into <default>: <branch>",
            "(on <branch>, merged into <default>)",
        ):
            self.assertIn(phrase, text)

    def test_each_command_gives_its_behaviour_and_exit_codes(self):
        for command, (behaviour, codes) in self.COMMANDS.items():
            with self.subTest(command):
                text = self.help(command)

                self.assertIn(behaviour, text)
                exits = text[text.index("\nexit codes:\n") :]
                given = "".join(re.findall(r"(?m)^  (\d)  ", exits))
                self.assertEqual(given, codes)

    def test_the_table_command_gives_the_ladder_the_ranking_and_given_tickets(self):
        text = " ".join(self.help("table").split())

        self.assertIn("off the ladder", text)
        self.assertIn("7. An empty Worklist: /brainstorm", text)
        self.assertIn("tickets table T-3 T-8", text)
        self.assertIn("stands in", text)

    def test_each_command_taking_a_ticket_says_which_forms_of_an_id_it_takes(self):
        for command in ("table", "guard", "close"):
            with self.subTest(command):
                text = " ".join(self.help(command).split())

                self.assertIn("in any case, the `T` and its hyphen optional", text)
                for form in ("ivi8", "T-ivi8", "t-IVI8", "Tivi8", "38", "T38", "T-38"):
                    self.assertIn(f"`{form}`", text)

    def test_each_command_reading_the_tracker_says_what_a_shared_id_does(self):
        for command in ("table", "guard", "close", "search"):
            with self.subTest(command):
                self.assertIn("When two Tickets share an ID", " ".join(self.help(command).split()))

    def test_the_new_command_describes_the_id_and_names_the_seed_variable(self):
        text = " ".join(self.help("new").split())

        self.assertIn("a word then a number from 1 to 99", text)
        for shape in ("VCV", "CVC", "CVCV", "VCVC"):
            self.assertRegex(text, rf"\b{shape}\b")
        self.assertIn("1 time in 182,000", text)
        self.assertIn(SEED, text)

    def test_no_help_mentions_a_counter(self):
        for command in ([], *([command] for command in self.COMMANDS)):
            with self.subTest(command):
                self.assertNotRegex(self.help(*command).lower(), r"counter|next-id|next id")

    def test_the_place_of_a_ticket_id_is_written_as_an_id(self):
        for command in ("table", "guard", "close", "search"):
            with self.subTest(command):
                text = self.help(command)

                self.assertIn("T-<id>", text.partition("When two Tickets share an ID")[0])
                self.assertNotIn("T-<n>", text)

    def test_the_close_command_says_what_a_name_shared_with_a_work_folder_means(self):
        text = " ".join(self.help("close").split())

        self.assertIn("`T-ivi8` is always the Ticket and `ivi8/` the Work folder", text)

    def test_the_audit_command_gives_what_it_lists(self):
        text = " ".join(self.help("audit").split())

        for phrase in (
            "test file deleted",
            "skip or focus marker added",
            "criterion removed",
            "criterion added",
            "the test-file rules of `tickets diff`",
        ):
            self.assertIn(phrase, text)

    def test_the_table_command_gives_the_order_of_tickets(self):
        text = " ".join(self.help("table").split())

        self.assertIn(
            "by priority (now, next, later, none), then by `filed`, oldest first, then by ID, "
            "numbers in their order before words in alphabetical order",
            text,
        )

    def test_the_table_command_documents_the_marks(self):
        text = " ".join(self.help("table").split())

        for phrase in (
            "- <point>: *worth more brainstorming*",
            "- <point>: *fine for grilling*",
            "ends on `: *worth more brainstorming*`",
            "gets /brainstorm <id> when it is to brainstorm, otherwise /grill <id>",
        ):
            self.assertIn(phrase, text)
        self.assertNotIn("/brainstorm or /grill", text)

    def test_table_guard_and_check_document_the_approval_line(self):
        line = "Approval of the build: <first>..<last> on <branch>"
        table = " ".join(self.help("table").split())

        self.assertRegex(table, r"needs-human, built +/implement <id>")
        self.assertIn(line, table)
        self.assertIn("built, awaits your approval", table)
        for command, phrase in [
            ("guard", "built, awaits your approval: <first>..<last> on <branch>"),
            ("check", "its `## Brief` above its `## Waiting on`"),
        ]:
            with self.subTest(command):
                text = " ".join(self.help(command).split())
                self.assertIn(line, text)
                self.assertIn(phrase, text)

    def test_says_that_a_tracker_not_upgraded_stops_the_other_commands(self):
        self.assertIn(
            "While a Ticket still holds the `size` field of an older standard, every command "
            "but `upgrade` stops",
            " ".join(self.help().split()),
        )
        for command in self.COMMANDS:
            if command != "upgrade":
                with self.subTest(command):
                    self.assertIn("a Tracker not upgraded", " ".join(self.help(command).split()))

    def test_an_unknown_command_s_help_exits_2(self):
        result = self.tickets("bogus", "--help")

        self.assertEqual(result.returncode, 2)
        self.assertIn("bogus", result.stderr)

    def test_help_runs_outside_any_repo(self):
        result = self.tickets("--help", cwd=self.tmp)

        self.assertEqual(result.returncode, 0, result.stderr)


class FreshSetup:
    """What /setup-ticket-tracker writes in a fresh repo, read out of SKILL.md itself."""

    def setUp(self):
        super().setUp()
        skill = (SCRIPT.parent / "SKILL.md").read_text()
        template = skill.split("```markdown\n", 1)[1].split("```", 1)[0]
        self.assertIn("areas: [<area>, <area>]\n", template)
        self.assertIn("end_gates: [<gate>, <gate>]\n", template)
        self.assertIn("squash_on_close: <true|false>\n", template)
        self.hook_lines = skill.split("```sh\n# Tracker standard", 1)[1].split("```", 1)[0]
        self.template = template.replace("[<area>, <area>]", "[map, recording]")
        self.write("docs/tickets/map/.gitkeep", "")
        self.write("docs/tickets/recording/.gitkeep", "")

    def project_part(self, gates=None, squash="true"):
        text = self.template.replace("<true|false>", squash)
        if gates is None:
            text = text.replace("end_gates: [<gate>, <gate>]\n", "")
        else:
            text = text.replace("[<gate>, <gate>]", gates)
        self.write(PROJECT_PART_PATH, text)

    def assertConforms(self):
        result = self.tickets("check")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_with_end_gates(self):
        self.project_part(gates='["nix flake check", code-review]')

        self.assertConforms()

    def test_end_gates_declined(self):
        self.project_part()

        self.assertConforms()

    def test_squash_on_close_accepted(self):
        self.project_part(squash="true")

        self.assertConforms()
        self.assertIn("squash on close: yes", self.tickets("table").stdout)

    def test_squash_on_close_declined(self):
        self.project_part(squash="false")

        self.assertConforms()
        self.assertIn("squash on close: no", self.tickets("table").stdout)

    def test_the_first_ticket_is_filed_under_a_drawn_id_with_no_counter(self):
        self.project_part()

        result = self.new(area="recording")

        self.assertFiled(result, "recording", "the-map-loses-its-position")
        self.assertFalse(self.exists("docs/tickets/.next-id"))
        self.assertConforms()

    def test_the_pre_commit_lines_guard_the_worklist_repo(self):
        home = self.tmp / "home"
        (home / ".claude/skills").mkdir(parents=True)
        (home / ".claude/skills/setup-ticket-tracker").symlink_to(SCRIPT.parent)
        git_dir = self.git("rev-parse", "--absolute-git-dir", repo=self.worklist).stdout.strip()
        hook = Path(git_dir) / "hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\n# Tracker standard" + self.hook_lines)
        hook.chmod(0o755)
        self.env["HOME"] = str(home)
        self.project_part()
        self.git("add", "-A", repo=self.worklist)

        conforming = self.git("commit", "-q", "-m", "tracker", repo=self.worklist, check=False)
        self.write("docs/tickets/map/T-1-a.md", ticket(1, {"triage": ""}))
        self.git("add", "-A", repo=self.worklist)
        broken = self.git("commit", "-q", "-m", "ticket", repo=self.worklist, check=False)

        self.assertEqual(conforming.returncode, 0, conforming.stderr)
        self.assertEqual(broken.returncode, 1)
        self.assertIn("docs/tickets/map/T-1-a.md: `triage` is empty", broken.stdout + broken.stderr)


class FreshSetupInTheProjectRepoTest(FreshSetup, TrackerCase):
    SHAPE = "tracked"


class FreshSetupInARepoOfItsOwnTest(FreshSetup, TrackerCase):
    SHAPE = "own"

    def lay_out(self):
        """The repo of its own, behind the `.gitignore` line SKILL.md tells setup to add."""
        skill = (SCRIPT.parent / "SKILL.md").read_text()
        line = skill.split("add the line `", 1)[1].split("`", 1)[0]
        self.write(".gitignore", line + "\n")
        self.init(self.repo / "docs")
        return self.repo / "docs"

    def test_the_project_repo_does_not_see_the_tracker(self):
        self.project_part()

        self.assertEqual(self.git("status", "--porcelain").stdout, "?? .gitignore\n")

    def test_a_worktree_linking_to_the_tracker_does_not_see_it_either(self):
        self.project_part()
        self.git("add", ".gitignore")
        self.git("commit", "-q", "-m", "ignore the tracker")
        side = self.tmp / "side"
        self.git("worktree", "add", "-q", "--detach", str(side))
        (side / "docs").symlink_to(self.repo / "docs")

        self.assertEqual(self.git("status", "--porcelain", repo=side).stdout, "")


class WorklistCase(TrackerCase):
    """A project with one Ticket and one Work folder that closes it, every Task done."""

    TICKET = "docs/tickets/map/T-1-the-map-loses-its-position.md"
    FOLDER = "docs/work/last-camera"
    TASK = FOLDER + "/01-remember-the-camera.md"
    ARCHIVE = "docs/specs-archives/2026-11-20-last-camera.md"
    UNFINISHED = "## Unfinished work\n\n"

    def setUp(self):
        super().setUp()
        self.write(self.TICKET, ticket(1, {**READY}, BRIEF))
        self.write(self.FOLDER + "/spec.md", SPEC.replace("closes: []", "closes: [T-1]"))
        self.write(self.TASK, task(1, {"status": "done"}))

    def unfinished(self, result):
        """The lines `table` printed under "Unfinished work"."""
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout.split(self.UNFINISHED)[1].split("\n\n")[0].splitlines()


class Shapes:
    """Each command, wherever `docs/` is versioned. One subclass per shape."""

    def test_new_files_the_ticket(self):
        result = self.new("Offline maps", area="recording")

        self.assertFiled(result, "recording", "offline-maps")

    def test_check_passes_on_a_conforming_worklist_and_names_a_violation(self):
        result = self.tickets("check")
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

        self.write(self.TICKET, ticket(1, {"triage": ""}))
        result = self.tickets("check")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, f"{self.TICKET}: `triage` is empty\n")

    def test_table_flags_a_ticket_no_commit_touched_for_the_stale_delay(self):
        self.commit(date=days_ago(91))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        self.commit(date=days_ago(3))

        result = self.tickets("table")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("| in progress in last-camera, stale | /implement T-1 |", result.stdout)
        self.assertIn("| T-2 | the map loses its position | needs-triage | - | - |", result.stdout)

    def test_table_lists_the_worklist_files_left_uncommitted(self):
        self.commit()
        self.assertEqual(self.unfinished(self.tickets("table")), ["None."])

        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        self.write(self.TASK, task(1, {"status": "claimed"}))
        self.write("docs/brainstorms/2026-12-08-wide.md", "# Wide\n")

        self.assertEqual(
            self.unfinished(self.tickets("table")),
            [
                "- claimed Task: last-camera/01",
                "- uncommitted: docs/brainstorms/2026-12-08-wide.md",
                "- uncommitted: docs/tickets/map/T-2-b.md",
                f"- uncommitted: {self.TASK}",
            ],
        )

    def test_table_reports_the_branches_of_the_projects_repo_only(self):
        self.commit()
        for repo in dict.fromkeys([self.repo, self.worklist]):
            self.git("branch", "-M", "main", repo=repo)
            self.git("checkout", "-q", "-b", "last-camera", repo=repo)
            self.commit_work(repo=repo)
            self.git("checkout", "-q", "main", repo=repo)

        self.assertEqual(
            self.unfinished(self.tickets("table")), ["- branch not merged into main: last-camera"]
        )

    def test_close_runs_the_close_out_of_committed_work(self):
        self.commit()

        result = self.tickets("close", "last-camera")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f"deleted {self.TICKET}\n", result.stdout)
        self.assertFalse(self.exists(self.TICKET))
        self.assertFalse(self.exists(self.FOLDER))
        self.assertTrue(self.exists(self.ARCHIVE))

    def test_close_refuses_a_file_that_is_not_committed_as_it_stands(self):
        self.commit()
        self.write(self.TASK, task(1, {"status": "done"}, "\n- [x] it works, twice\n"))

        result = self.tickets("close", "last-camera")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("not committed", result.stderr)
        self.assertIn(self.TASK, result.stderr)
        self.assertNotIn(self.TICKET, result.stderr)
        self.assertTrue(self.exists(self.TICKET))
        self.assertFalse(self.exists(self.ARCHIVE))

    def test_close_refuses_a_ticket_never_committed(self):
        self.commit()
        self.write("docs/tickets/map/T-2-b.md", ticket(2))

        result = self.tickets("close", "T-2")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("docs/tickets/map/T-2-b.md", result.stderr)
        self.assertTrue(self.exists("docs/tickets/map/T-2-b.md"))

    def test_guard_reads_the_ticket_and_the_work_folders(self):
        self.write("docs/tickets/map/T-2-b.md", ticket(2, {**READY}, BRIEF))

        allowed = self.tickets("guard", "T-2")
        refused = self.tickets("guard", "T-1")

        self.assertEqual((allowed.returncode, allowed.stdout), (0, "T-2: the map loses its position\n"))
        self.assertEqual(refused.returncode, 1)
        self.assertIn("in progress in the Work folder last-camera", refused.stdout)

    def test_diff_counts_the_projects_files_and_not_the_worklist(self):
        self.write("docs/agents/ticket-tracker.md", "---\nareas: [map]\ndiff_threshold: 1\n---\n")
        self.commit("base")
        self.git("tag", "base")
        self.write("src/a.py", "changed\n")
        self.commit()
        self.write("src/b.py", "changed\n")
        self.write("docs/tickets/map/T-2-b.md", ticket(2))

        result = self.tickets("diff", "base")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout,
            "2 files changed since base, past the diff threshold of 1\n- src/a.py\n- src/b.py\n",
        )

    def test_audit_reads_the_tests_in_the_project_and_the_criteria_in_the_worklist(self):
        self.write("tests/test_map.py", "def test_position():\n    pass\n")
        self.commit("base", date=days_ago(2))
        self.git("tag", "base")
        self.write(self.TASK, task(1, {"status": "done"}, "\n- [x] it works, mostly\n"))
        self.commit("criterion edited", date=days_ago(1))
        self.write(self.TICKET, ticket(1, {**READY}))
        (self.repo / "tests/test_map.py").unlink()

        result = self.tickets("audit", "base")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                "tests/test_map.py: test file deleted",
                f"{self.TICKET}: criterion removed: the position survives a restart",
                f"{self.TASK}: criterion removed: it works",
                f"{self.TASK}: criterion added: it works, mostly",
            ],
        )


    def test_audit_reads_a_task_written_after_the_base_from_its_first_commit(self):
        self.commit("base", date=days_ago(2))
        self.git("tag", "base")
        later = self.FOLDER + "/02-restore-the-camera.md"
        self.write(later, task(2, body="\n- [ ] the camera comes back\n"))
        self.commit("Task written", date=days_ago(1))
        self.write(later, task(2, {"status": "done"}, "\n- [x] the camera mostly comes back\n"))
        self.commit("criterion edited")

        result = self.tickets("audit", "base")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                f"{later}: criterion removed: the camera comes back",
                f"{later}: criterion added: the camera mostly comes back",
            ],
        )

    def test_audit_of_a_range_reads_the_worklist_up_to_the_date_of_its_last_commit(self):
        self.commit("base", date=days_ago(3))
        self.git("tag", "base")
        self.write(self.TASK, task(1, {"status": "done"}, "\n- [x] it works, mostly\n"))
        self.commit("criterion edited", date=days_ago(2))
        self.git("tag", "last")
        self.write(self.TICKET, ticket(1, {**READY}))
        self.commit("criterion removed later", date=days_ago(1))

        result = self.tickets("audit", "base..last")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout.splitlines(),
            [
                f"{self.TASK}: criterion removed: it works",
                f"{self.TASK}: criterion added: it works, mostly",
            ],
        )

    def test_search_prints_the_worklist_paths_from_the_projects_root(self):
        result = self.tickets("search", "it works", "last camera")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            re.findall(r"(?m)^==> (.*)$", result.stdout),
            [f"{self.FOLDER}/spec.md: last camera", f"{self.TASK}: it works"],
        )


class TrackedInTheProjectTest(Shapes, WorklistCase):
    SHAPE = "tracked"


class RepoOfItsOwnTest(Shapes, WorklistCase):
    SHAPE = "own"


class LinkedIntoABiggerRepoTest(Shapes, WorklistCase):
    SHAPE = "linked"


class LinkedToARepoOfItsOwnTest(Shapes, WorklistCase):
    SHAPE = "linked-own"


class WorktreeWithLinkedDocsTest(WorklistCase):
    """A worktree of the project whose `docs` is a link to the main checkout's `docs`."""

    SHAPE = "linked"

    def setUp(self):
        super().setUp()
        self.commit(date=days_ago(91))
        self.side = self.tmp / "side"
        self.git("worktree", "add", "-q", "--detach", str(self.side))
        (self.side / "docs").symlink_to(self.repo / "docs")

    def test_the_stale_flag_is_read_from_the_worklist_repo(self):
        result = self.tickets("table", "T-1", cwd=self.side)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("in progress in last-camera, stale", result.stdout)

    def test_table_lists_what_is_uncommitted_in_the_worklist_repo(self):
        self.write("docs/tickets/map/T-2-b.md", ticket(2))

        self.assertEqual(
            self.unfinished(self.tickets("table", cwd=self.side)),
            ["- uncommitted: docs/tickets/map/T-2-b.md", f"- worktree: {self.side}"],
        )

    def test_close_refuses_what_the_worklist_repo_has_not_committed(self):
        self.write(self.TICKET, ticket(1, {**READY, "priority": "now"}, BRIEF))

        result = self.tickets("close", "last-camera", cwd=self.side)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(self.TICKET, result.stderr)
        self.assertTrue(self.exists(self.TICKET))

    def test_close_runs_once_the_worklist_repo_has_it_all(self):
        result = self.tickets("close", "last-camera", cwd=self.side)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.exists(self.TICKET))
        self.assertTrue(self.exists(self.ARCHIVE))


class NoWorklistRepo:
    """`docs/` under no git repo. One subclass per way of getting there."""

    def test_new_check_and_table_work(self):
        new = self.new("Offline maps")
        check = self.tickets("check")
        table = self.tickets("table")

        key = self.assertFiled(new, "map", "offline-maps")
        self.assertEqual((check.returncode, check.stdout), (0, ""), check.stderr)
        self.assertIn(f"| T-{key} | Offline maps | needs-triage |", table.stdout)

    def test_table_says_docs_is_under_no_git_repo(self):
        self.assertEqual(
            self.unfinished(self.tickets("table")),
            ["- `docs/` is under no git repo: put `docs/` under git (`git init` there)"],
        )

    def test_close_refuses_and_says_to_put_docs_under_git(self):
        for target in (["last-camera"], ["T-1"], ["last-camera", "--abandon", "dropped"]):
            with self.subTest(target=target):
                result = self.tickets("close", *target)

                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("put `docs/` under git", result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertTrue(self.exists(self.TICKET))
                self.assertTrue(self.exists(self.TASK))
                self.assertFalse(self.exists(self.ARCHIVE))


class IgnoredFolderTest(NoWorklistRepo, WorklistCase):
    """`docs/` is a plain folder the project's repo ignores."""

    def lay_out(self):
        self.write(".gitignore", "docs/\n")
        return self.repo

    def setUp(self):
        super().setUp()
        self.commit()


class LinkToAPlainFolderTest(NoWorklistRepo, WorklistCase):
    """`docs` is an ignored link to a folder no git repo holds."""

    def lay_out(self):
        self.write(".gitignore", "docs\n")
        (self.tmp / "plain").mkdir()
        (self.repo / "docs").symlink_to(self.tmp / "plain")
        return self.repo

    def setUp(self):
        super().setUp()
        self.commit()


class InsideTheWorklistRepoTest(WorklistCase):
    """The commands run from inside a Worklist repo whose root is `docs/`."""

    SHAPE = "own"

    def setUp(self):
        super().setUp()
        self.docs = self.repo / "docs"

    def test_check(self):
        result = self.tickets("check", cwd=self.docs)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

        self.write(self.TICKET, ticket(1, {"triage": ""}))
        result = self.tickets("check", cwd=self.docs / "tickets/map")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, f"{self.TICKET}: `triage` is empty\n")

    def test_new(self):
        result = self.tickets(
            "new", "--area", "map", "--category", "bug", "--origin", "owner", "Offline maps", cwd=self.docs
        )

        self.assertFiled(result, "map", "offline-maps")

    def test_table(self):
        self.commit(date=days_ago(91))
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "last-camera")
        self.commit_work()
        self.write("docs/tickets/map/T-2-b.md", ticket(2))

        result = self.tickets("table", cwd=self.docs)

        self.assertIn("in progress in last-camera, stale", result.stdout)
        self.assertEqual(
            self.unfinished(result),
            ["- uncommitted: docs/tickets/map/T-2-b.md", "- branch not merged into main: last-camera"],
        )

    def test_close(self):
        self.commit()

        result = self.tickets("close", "last-camera", cwd=self.docs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.exists(self.TICKET))
        self.assertTrue(self.exists(self.ARCHIVE))

    def test_guard(self):
        result = self.tickets("guard", "T-1", cwd=self.docs)

        self.assertEqual(result.returncode, 1)
        self.assertIn("in progress in the Work folder last-camera", result.stdout)

    def test_diff(self):
        self.commit("base")
        self.git("tag", "base")
        self.write("src/a.py", "changed\n")

        result = self.tickets("diff", "base", cwd=self.docs)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            result.stdout, "1 file changed since base, within the diff threshold of 8\n- src/a.py\n"
        )

    def test_check_as_the_pre_commit_hook_of_the_worklist_repo(self):
        hook = self.docs / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f'#!/bin/sh\nexec "{SCRIPT}" check\n')
        hook.chmod(0o755)
        self.git("add", "-A", repo=self.docs)

        passing = self.git("commit", "-q", "-m", "tickets", repo=self.docs, check=False)
        self.write(self.TICKET, ticket(1, {"triage": ""}))
        failing = self.git("commit", "-q", "-a", "-m", "broken", repo=self.docs, check=False)

        self.assertEqual(passing.returncode, 0, passing.stdout + passing.stderr)
        self.assertEqual(failing.returncode, 1, failing.stdout + failing.stderr)
        self.assertIn(f"{self.TICKET}: `triage` is empty", failing.stdout + failing.stderr)

    def test_table_with_the_variables_git_gives_a_hook(self):
        self.commit()
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "last-camera")
        self.commit_work()
        self.write("docs/tickets/map/T-2-b.md", ticket(2))
        git_dir = self.docs / ".git"
        hook = {"GIT_DIR": str(git_dir), "GIT_INDEX_FILE": str(git_dir / "index")}

        result = self.tickets("table", cwd=self.docs, env=hook)

        self.assertEqual(
            self.unfinished(result),
            ["- uncommitted: docs/tickets/map/T-2-b.md", "- branch not merged into main: last-camera"],
        )


class InsideAWorklistRepoKeptElsewhereTest(WorklistCase):
    """Run from a Worklist repo that a project links to: the project is not known from there."""

    SHAPE = "linked-own"

    def test_check_and_guard_work(self):
        check = self.tickets("check", cwd=self.worklist)
        guard = self.tickets("guard", "T-1", cwd=self.worklist)

        self.assertEqual((check.returncode, check.stdout), (0, ""), check.stderr)
        self.assertEqual(guard.returncode, 1)
        self.assertIn("in progress in the Work folder last-camera", guard.stdout)

    def test_table_says_branches_and_worktrees_are_not_checked(self):
        self.commit()
        self.write("docs/tickets/map/T-2-b.md", ticket(2))

        self.assertEqual(
            self.unfinished(self.tickets("table", cwd=self.worklist)),
            [
                "- uncommitted: docs/tickets/map/T-2-b.md",
                "- run from inside the Worklist repo: branches and worktrees not checked",
            ],
        )

    def test_close_works(self):
        self.commit()

        result = self.tickets("close", "last-camera", cwd=self.worklist)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.exists(self.TICKET))

    def test_diff_stops_and_points_at_the_projects_repo(self):
        result = self.tickets("diff", "HEAD", cwd=self.worklist)

        self.assertEqual(result.returncode, 2)
        self.assertIn("from the project's repo", result.stderr)

    def test_audit_stops_and_points_at_the_projects_repo(self):
        result = self.tickets("audit", "HEAD", cwd=self.worklist)

        self.assertEqual(result.returncode, 2)
        self.assertIn("from the project's repo", result.stderr)


class InsideDocsLinkedIntoABiggerRepoTest(WorklistCase):
    """Run from under `docs`, which the shell enters as a subfolder of the bigger repo."""

    SHAPE = "linked"

    def setUp(self):
        super().setUp()
        self.docs = self.worklist / "projects/app/docs"

    def test_check_reads_the_docs_it_is_run_from(self):
        self.write(self.TICKET, ticket(1, {"triage": ""}))

        result = self.tickets("check", cwd=self.docs / "tickets/map")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, f"{self.TICKET}: `triage` is empty\n")

    def test_new_files_in_that_tracker_and_not_in_the_bigger_repos_own(self):
        (self.worklist / "docs/agents").mkdir(parents=True)
        (self.worklist / "docs/agents/ticket-tracker.md").write_text(PROJECT_PART)
        (self.worklist / "docs/tickets").mkdir()

        result = self.tickets(
            "new", "--area", "map", "--category", "bug", "--origin", "owner", "Offline maps", cwd=self.docs
        )

        self.assertFiled(result, "map", "offline-maps")
        self.assertEqual(list((self.worklist / "docs/tickets").rglob("*")), [])

    def test_table_reads_the_worklist_repo_and_says_what_it_cannot_check(self):
        self.commit(date=days_ago(91))
        self.write("docs/tickets/map/T-2-b.md", ticket(2))

        result = self.tickets("table", cwd=self.docs)

        self.assertIn("in progress in last-camera, stale", result.stdout)
        self.assertEqual(
            self.unfinished(result),
            [
                "- uncommitted: docs/tickets/map/T-2-b.md",
                "- run from inside the Worklist repo: branches and worktrees not checked",
            ],
        )


if __name__ == "__main__":
    unittest.main()

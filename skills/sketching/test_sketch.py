"""Tests for the `sketch` command: what it puts on the page, as headless Brave renders it.

Run from this folder: python3 -m unittest test_sketch
The first run needs the network, for the copy of Mermaid the command keeps on the machine.
"""

import os
import shutil
import subprocess
import tempfile
import textwrap
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import headless

SCRIPT = Path(__file__).resolve().parent / "sketch"
FLOW = "flowchart LR\n  A[Kept] --> B\n"
ORDERS = """\
screen Orders
  sidebar Acme
    Invoices
  table
    Client | Amount
    Durand | 1 240 €
  button Add
"""
SHOP = """\
screen Orders
  table
    Client | Amount
    Durand | 1 240 € -> An order
  button Add -> New order
popup New order
  text For which client?
  button Cancel -> Orders
screen An order
  sidebar
    Back -> Orders
  text 3 chairs
"""
NO_NETWORK = {"https_proxy": "http://127.0.0.1:9", "no_proxy": ""}


# The folder that holds a stand-in for xdg-open: no test opens anything in the owner's browser.
NO_BROWSER = tempfile.TemporaryDirectory()


def setUpModule():
    unittest.addModuleCleanup(NO_BROWSER.cleanup)
    program(Path(NO_BROWSER.name) / "xdg-open", "exit 0")
    path = mock.patch.dict(os.environ, PATH=f"{NO_BROWSER.name}:{os.environ['PATH']}")
    path.start()
    unittest.addModuleCleanup(path.stop)


def program(path, script):
    path.write_text(f"#!/bin/sh\n{script}\n")
    path.chmod(0o755)


class SketchCase(unittest.TestCase):
    """A temporary folder for the page, and the command that draws on it."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def draw(self, text, *place, env=None):
        """Draws `text` as a Sketch or a part of the Big picture, whichever `place` says."""
        place = place or ("--part", "Orders")
        return self.sketch("draw", str(self.folder), *place, input=text, env=env)

    def sketch(self, *args, input="", env=None):
        return subprocess.run(
            [str(SCRIPT), *args],
            input=input,
            capture_output=True,
            text=True,
            env={**os.environ, **(env or {})},
        )

    def drawn(self, text):
        """The page, opened after the command drew `text` on it."""
        result = self.draw(text)
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.open(result.stdout.strip())

    def open(self, path):
        page = headless.Page(Path(path), seconds=15)
        self.addCleanup(page.close)
        page.evaluate("problems")
        return page

    def labels(self, page):
        """The words on the page, as the owner reads them."""
        return page.evaluate("document.body.innerText")

    def shows(self, page, words):
        """Waits until `words` are on the page, for as long as the page is given."""
        page.evaluate(
            "new Promise(resolve => setInterval(() => {"
            f"  if (document.body.innerText.includes({words!r})) resolve(); }}, 50))"
        )

    def click(self, page, words):
        """Clicks in the middle of what the owner reads as `words`, as long as nothing covers it."""
        page.evaluate(
            "(() => { var found = [...document.querySelectorAll('button, td')]"
            f"  .filter(e => e.innerText == {words!r} && e.checkVisibility({{visibilityProperty: true}}))"
            "  .map(e => { var r = e.getBoundingClientRect();"
            "    return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); });"
            "  found[0].click(); })()"
        )

    def dashed(self, page):
        """The words of each dashed box the owner sees."""
        return page.evaluate(
            "[...document.querySelectorAll('.drawings *')]"
            "  .filter(e => { var s = getComputedStyle(e);"
            "    return [s.borderStyle, s.outlineStyle].includes('dashed'); })"
            "  .map(e => e.innerText ?? e.textContent)"
        )

    def refused(self, text, why):
        """The command says `why` it does not draw `text`, and the page stays as it was."""
        before = self.draw(ORDERS)

        result = self.draw(text)

        self.assertEqual(result.returncode, 1)
        self.assertIn(why, result.stderr)
        self.assertIn("Durand", self.labels(self.open(before.stdout.strip())))


class KindsTest(SketchCase):
    def test_draws_a_flow(self):
        page = self.drawn("flowchart LR\n  A[Night rebuild] --> B[Report]\n")

        self.assertIn("Night rebuild", self.labels(page))

    def test_draws_a_timeline(self):
        page = self.drawn("timeline\n  2h : Prices rebuilt\n  14h05 : Old price\n")

        self.assertIn("Old price", self.labels(page))

    def test_draws_a_state_machine(self):
        page = self.drawn("stateDiagram-v2\n  [*] --> Draft\n  Draft --> Sent: the client signs\n")

        self.assertIn("the client signs", self.labels(page))

    def test_draws_a_mind_map(self):
        page = self.drawn("mindmap\n  root((Report))\n    Prices\n    Delivery dates\n")

        self.assertIn("Delivery dates", self.labels(page))

    # From a picture of the page.
    CONTRASTS_IN = """(async picture => {
        var image = new Image();
        image.src = 'data:image/png;base64,' + picture;
        await image.decode();
        var canvas = document.createElement('canvas'), pen = canvas.getContext('2d');
        [canvas.width, canvas.height] = [image.width, image.height];
        pen.drawImage(image, 0, 0);
        var light = rgb => rgb.map(c => c / 255).map(c => c <= .04 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4)
            .reduce((sum, c, i) => sum + c * [.2126, .7152, .0722][i], .05);
        return $$('.mindmap-node foreignObject').map(label => {
            var r = label.getBoundingClientRect(), seen = {};
            var pixels = pen.getImageData(r.x, r.y, r.width, r.height).data;
            for (var i = 0; i < pixels.length; i += 4) {
                var colour = pixels.slice(i, i + 3).join();
                seen[colour] = (seen[colour] || 0) + 1;
            }
            var behind = Object.keys(seen).sort((a, b) => seen[b] - seen[a])[0].split(',');
            var [a, b] = [behind, getComputedStyle($('p', label)).color.match(/\\d+/g)].map(c => light(c.map(Number)));
            return [label.textContent, Math.max(a, b) / Math.min(a, b)];
        });
    })"""

    def contrasts(self, page):
        """Each label of a mind map, with its contrast with the colour most seen behind it."""
        picture = page.send("Page.captureScreenshot")["data"]
        return page.evaluate(f"{self.CONTRASTS_IN}({picture!r})")

    def test_every_shape_of_a_mind_map_can_be_read_in_both_themes(self):
        shapes = "    Plain\n    (Round)\n    [Square]\n    ((Circle))\n    {{Hexagon}}\n    )Cloud(\n    ))Bang((\n"
        page = self.drawn(f"===\nmindmap\n  root((Report))\n{shapes}===\n%% The centre\nmindmap\n  root[Report]\n    (Round)\n")
        page.send(
            "Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False
        )

        for theme in ["light", "dark"]:
            before = page.evaluate("getComputedStyle($('.mindmap-node p')).color")
            page.send(
                "Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}]
            )
            if theme == "dark":
                page.evaluate(
                    "new Promise(resolve => setInterval(() => {"
                    f"  if (getComputedStyle($('.mindmap-node p')).color != {before!r}) resolve(); }}, 50))"
                )

            contrasts = self.contrasts(page)

            self.assertEqual(len(contrasts), 10)
            for label, contrast in contrasts:
                with self.subTest(theme=theme, label=label):
                    self.assertGreater(contrast, 3)

    def test_what_is_undecided_in_a_diagram_is_a_dashed_box_with_a_question_mark(self):
        diagrams = {
            "flowchart LR\n  A[Sent] --> B{Paid ?}\n  B --> C[? Remind]\n": ["? Remind"],
            "stateDiagram-v2\n  Draft --> Sent\n  Sent: ? Sent\n": ["? Sent"],
            "mindmap\n  root((Report))\n    Prices\n    ? Delivery dates\n": ["? Delivery dates"],
            "mindmap\n  root((Report))\n    (Prices)\n    (? Delivery dates)\n": ["? Delivery dates"],
            "timeline\n  2h : Report rebuilt : ? Mail sent\n  14h : Price changed\n": ["? Mail sent"],
            "sequenceDiagram\n  participant S as ? Shop<br/>Lyon\n  Client->>S: Orders\n"
            "  S->>Client: ? Confirms\n  opt ? Late\n    S->>Client: Sorry\n  end\n": [
                "? Confirms",
                "? ShopLyon",
                "? ShopLyon",
                "[? Late]",
            ],
            'pie\n  "Paid" : 82\n  "? Late" : 18\n': ["? Late"],
            "classDiagram\n  class Order {\n    number\n    ? discount\n  }\n": ["? discount"],
        }
        for diagram, undecided in diagrams.items():
            with self.subTest(diagram):
                boxes = self.dashed(self.drawn(diagram))

                self.assertEqual(sorted(" ".join(box.split()) for box in boxes), undecided)


class ScreensTest(SketchCase):
    """Rough screens, as the owner sees them and clicks through them."""

    def test_a_screen_is_made_of_ready_parts(self):
        page = self.drawn(
            f"{ORDERS}  text Sorted by date\n  form\n    Client: Martin\n    Note:\n"
        )

        words = self.labels(page)
        for word in ["Acme", "Invoices", "Durand", "1 240 €", "Add", "Sorted by date", "Note"]:
            self.assertIn(word, words)
        fields = page.evaluate("[...document.querySelectorAll('input')].map(i => i.value)")
        self.assertEqual(fields, ["Martin", ""])

    def test_a_button_shows_the_screen_it_leads_to(self):
        page = self.drawn(SHOP)
        self.assertNotIn("3 chairs", self.labels(page))

        self.click(page, "Durand")
        self.assertIn("3 chairs", self.labels(page))
        self.assertNotIn("Durand", self.labels(page))

        self.click(page, "Back")
        self.assertIn("Durand", self.labels(page))
        self.assertNotIn("3 chairs", self.labels(page))

    def test_a_popup_is_over_the_screen_the_owner_is_on(self):
        popup = "popup New order\n  text For which client?\n  button Cancel -> Orders\n"
        self.assertIn(popup, SHOP)
        page = self.drawn(SHOP.replace(popup, "") + popup)
        self.assertNotIn("For which client?", self.labels(page))

        self.click(page, "Add")
        self.assertIn("For which client?", self.labels(page))
        self.assertIn("Durand", self.labels(page))

        self.click(page, "Durand")
        self.assertIn("For which client?", self.labels(page))

        self.click(page, "Cancel")
        self.assertNotIn("For which client?", self.labels(page))

    def test_a_button_can_be_in_a_form_or_a_sidebar(self):
        page = self.drawn(
            "screen Orders\n  sidebar\n    button Next --> Last\n"
            "  form\n    Client: Martin\n    button Save -> Last\n"
            "screen Last\n  text Saved\n  button Back -> Orders\n"
        )

        for button in ["Save", "Next"]:
            self.click(page, button)
            self.assertIn("Saved", self.labels(page))
            self.click(page, "Back")

    def test_a_long_value_is_not_cut_off(self):
        page = self.drawn(f"screen Client\n  form\n    Address: {'12 rue de la République, ' * 3}\n")

        cut = page.evaluate("(i => i.scrollWidth - i.clientWidth)(document.querySelector('input'))")
        self.assertLessEqual(cut, 0)

    def test_a_popup_can_be_drawn_alone(self):
        page = self.drawn("popup New order\n  text For which client?\n")

        self.assertIn("For which client?", self.labels(page))

    def test_a_screen_no_button_leads_to_can_be_reached(self):
        page = self.drawn(f"{SHOP}screen Empty\n  text No order yet\n")

        self.click(page, "Empty")

        self.assertIn("No order yet", self.labels(page))

    def test_a_button_that_leads_to_no_screen_is_an_error(self):
        self.refused("screen Report\n  button Add -> Nowhere\n", "no screen Nowhere")

    def test_two_screens_with_one_name_are_an_error(self):
        self.refused(f"{ORDERS}popup Orders\n  text Hello\n", "two screens Orders")

    def test_a_part_that_does_not_exist_is_an_error(self):
        self.refused("screen Report\n  carousel Photos\n", '"carousel Photos" cannot be')

    def test_a_table_written_as_markdown_is_an_error(self):
        self.refused("screen Report\n  table\n    | Client |\n    |---|\n", 'starts with "|"')

    def test_a_screen_or_a_part_with_nothing_in_it_is_an_error(self):
        self.refused(f"{ORDERS}screen Empty\n", "nothing in: screen Empty")
        self.refused("screen Report\n  table Orders\n  button Add\n", "nothing in: table Orders")

    def test_a_line_under_one_that_takes_none_is_an_error(self):
        self.refused("screen Report\n  button Add\n    Client: Martin\n", "Client: Martin")
        self.refused("screen Report\n  form\n    Client:\n      Martin\n", "Martin")

    MARKED = textwrap.dedent("""\
        screen Orders
          sidebar
            Invoices
            ? Exports
          ? form Filters
            Client: Martin
          table
            Client | + Discount | ? Margin
            Durand | 10 % | 30 %
            + Martin | 5 % | 20 %
          + button Add
          button Print
        """)

    def test_what_is_undecided_is_a_dashed_box_with_a_question_mark(self):
        boxes = self.dashed(self.drawn(self.MARKED))

        self.assertTrue(all("?" in box for box in boxes), boxes)
        words = " ".join(boxes)
        for word in ["Exports", "Filters", "MARGIN", "30 %", "20 %"]:
            self.assertIn(word, words)
        for word in ["Invoices", "10 %", "Add"]:
            self.assertNotIn(word, words)

    def test_a_whole_screen_or_popup_can_be_undecided(self):
        for kind in ["screen", "popup"]:
            with self.subTest(kind):
                (box,) = self.dashed(self.drawn(f"? {kind} Exports\n  text As a file\n"))

                self.assertEqual(box.split(), ["As", "a", "file", "?"])

    def test_a_value_can_be_undecided(self):
        page = self.drawn(
            "screen Orders\n  form\n    Delay: ?\n    Rise: + 5 %\n"
            "  table\n    Client | Discount\n    Durand | ? 10 %\n    Martin | + 5 %\n"
        )

        boxes = ["".join(box.split()) for box in self.dashed(page)]
        self.assertEqual(boxes, ["Delay?", "10%?"])
        self.assertIn("+ 5 %", self.labels(page))

    def test_what_is_new_is_highlighted_unlike_what_the_last_answers_changed(self):
        page = self.drawn(self.MARKED)

        new, plain, changed = page.evaluate(
            "['Add', 'Print', 'Orders'].map(words => getComputedStyle("
            "  [...document.querySelectorAll('h2, .drawings button:not([data-to])')]"
            "    .find(e => e.innerText == words)).backgroundColor)"
        )
        self.assertEqual(len({new, plain, changed}), 3)
        cells = page.evaluate(
            f"[...document.querySelectorAll('th, td')]"
            f"  .filter(e => getComputedStyle(e).backgroundColor == {new!r}).map(e => e.innerText)"
        )
        self.assertEqual(cells, ["DISCOUNT", "10 %", "Martin", "5 %"])


class RuleTest(SketchCase):
    """A screen with a script, for the rule being decided."""

    # 10 € off a price of 100 €, with a tax of 20 %.
    FORM = "  form\n    Price: 100 €\n    Discount: 10 €\n    Tax: 20 %\n    Total:\n"
    BEFORE_TAX = (
        f"screen Discount before tax\n{FORM}  script en\n"
        "    var net = field.Price - field.Discount\n"
        "    field.Total = net * (1 + field.Tax / 100)\n"
    )
    AFTER_TAX = (
        f"screen Discount after tax\n{FORM}  script en\n"
        "    field.Total = field.Price * (1 + field.Tax / 100) - field.Discount\n"
    )

    def fields(self, name):
        """The fields `name`, one for each drawing."""
        return f"$$('label').filter(l => l.innerText.trim() == {name!r}).map(l => $('input', l))"

    def type(self, page, name, value):
        """Types `value` in each field `name`, in place of what is there."""
        page.evaluate(
            f"{self.fields(name)}.forEach(field => {{"
            "  field.focus(); document.execCommand('selectAll');"
            f"  document.execCommand('insertText', false, {value!r}); }})"
        )

    def values(self, page, name):
        return page.evaluate(f"{self.fields(name)}.map(field => field.value)")

    def test_the_result_follows_what_the_owner_types(self):
        page = self.drawn(f"=== Before tax\n{self.BEFORE_TAX}=== After tax\n{self.AFTER_TAX}")
        self.assertEqual(self.values(page, "Total"), ["108", "110"])

        self.type(page, "Discount", "50 €")

        self.assertEqual(self.values(page, "Total"), ["60", "70"])

    def test_a_result_has_the_language_of_the_script_and_the_unit_it_is_drawn_with(self):
        for language, drawn, shown in [
            ("fr", " 0,00 €", "12 340,60 €"),
            ("fr", " 0 € / mois", "12 340,6 € / mois"),
            ("fr", " 0,000 kg", "12 340,600 kg"),
            ("fr", "", "12 340,6"),
            ("en", " 0.00 €", "12,340.60 €"),
            ("en", " $0", "$12,340.6"),
            ("en", " none", "12,340.6"),
        ]:
            with self.subTest(language=language, drawn=drawn):
                page = self.drawn(
                    f"screen Order\n  form\n    Date: May 5, 2026\n    Version: 1.2\n    Total:{drawn}\n"
                    f"  script {language}\n    field.Total = 12340.6\n"
                )

                (total,) = self.values(page, "Total")
                self.assertEqual(" ".join(total.split()), shown)

    def test_a_negative_result_has_its_sign_in_front(self):
        page = self.drawn("screen Order\n  form\n    Left: $0.00\n  script en\n    field.Left = -50\n")

        self.assertEqual(self.values(page, "Left"), ["-$50.00"])

    def test_a_script_that_does_not_say_its_language_is_an_error(self):
        self.refused(f"screen Order\n{self.FORM}  script\n    field.Total = 2\n", "script fr")

    def test_a_result_the_script_reads_is_not_rounded(self):
        page = self.drawn(
            "screen Order\n  form\n    Price: 1.234\n    Net: 0.00 €\n    Total: 0.00 €\n"
            "  script en\n    field.Net = field.Price\n    field.Total = field.Net * 100\n"
        )
        self.assertEqual(self.values(page, "Net") + self.values(page, "Total"), ["1.23 €", "123.40 €"])

        self.type(page, "Price", "2.345")
        self.assertEqual(self.values(page, "Total"), ["234.50 €"])

    def test_reads_numbers_as_the_owner_writes_them_and_words_as_they_are(self):
        numbers = {
            "en": {
                "1 240,50 €": 1240.5, "3 days": 3, "-0.5": -0.5, "$1,200.50": 1200.5, "-$20": -20,
                "1,200": 1200, "0,125": 0.125, "800 € / month": 800,
            },
            "fr": {"1 240,50 €": 1240.5, "1,500 kg": 1.5, "12.5": 12.5, "900 € HT": 900},
        }
        for language, typed in numbers.items():
            page = self.drawn(
                "screen Order\n  form\n    Client: Martin\n    Amount :\n    Shown:\n"
                f"  script {language}\n    field.Shown = `${{field.Client}} ${{field.Amount * 2}}`\n"
            )
            for words, number in typed.items():
                with self.subTest(language=language, typed=words):
                    self.type(page, "Amount", words)

                    self.assertEqual(self.values(page, "Shown"), [f"Martin {number * 2:g}"])

    def test_words_that_start_with_a_number_are_words(self):
        for words in ["30 jours fin de mois", "12 rue de la Paix"]:
            with self.subTest(words):
                page = self.drawn(
                    f"screen Order\n  form\n    Terms: {words}\n    Shown:\n"
                    "  script fr\n    field.Shown = `${field.Terms}`\n"
                )

                self.assertEqual(self.values(page, "Shown"), [words])

    def test_a_field_with_nothing_in_it_counts_for_nothing(self):
        page = self.drawn(
            "screen Order\n  form\n    Client: Martin\n    Price: 100 €\n    Shipping: 10 €\n"
            "    Gift:\n    Total:\n    Label:\n  script en\n"
            "    field.Total = field.Price + field.Shipping + field.Gift\n"
            "    field.Label = 'For ' + field.Client\n"
        )
        self.assertEqual(self.values(page, "Total"), ["110"])

        self.type(page, "Client", " ")
        self.type(page, "Shipping", " ")
        self.assertEqual(self.values(page, "Total"), ["100"])
        self.assertEqual(self.values(page, "Label"), ["For "])

        self.type(page, "Shipping", "-")
        self.assertEqual(self.values(page, "Total"), [""])

    def test_no_result_is_left_from_what_was_typed_before(self):
        page = self.drawn(
            "screen Order\n  form\n    Price: 200\n    Discount: none\n    Total:\n  script en\n"
            "    if (field.Price > 100) {\n      field.Discount = '10 %'\n    }\n"
            "    field.Total = field.Price * 2\n"
        )
        self.assertEqual(self.values(page, "Discount"), ["10 %"])

        self.type(page, "Price", "50")
        self.assertEqual(self.values(page, "Discount") + self.values(page, "Total"), ["none", "100"])

        self.type(page, "Price", "a lot")
        self.assertEqual(self.values(page, "Discount") + self.values(page, "Total"), ["", ""])

    def test_a_script_that_fails_is_an_error(self):
        rules = {
            "field.Total = amount * 2": "amount is not defined",
            "field.Total = (2": "Unexpected token",
            "field.Total = field.Amount * 2": "no field Amount",
            "field.Sum = 2": "no field Sum",
            "field.Total = field.Client * 2": "Total would be NaN",
        }
        for rule, why in rules.items():
            with self.subTest(rule):
                form = "  form\n    Client: Martin\n    Total:\n"
                self.refused(f"screen Order\n{form}  script en\n    {rule}\n", why)

    def test_a_script_with_nothing_under_it_is_an_error(self):
        self.refused(f"{ORDERS}  script alert(1)\n", "nothing in: script alert(1)")

    def test_a_script_that_never_ends_is_an_error(self):
        self.refused(f"screen Order\n{self.FORM}  script en\n    while (true) {{}}\n", "the drawing never")


class TableRuleTest(SketchCase):
    """A table with a script, for the rule being decided: `RuleTest`'s cases, on tables."""

    # 10 € off a price of 100 €, with a tax of 20 %, for order 1042.
    ORDER = "  Order | Price | Discount | Tax | Total\n  1042 | 100 € | 10 € | 20 % |\n"
    BEFORE_TAX = (
        f"table Discount before tax\n{ORDER}  script en\n"
        "    var net = field['Price 1042'] - field['Discount 1042']\n"
        "    field['Total 1042'] = net * (1 + field['Tax 1042'] / 100)\n"
    )
    AFTER_TAX = (
        f"table Discount after tax\n{ORDER}  script en\n"
        "    field['Total 1042'] = field['Price 1042'] * (1 + field['Tax 1042'] / 100)"
        " - field['Discount 1042']\n"
    )

    def cells(self, column):
        """The cells of the column titled `column`, row after row, in each table."""
        return (
            "$$('table').flatMap(table => { var [titles, ...rows] = $$('tr', table);"
            "  var at = $$('th', titles).findIndex(th => th.firstChild.textContent.trim() == "
            f"{column!r});"
            "  return at < 0 ? [] : rows.map(row => row.cells[at]); })"
        )

    def type(self, page, column, value):
        """Types `value` in each cell of `column`, in place of what is there."""
        page.evaluate(
            f"{self.cells(column)}.forEach(cell => {{ var field = $('input', cell);"
            "  field.focus(); document.execCommand('selectAll');"
            f"  document.execCommand('insertText', false, {value!r}); }})"
        )

    def values(self, page, column):
        return page.evaluate(f"{self.cells(column)}.map(cell => $('input', cell).value)")

    def test_the_result_follows_what_the_owner_types(self):
        page = self.drawn(f"=== Before tax\n{self.BEFORE_TAX}=== After tax\n{self.AFTER_TAX}")
        self.assertEqual(self.values(page, "Total"), ["108", "110"])

        self.type(page, "Discount", "50 €")

        self.assertEqual(self.values(page, "Total"), ["60", "70"])

    def test_a_result_cannot_be_typed_in_and_every_other_cell_can(self):
        page = self.drawn(self.BEFORE_TAX)

        for column in ["Order", "Price", "Discount", "Tax", "Total"]:
            self.type(page, column, "7")

        self.assertEqual(
            [self.values(page, column) for column in ["Order", "Price", "Discount", "Tax", "Total"]],
            [["7"], ["7"], ["7"], ["7"], ["0"]],
        )

    def test_a_cell_of_any_row_can_be_read_and_written(self):
        page = self.drawn(
            "table Score\n  Factor | Weight | Grade\n  Price | 2 | 3\n  Delay | 1 | 4\n  Total | |\n"
            "  script fr\n"
            "    field['Grade Total'] = field['Weight Price'] * field['Grade Price']"
            " + field['Weight Delay'] * field['Grade Delay']\n"
        )
        self.assertEqual(self.values(page, "Grade"), ["3", "4", "10"])

        self.type(page, "Weight", "3")

        self.assertEqual(self.values(page, "Grade"), ["3", "4", "21"])

    def test_a_result_has_the_language_of_the_script_and_the_unit_it_is_drawn_with(self):
        for language, drawn, shown in [
            ("fr", "0,00 €", "12 340,60 €"),
            ("fr", "0 € / mois", "12 340,6 € / mois"),
            ("fr", "0,000 kg", "12 340,600 kg"),
            ("fr", "", "12 340,6"),
            ("en", "0.00 €", "12,340.60 €"),
            ("en", "$0", "$12,340.6"),
            ("en", "none", "12,340.6"),
        ]:
            with self.subTest(language=language, drawn=drawn):
                page = self.drawn(
                    "table\n  Order | Date | Version | Total\n"
                    f"  1042 | May 5, 2026 | 1.2 | {drawn}\n"
                    f"  script {language}\n    field['Total 1042'] = 12340.6\n"
                )

                (total,) = self.values(page, "Total")
                self.assertEqual(" ".join(total.split()), shown)

    def test_a_negative_result_has_its_sign_in_front(self):
        page = self.drawn(
            "table\n  Order | Left\n  1042 | $0.00\n  script en\n    field['Left 1042'] = -50\n"
        )

        self.assertEqual(self.values(page, "Left"), ["-$50.00"])

    def test_a_script_that_does_not_say_its_language_is_an_error(self):
        self.refused(
            f"table\n{self.ORDER}  script\n    field['Total 1042'] = 2\n", "script fr"
        )

    def test_a_result_the_script_reads_is_not_rounded(self):
        page = self.drawn(
            "table\n  Order | Price | Net | Total\n  1042 | 1.234 | 0.00 € | 0.00 €\n  script en\n"
            "    field['Net 1042'] = field['Price 1042']\n"
            "    field['Total 1042'] = field['Net 1042'] * 100\n"
        )
        self.assertEqual(self.values(page, "Net") + self.values(page, "Total"), ["1.23 €", "123.40 €"])

        self.type(page, "Price", "2.345")
        self.assertEqual(self.values(page, "Total"), ["234.50 €"])

    def test_reads_numbers_as_the_owner_writes_them_and_words_as_they_are(self):
        numbers = {
            "en": {
                "1 240,50 €": 1240.5, "3 days": 3, "-0.5": -0.5, "$1,200.50": 1200.5, "-$20": -20,
                "1,200": 1200, "0,125": 0.125, "800 € / month": 800,
            },
            "fr": {"1 240,50 €": 1240.5, "1,500 kg": 1.5, "12.5": 12.5, "900 € HT": 900},
        }
        for language, typed in numbers.items():
            page = self.drawn(
                "table\n  Order | Client | Amount | Shown\n  1042 | Martin | |\n"
                f"  script {language}\n"
                "    field['Shown 1042'] = `${field['Client 1042']} ${field['Amount 1042'] * 2}`\n"
            )
            for words, number in typed.items():
                with self.subTest(language=language, typed=words):
                    self.type(page, "Amount", words)

                    self.assertEqual(self.values(page, "Shown"), [f"Martin {number * 2:g}"])

    def test_words_that_start_with_a_number_are_words(self):
        for words in ["30 jours fin de mois", "12 rue de la Paix"]:
            with self.subTest(words):
                page = self.drawn(
                    f"table\n  Order | Terms | Shown\n  1042 | {words} |\n"
                    "  script fr\n    field['Shown 1042'] = `${field['Terms 1042']}`\n"
                )

                self.assertEqual(self.values(page, "Shown"), [words])

    def test_a_cell_with_nothing_in_it_counts_for_nothing(self):
        page = self.drawn(
            "table\n  Order | Client | Price | Shipping | Gift | Total | Label\n"
            "  1042 | Martin | 100 € | 10 € | | |\n  script en\n"
            "    field['Total 1042'] = field['Price 1042'] + field['Shipping 1042'] + field['Gift 1042']\n"
            "    field['Label 1042'] = 'For ' + field['Client 1042']\n"
        )
        self.assertEqual(self.values(page, "Total"), ["110"])

        self.type(page, "Client", " ")
        self.type(page, "Shipping", " ")
        self.assertEqual(self.values(page, "Total"), ["100"])
        self.assertEqual(self.values(page, "Label"), ["For "])

        self.type(page, "Shipping", "-")
        self.assertEqual(self.values(page, "Total"), [""])

    def test_no_result_is_left_from_what_was_typed_before(self):
        page = self.drawn(
            "table\n  Order | Price | Discount | Total\n  1042 | 200 | none |\n  script en\n"
            "    if (field['Price 1042'] > 100) {\n      field['Discount 1042'] = '10 %'\n    }\n"
            "    field['Total 1042'] = field['Price 1042'] * 2\n"
        )
        self.assertEqual(self.values(page, "Discount"), ["10 %"])

        self.type(page, "Price", "50")
        self.assertEqual(self.values(page, "Discount") + self.values(page, "Total"), ["none", "100"])

        self.type(page, "Price", "a lot")
        self.assertEqual(self.values(page, "Discount") + self.values(page, "Total"), ["", ""])

    def test_a_script_that_fails_is_an_error(self):
        rules = {
            "field['Total 1042'] = amount * 2": "amount is not defined",
            "field['Total 1042'] = (2": "Unexpected token",
            "field['Total 1042'] = field['Amount 1042'] * 2": "no field Amount 1042",
            "field.Total = 2": "no field Total",
            "field['Total 1042'] = field['Client 1042'] * 2": "Total 1042 would be NaN",
        }
        for rule, why in rules.items():
            with self.subTest(rule):
                table = "table\n  Order | Client | Total\n  1042 | Martin |\n"
                self.refused(f"{table}  script en\n    {rule}\n", why)

    def test_a_missing_cell_names_those_there_are(self):
        self.refused(
            "table\n  Order | Total\n  1042 |\n  script en\n    field.Total = 2\n",
            "Order 1042, Total 1042",
        )

    def test_a_cell_the_script_names_that_two_rows_have_is_an_error(self):
        self.refused(
            "table\n  Client | Total\n  Durand |\n  Durand |\n  script en\n"
            "    field['Total Durand'] = 2\n",
            "two fields Total Durand",
        )

    def test_a_script_with_nothing_under_it_is_an_error(self):
        self.refused(f"table\n{self.ORDER}  script alert(1)\n", "nothing in: script alert(1)")

    def test_a_script_that_never_ends_is_an_error(self):
        self.refused(f"table\n{self.ORDER}  script en\n    while (true) {{}}\n", "the drawing never")


class TableTest(SketchCase):
    def test_a_table_is_drawn_from_its_rows(self):
        page = self.drawn(
            "table Discounts\n  Client | Today | Tomorrow\n  Durand | 10 % | 10 % -> 12 %\n"
        )

        self.assertIn("Discounts", self.labels(page))
        cells = page.evaluate("[...document.querySelectorAll('td')].map(e => e.innerText)")
        self.assertEqual(cells, ["Durand", "10 %", "10 % -> 12 %"])

    def test_what_is_undecided_in_a_table_is_marked(self):
        page = self.drawn("table\n  Client | ? Margin\n  Durand | 30 %\n  ? Martin | 20 %\n")

        boxes = ["".join(box.split()) for box in self.dashed(page)]
        self.assertEqual(boxes, ["MARGIN?", "30%?", "Martin?", "20%?"])

    def test_a_whole_table_can_be_undecided(self):
        (box,) = self.dashed(self.drawn("? table\n  Client | Margin\n  Durand | 30 %\n"))

        self.assertIn("30 %", box)
        self.assertIn("?", box)

    def test_a_row_that_is_not_under_the_table_is_an_error(self):
        self.refused("table\n  Client | Margin\nDurand | 30 %\n", '"Durand | 30 %"')


class ChartTest(SketchCase):
    """Charts are Mermaid's."""

    BARS = "xychart-beta\n  x-axis [May, June]\n  y-axis Orders\n  bar [120, 310]\n"
    SHARES = 'pie\n  "Paid" : 82\n  "Late" : 18\n'

    def test_draws_bars_and_shares(self):
        page = self.drawn(f"{self.BARS}===\n{self.SHARES}")

        for word in ["June", "Orders", "Late", "18%"]:
            self.assertIn(word, self.labels(page))

    def test_a_chart_is_in_the_colours_of_the_page(self):
        page = self.drawn(f"{self.BARS}===\n{self.SHARES}")

        colours = page.evaluate(
            "['.bar-plot-0 rect', '.pieCircle'].map(s => getComputedStyle($(s)).fill)"
        )
        self.assertEqual(colours, ["rgb(37, 99, 235)"] * 2)

    def test_the_words_of_a_chart_can_be_read_in_the_dark_theme(self):
        page = self.drawn(f"{self.BARS}  title May and June\n")

        page.send(
            "Emulation.setEmulatedMedia",
            features=[{"name": "prefers-color-scheme", "value": "dark"}],
        )

        page.evaluate(
            "new Promise(resolve => setInterval(() => {"
            "  if ($$('figure text').every(t => getComputedStyle(t).fill == 'rgb(230, 232, 238)'))"
            "    resolve(); }, 50))"
        )

    def test_an_undecided_share_keeps_its_colour(self):
        page = self.drawn('pie\n  "Paid" : 82\n  "? Late" : 18\n')

        shares, legend = page.evaluate(
            "['.pieCircle', '.legend rect'].map(s => $$(s).map(e => getComputedStyle(e).fill))"
        )
        self.assertEqual(shares, legend)

    def test_a_chart_can_be_undecided(self):
        (box,) = self.dashed(self.drawn(f"? {self.BARS}"))

        self.assertIn("June", box)
        self.assertIn("?", box)


class MapTest(SketchCase):
    ROUND = textwrap.dedent("""\
        map Deliveries
          line Morning round: Depot, Durand, 40 0
          point Depot: 10 5
          ? point Durand: 30 25
          zone Lyon: 0 0, 40 30
        """)

    def test_points_zones_and_lines_are_where_the_text_says(self):
        page = self.drawn(self.ROUND)

        for word in ["Deliveries", "Morning round", "Lyon"]:
            self.assertIn(word, self.labels(page))
        depot, durand = page.evaluate(
            "$$('path.point').map(p => { var r = p.getBoundingClientRect();"
            "  return {x: r.x + r.width / 2, y: r.y}; })"
        )
        self.assertLess(depot["x"], durand["x"])
        self.assertGreater(depot["y"], durand["y"])
        line, zone = page.evaluate(
            "['.line', '.zone'].map(s => { var r = $(`figure ${s}`).getBoundingClientRect();"
            "  return [r.left, r.right, r.bottom].map(Math.round); })"
        )
        self.assertAlmostEqual(line[0], depot["x"], delta=2)
        self.assertEqual(line[1:], zone[1:])

    def test_a_map_needs_no_network(self):
        result = self.draw(self.ROUND, env=NO_NETWORK)

        page = self.open(result.stdout.strip())
        self.assertIn("Depot", self.labels(page))
        loaded = page.evaluate("performance.getEntriesByType('resource').map(r => r.name)")
        self.assertEqual([address for address in loaded if not address.startswith("file:")], [])

    def test_a_place_or_a_whole_map_can_be_undecided(self):
        (box,) = self.dashed(self.drawn(self.ROUND))
        self.assertEqual(" ".join(box.split()), "Durand?")

        whole, _ = self.dashed(self.drawn(f"? {self.ROUND}"))
        self.assertIn("Depot", whole)

    def test_a_map_of_one_point_can_be_drawn(self):
        self.assertIn("Depot", self.labels(self.drawn("map\n  point Depot: 4.83 45.76\n")))

    def test_a_long_name_stays_in_its_drawing(self):
        point = "map\n  point Depot: 0 0\n  point Saint-Symphorien-sur-Coise: 20 10\n"
        page = self.drawn(f"===\n{point}" * 3)

        outside = page.evaluate(
            "$$('.ground span').filter(s => s.getBoundingClientRect().right"
            "  > s.closest('figure').getBoundingClientRect().right).map(s => s.innerText)"
        )
        self.assertEqual(outside, [])

    def test_no_name_covers_one_that_is_undecided(self):
        page = self.drawn(
            "map\n  point Depot: 0 0\n  point Durand: 10 5.65\n  ? line Evening: Depot, 20 10\n"
        )

        on_top = page.evaluate(
            "(() => { var r = $('.ground .undecided b').getBoundingClientRect();"
            "  return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2).innerText; })()"
        )
        self.assertEqual(on_top, "?")

    def test_two_points_with_one_name_are_an_error(self):
        self.refused("map\n  point Depot: 1 2\n  point Depot: 3 4\n", "two points Depot")

    def test_a_line_to_a_point_that_is_not_there_is_an_error(self):
        self.refused("map\n  point Depot: 1 2\n  line Round: Depot, Nowhere\n", "no point Nowhere")

    def test_what_is_not_a_point_a_zone_or_a_line_is_an_error(self):
        self.refused("map\n  river Rhône: 1 2, 3 4\n", "nor a zone or a line")

    def test_a_point_is_at_one_place_and_a_line_goes_through_several(self):
        self.refused("map\n  point Depot: 1 2, 3 4\n", "a point has one place")
        self.refused("map\n  line Round: 1 2\n", "a line several")


class TerminalTest(SketchCase):
    TALK = textwrap.dedent("""\
        terminal Claude
          > Rebuild the report
          I can do it tonight:
            prices    2h
            orders    3h
          ? Shall I tell the client
          > Yes
        """)

    def test_what_the_user_types_looks_different_from_what_the_agent_says(self):
        page = self.drawn(self.TALK)

        self.assertIn("Claude", self.labels(page))
        typed, said, last = page.evaluate(
            "['> Rebuild the report', 'prices', '> Yes'].map(words => getComputedStyle("
            "  $$('figure *').findLast(e => e.innerText.startsWith(words))).color)"
        )
        self.assertEqual(typed, last)
        self.assertNotEqual(typed, said)

    def test_what_is_lined_up_stays_lined_up(self):
        self.assertIn("prices    2h", self.labels(self.drawn(self.TALK)))

    def test_a_message_or_a_whole_conversation_can_be_undecided(self):
        (box,) = self.dashed(self.drawn(self.TALK))
        self.assertEqual(" ".join(box.split()), "Shall I tell the client?")

        whole, _ = self.dashed(self.drawn(f"? {self.TALK}"))
        self.assertIn("Rebuild the report", whole)

    def test_a_diff_is_shown_as_it_is(self):
        page = self.drawn("terminal\n  Edit prices.py\n    - price = old\n    + price = new\n")

        self.assertIn("+ price = new", self.labels(page))

    def test_a_line_further_right_than_the_next_stays_there(self):
        page = self.drawn("terminal\n      Welcome\n  > Rebuild the report\n")

        welcome, typed = page.evaluate("$$('.terminal div').map(d => d.getBoundingClientRect().left)")
        self.assertGreater(welcome, typed)

    def test_a_conversation_with_nothing_in_it_is_an_error(self):
        self.refused("terminal Claude\n", "nothing in: terminal Claude")


class HandmadeTest(SketchCase):
    """Drawings written by hand in HTML and JavaScript."""

    STEPS = textwrap.dedent("""\
        html
          <style> p { color: rgb(1, 2, 3); font-size: 40px } button { display: none } </style>
          <p id="stock"></p>
          <a href="#" onclick="sell()">Sell</a>
          <script>
            var content = 3;

            function sell() { document.getElementById('stock').innerText = `${content--} chairs left`; }
            sell();
          </script>
        """)

    def in_frame(self, page, expression):
        """The value of `expression` in the drawing, where `document` is its own."""
        return page.evaluate(f"$('iframe').contentWindow.eval({expression!r})")

    def test_is_drawn_and_its_script_works(self):
        page = self.drawn(self.STEPS)
        self.assertIn("3 chairs left", self.in_frame(page, "document.body.innerText"))

        self.in_frame(page, "document.querySelector('a').click()")

        self.assertIn("2 chairs left", self.in_frame(page, "document.body.innerText"))

    def test_its_styles_do_not_change_the_other_drawings(self):
        looks = (
            "$$('.screen :is(p, button)').map(e => { var s = getComputedStyle(e);"
            "  return [s.display, s.color, s.fontSize]; })"
        )
        screen = "screen Orders\n  text Hello\n  button Add\n"
        alone = self.drawn(screen).evaluate(looks)
        self.draw(screen)

        page = self.drawn(f"===\n{screen}===\n{self.STEPS}")

        self.assertEqual(page.evaluate(looks), alone)
        self.assertEqual(
            self.in_frame(page, "getComputedStyle(document.querySelector('p')).fontSize"), "40px"
        )

    def test_is_seen_whole_however_tall_it_gets(self):
        tall = (
            "html\n  <style> body { min-height: 100vh } </style>\n  <p>First</p>\n"
            "  <div style='height: 700px' hidden>Last</div>\n"
        )
        page = self.drawn(tall)
        low = page.evaluate("$('iframe').offsetHeight")
        self.assertLess(low, 300)

        self.in_frame(page, "document.querySelector('div').hidden = false")

        page.evaluate(
            "new Promise(resolve => setInterval(() => {"
            "  var root = $('iframe').contentDocument.documentElement;"
            "  if (root.clientHeight > 700 && root.scrollHeight == root.clientHeight) resolve(); }, 50))"
        )

    def test_is_seen_whole_whatever_places_it(self):
        drawings = {
            "positioned": "<h3>Hall</h3><div style='position: absolute; top: 80px; height: 300px'>A</div>",
            "only positioned": "<div style='position: absolute; top: 80px; height: 300px'>A</div>",
            "full height": "<style> html, body { height: 100% } </style><div style='height: 380px'>A</div>",
            "shrunk": "<div style='position: absolute; height: 380px; width: 4000px'>A</div>",
        }
        for name, drawing in drawings.items():
            with self.subTest(name):
                page = self.drawn(f"html\n  {drawing}\n")

                bottom, height = self.in_frame(
                    page,
                    "[document.querySelector('div').getBoundingClientRect().bottom, innerHeight]",
                )
                self.assertAlmostEqual(bottom, height, delta=2)

    def test_is_seen_whole_however_wide_it_is(self):
        wide = "html\n  <div style='width: 1500px; height: 300px'><b style='float: right'>Last</b></div>\n"
        page = self.drawn(f"===\n{wide}===\n{wide}")

        (right, bottom), width, height = self.in_frame(
            page,
            "(() => { var last = document.querySelector('b').getBoundingClientRect();"
            "  return [[last.right, last.bottom], innerWidth, innerHeight]; })()",
        )
        self.assertLessEqual(right, width + 1)
        self.assertLess(bottom, height)
        self.assertLess(height, 300)

    def test_follows_the_theme_of_the_page(self):
        page = self.drawn("html\n  <p>Hello</p>\n")
        page.send(
            "Emulation.setEmulatedMedia",
            features=[{"name": "prefers-color-scheme", "value": "dark"}],
        )
        self.assertEqual(
            self.in_frame(page, "getComputedStyle(document.querySelector('p')).color"),
            "rgb(230, 232, 238)",
        )

    def test_one_that_fails_is_an_error(self):
        drawings = {
            "<p>Hello</p><script> sell() </script>": "sell is not defined",
            "<p>Hello</p><script> var a = ( </script>": "Unexpected",
            "<p>Hello</p><script> requestAnimationFrame(() => sell()) </script>": "sell is not defined",
            "<p>Hello</p><script> (async () => sell())() </script>": "sell is not defined",
            "<p>Hello</p><img src='https://example.com/a.png'>": "https://example.com/a.png",
            "<script> var chairs = 3 </script>": "nothing is drawn",
            "<style> body { margin: 9px; min-height: 100vh } </style><p>Hello</p>": "vh",
        }
        for drawing, why in drawings.items():
            with self.subTest(drawing):
                self.refused(f"html\n  {drawing}\n", why)

    def test_one_whose_script_never_ends_is_an_error(self):
        self.refused("html\n  <p>Hello</p><script>while(true){}</script>\n", "the drawing never")

    def test_the_error_of_one_names_it_among_several(self):
        result = self.draw(f"=== Today\n{FLOW}=== Tomorrow\nhtml\n  <script> sell() </script>\n")

        self.assertIn("drawing 2 (Tomorrow): ", result.stderr)

    def test_one_can_be_undecided(self):
        page = self.drawn("? html\n  <p>Hello</p>\n")

        self.assertEqual(len(self.dashed(page)), 1)


class SideBySideTest(SketchCase):
    def test_drawings_given_together_are_side_by_side_under_their_captions(self):
        page = self.drawn(
            "=== Before tax\nflowchart LR\n  A[100] --> B[90]\n"
            "=== After tax\nflowchart LR\n  A[120] --> B[108]\n"
        )

        boxes = page.evaluate(
            "[...document.querySelectorAll('figure')].map(f => {"
            "  var r = f.getBoundingClientRect();"
            "  return {text: f.innerText, left: r.left, right: r.right, top: r.top}; })"
        )
        before, after = boxes
        self.assertIn("Before tax", before["text"])
        self.assertIn("90", before["text"])
        self.assertIn("After tax", after["text"])
        self.assertIn("108", after["text"])
        self.assertEqual(before["top"], after["top"])
        self.assertLess(before["right"], after["left"])

    def test_three_drawings_and_no_caption(self):
        page = self.drawn("===\nmindmap\n  Red\n===\nmindmap\n  Green\n===\nmindmap\n  Blue\n")

        tops = page.evaluate(
            "[...document.querySelectorAll('figure')].map(f => f.getBoundingClientRect().top)"
        )
        self.assertEqual(len(tops), 3)
        self.assertEqual(len(set(tops)), 1)


class PlaceTest(SketchCase):
    def test_a_sketch_is_at_the_top_with_its_number_and_the_big_picture_below(self):
        self.draw("mindmap\n  Prices\n", "--part", "Report")
        self.draw("mindmap\n  Tonight\n", "--sketch", "Q4")
        result = self.draw("mindmap\n  Tomorrow\n", "--sketch", "1a")

        words = self.labels(self.open(result.stdout.strip())).split()
        self.assertEqual(words, ["Q4", "Tonight", "1a", "Tomorrow", "Report", "Prices"])

    def test_a_drawing_given_again_takes_the_place_of_the_first(self):
        self.draw("mindmap\n  Prices\n", "--part", "Report")
        self.draw("mindmap\n  Draft\n", "--part", "Orders")
        result = self.draw("mindmap\n  Dates\n", "--part", "Report")

        words = self.labels(self.open(result.stdout.strip())).split()
        self.assertEqual(words, ["Report", "Dates", "Orders", "Draft"])


class OpenPageTest(SketchCase):
    """What happens on a page the owner already has open."""

    def top(self, page, name):
        """How far down the window the Big picture's part `name` is."""
        return page.evaluate(
            "[...document.querySelectorAll('section')]"
            f"  .find(s => s.innerText.includes({name!r})).getBoundingClientRect().top"
        )

    def test_shows_a_new_drawing_by_itself(self):
        page = self.drawn(FLOW)

        self.draw("mindmap\n  Tomorrow\n", "--sketch", "Q4")

        self.shows(page, "Tomorrow")
        self.assertIn("Kept", self.labels(page))

    def test_a_drawing_given_again_replaces_the_one_shown(self):
        page = self.drawn(FLOW)

        self.draw("mindmap\n  Tomorrow\n")

        self.shows(page, "Tomorrow")
        self.assertNotIn("Kept", self.labels(page))

    def test_keeps_the_place_the_owner_scrolled_to(self):
        tall = "flowchart TB\n  A --> B --> C --> D --> E --> F --> G --> H --> I --> J\n"
        for part in ["Orders", "Report", "Prices"]:
            page = self.draw(tall, "--part", part).stdout.strip()
        page = self.open(page)
        page.evaluate("scrollTo(0, document.querySelectorAll('section')[1].offsetTop - 50)")
        self.assertAlmostEqual(self.top(page, "Report"), 50, delta=2)

        self.draw("mindmap\n  Tomorrow\n", "--sketch", "Q4")
        self.shows(page, "Tomorrow")
        self.assertAlmostEqual(self.top(page, "Report"), 50, delta=2)

        self.draw(f"{tall}  J --> Last\n", "--part", "Report")
        self.shows(page, "Last")
        self.assertAlmostEqual(self.top(page, "Report"), 50, delta=2)

    def test_keeps_the_place_in_a_drawing_written_by_hand(self):
        tall = "html\n  <p style='height: 2000px'>Kept</p>\n"
        page = self.drawn(tall)
        page.evaluate("scrollTo(0, 1000)")

        self.draw(f"=== Last\n{tall}")
        self.shows(page, "Last")
        page.evaluate("$('iframe').checked")

        self.assertAlmostEqual(page.evaluate("scrollY"), 1000, delta=60)

    def test_keeps_the_screen_the_owner_is_on(self):
        page = self.drawn(f"=== Today\n{SHOP}=== Tomorrow\n{SHOP}")
        self.click(page, "Durand")

        changed = SHOP.replace("3 chairs", "4 chairs")
        self.draw(f"=== Today\n{changed}=== Tomorrow\n{SHOP}")
        self.shows(page, "4 chairs")
        self.assertIn("Durand", self.labels(page))

        self.draw(f"=== Yesterday\n{ORDERS}  text Before\n=== Today\n{SHOP}=== Tomorrow\n{SHOP}")
        self.shows(page, "Before")
        self.assertIn("3 chairs", self.labels(page))

        self.draw(f"=== Today\n{ORDERS}  text Last\n")
        self.shows(page, "Last")


class EnlargeTest(SketchCase):
    """A drawing clicked to see it bigger, as the owner moves and zooms it with the mouse."""

    # Where the owner reads `words`: in the enlarged copy if there is one, else on the page.
    WHERE = """(words => {
        var found = $$('.enlarged *').concat($$('.drawings *'))
            .filter(e => e.textContent.trim() === words && !e.children.length)[0];
        var r = found.getBoundingClientRect();
        return {x: r.x + r.width / 2, y: r.y + r.height / 2, width: r.width};
    })"""

    def setUp(self):
        super().setUp()
        self.page = self.drawn(FLOW)
        self.page.send(
            "Emulation.setDeviceMetricsOverride", width=1200, height=800, deviceScaleFactor=1, mobile=False
        )

    def where(self, words):
        return self.page.evaluate(f"{self.WHERE}({words!r})")

    def mouse(self, kind, at, **more):
        self.page.send("Input.dispatchMouseEvent", type=kind, x=at["x"], y=at["y"], **more)

    def click_on(self, words):
        at = self.where(words)
        for kind in ["mousePressed", "mouseReleased"]:
            self.mouse(kind, at, button="left", clickCount=1)

    def enlarged(self):
        return self.page.evaluate("!!$('.enlarged')")

    def test_a_diagram_clicked_is_bigger_over_the_page(self):
        small = self.where("Kept")

        self.click_on("Kept")

        self.assertTrue(self.enlarged())
        self.assertGreater(self.where("Kept")["width"], small["width"] * 1.5)

    def test_the_wheel_zooms_around_the_pointer(self):
        self.click_on("Kept")
        before = self.where("Kept")

        self.mouse("mouseWheel", before, deltaX=0, deltaY=-300)

        after = self.where("Kept")
        self.assertGreater(after["width"], before["width"] * 1.2)
        self.assertAlmostEqual(after["x"], before["x"], delta=2)
        self.assertAlmostEqual(after["y"], before["y"], delta=2)

    def test_dragging_moves_it(self):
        self.click_on("Kept")
        before = self.where("Kept")

        self.mouse("mousePressed", before, button="left", clickCount=1)
        to = {"x": before["x"] + 100, "y": before["y"] + 50}
        self.mouse("mouseMoved", to, button="left", buttons=1)
        self.mouse("mouseReleased", to, button="left", clickCount=1)

        after = self.where("Kept")
        self.assertAlmostEqual(after["x"], before["x"] + 100, delta=2)
        self.assertAlmostEqual(after["y"], before["y"] + 50, delta=2)
        self.assertTrue(self.enlarged())

    def test_esc_closes_it(self):
        self.click_on("Kept")

        for kind in ["keyDown", "keyUp"]:
            self.page.send(
                "Input.dispatchKeyEvent", type=kind, key="Escape", code="Escape", windowsVirtualKeyCode=27
            )

        self.assertFalse(self.enlarged())

    def test_a_map_can_be_enlarged(self):
        self.draw(MapTest.ROUND)
        self.shows(self.page, "Depot")

        self.click_on("Depot")

        self.assertTrue(self.enlarged())

    def test_a_screen_clicked_is_not_enlarged(self):
        self.draw(SHOP)
        self.shows(self.page, "Durand")

        self.click_on("Durand")

        self.assertFalse(self.enlarged())
        self.assertIn("3 chairs", self.labels(self.page))

    def test_follows_the_drawing_drawn_again_while_enlarged(self):
        self.click_on("Kept")

        self.draw("flowchart LR\n  A[Redrawn] --> B\n")
        self.page.evaluate(
            "new Promise(resolve => setInterval(() => {"
            "  if ($('.enlarged')?.innerText.includes('Redrawn')) resolve(); }, 50))"
        )

    def test_closes_when_the_drawing_leaves_the_page(self):
        self.click_on("Kept")

        self.sketch("remove", str(self.folder), "--part", "Orders")

        self.page.evaluate(
            "new Promise(resolve => setInterval(() => { if (!$('.enlarged')) resolve(); }, 50))"
        )


class RemoveTest(SketchCase):
    """What `sketch remove` takes off the page: Sketches, or a part of the Big picture."""

    def setUp(self):
        super().setUp()
        self.draw("mindmap\n  Prices\n", "--part", "Report")
        self.draw("mindmap\n  Tonight\n", "--sketch", "Q4")
        self.draw("mindmap\n  Tomorrow\n", "--sketch", "1a")
        self.page = self.draw("mindmap\n  Never\n", "--sketch", "Q5").stdout.strip()

    def words(self):
        return self.labels(self.open(self.page)).split()

    def test_one_sketch_or_several(self):
        self.sketch("remove", str(self.folder), "Q4", "Q5")

        self.assertEqual(self.words(), ["1a", "Tomorrow", "Report", "Prices"])

    def test_all_the_sketches(self):
        self.sketch("remove", str(self.folder))

        self.assertEqual(self.words(), ["Report", "Prices"])

    def test_a_sketch_that_is_not_there_is_an_error_and_the_page_stays(self):
        result = self.sketch("remove", str(self.folder), "Q4", "Report")

        self.assertEqual(result.returncode, 1)
        self.assertIn("no Sketch Report", result.stderr)
        self.assertIn("Tonight", self.words())

    def test_a_part_of_the_big_picture_that_no_longer_holds(self):
        self.draw("mindmap\n  Dropped\n", "--part", "Alerts")

        self.sketch("remove", str(self.folder), "--part", "Alerts")

        self.assertEqual(self.words(), ["Q4", "Tonight", "1a", "Tomorrow", "Q5", "Never", "Report", "Prices"])

    def test_a_part_that_is_not_there_is_an_error_and_the_page_stays(self):
        result = self.sketch("remove", str(self.folder), "--part", "Q4")

        self.assertEqual(result.returncode, 1)
        self.assertIn("no part Q4", result.stderr)
        self.assertIn("Tonight", self.words())


class RoundTest(SketchCase):
    def changed(self, page):
        """The names the owner sees highlighted."""
        return page.evaluate(
            "[...document.querySelectorAll('h2')]"
            "  .filter(h => getComputedStyle(h).backgroundColor != 'rgba(0, 0, 0, 0)')"
            "  .map(h => h.innerText)"
        )

    def test_the_parts_drawn_since_the_round_started_are_marked_as_changed(self):
        self.sketch("round", str(self.folder))
        for part in ["Orders", "Report", "Prices"]:
            self.draw(FLOW, "--part", part)
        self.sketch("round", str(self.folder))
        self.draw(FLOW, "--sketch", "Q4")
        result = self.draw(FLOW, "--part", "Report")

        page = self.open(result.stdout.strip())

        self.assertEqual(self.changed(page), ["Report"])
        self.assertIn("Prices", self.labels(page))


class OpeningTest(SketchCase):
    """Opening the page in the owner's browser, with a stand-in for xdg-open."""

    def setUp(self):
        super().setUp()
        self.bin = self.folder / "bin"
        self.bin.mkdir()
        self.env = {"PATH": f"{self.bin}:{os.environ['PATH']}"}

    def test_opens_the_page_at_the_first_drawing_only(self):
        opened = self.folder / "opened"
        program(self.bin / "xdg-open", f'echo "$@" >> {opened}')

        self.sketch("round", str(self.folder), env=self.env)
        first = self.draw(FLOW, env=self.env)
        self.draw(FLOW, "--sketch", "Q4", env=self.env)
        self.sketch("remove", str(self.folder), env=self.env)

        self.assertEqual(opened.read_text(), first.stdout)

    def test_two_first_drawings_at_once_are_both_on_the_page_opened_once(self):
        opened = self.folder / "opened"
        program(self.bin / "xdg-open", f'echo "$@" >> {opened}')

        with ThreadPoolExecutor() as pool:
            part = pool.submit(self.draw, "mindmap\n  Red\n", "--part", "Orders", env=self.env)
            pool.submit(self.draw, "mindmap\n  Blue\n", "--sketch", "Q4", env=self.env)

        self.assertEqual(opened.read_text(), part.result().stdout)
        words = self.labels(self.open(part.result().stdout.strip())).split()
        self.assertEqual(words, ["Q4", "Blue", "Orders", "Red"])

    def test_says_when_the_page_cannot_be_opened_and_exits_without_an_error(self):
        program(self.bin / "xdg-open", "exit 3")

        result = self.draw(FLOW, env=self.env)

        self.assertEqual(result.returncode, 0)
        self.assertIn("could not be opened", result.stderr)
        self.assertIn("Kept", self.labels(self.open(result.stdout.strip())))

    def test_does_not_wait_for_a_browser_that_stays_open(self):
        program(self.bin / "xdg-open", "exec sleep 20")

        start = time.monotonic()
        result = self.draw(FLOW, env=self.env)

        self.assertLess(time.monotonic() - start, 10)
        self.assertEqual((result.returncode, result.stderr), (0, ""))


class DeletionTest(SketchCase):
    def test_removes_the_files_of_the_page_and_a_tab_left_open_says_it_is_over(self):
        (self.folder / "log").write_text("not the page's")
        page = self.drawn(FLOW)

        result = self.sketch("delete", str(self.folder))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([file.name for file in self.folder.iterdir()], ["log"])
        self.shows(page, "The grilling is over")
        self.assertNotIn("Kept", self.labels(page))

    def test_a_drawing_being_checked_does_not_bring_the_page_back(self):
        self.draw(FLOW)
        bin = self.folder / "bin"
        bin.mkdir()
        program(bin / "brave", f'{SCRIPT} delete {self.folder}\nexec {shutil.which("brave")} "$@"')

        result = self.draw(FLOW, env={"PATH": f"{bin}:{os.environ['PATH']}"})

        self.assertEqual(result.returncode, 1)
        self.assertIn("deleted", result.stderr)
        self.assertEqual([file.name for file in self.folder.iterdir()], ["bin"])

    def test_two_folders_have_two_pages(self):
        one, other = self.folder / "one", self.folder / "other"
        self.sketch("draw", str(one), "--part", "Orders", input="mindmap\n  Red\n")
        drawn = self.sketch("draw", str(other), "--part", "Orders", input="mindmap\n  Blue\n")

        self.sketch("delete", str(one))

        words = self.labels(self.open(drawn.stdout.strip())).split()
        self.assertEqual(words, ["Orders", "Blue"])


class BrokenTest(SketchCase):
    def test_a_broken_diagram_says_what_is_wrong_and_leaves_the_page(self):
        before = self.draw(FLOW)

        result = self.draw("flowchart LR\n  A[Report --> B{\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("Parse error on line 2", result.stderr)
        self.assertIn("Kept", self.labels(self.open(before.stdout.strip())))

    def test_the_error_names_the_broken_drawing_among_several(self):
        result = self.draw("=== Today\nmindmap\n  Red\n=== Tomorrow\nhello\n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("drawing 2 (Tomorrow): ", result.stderr)
        self.assertNotIn("drawing 1", result.stderr)

    def test_no_drawing_is_an_error(self):
        result = self.draw("  \n")

        self.assertEqual(result.returncode, 1)
        self.assertIn("no drawing", result.stderr)

    def test_a_drawing_with_nothing_in_it_is_an_error(self):
        for nothing in ["", "flowchart LR\n"]:
            with self.subTest(nothing):
                result = self.draw(f"=== Today\n{FLOW}=== Tomorrow\n{nothing}")

                self.assertEqual(result.returncode, 1)
                self.assertIn("drawing 2 (Tomorrow): ", result.stderr)

    def test_the_page_loads_nothing_from_the_internet(self):
        page = self.drawn(FLOW)

        blocked = page.evaluate(
            "new Promise(resolve => {"
            "  document.addEventListener('securitypolicyviolation', e => resolve(e.blockedURI));"
            "  var image = new Image();"
            "  image.onerror = () => setTimeout(resolve, 100, 'not blocked by the page');"
            "  image.src = 'https://example.com/a.png'; })"
        )
        self.assertEqual(blocked, "https://example.com/a.png")

    def test_no_text_of_a_drawing_is_run_as_a_script_of_the_page(self):
        page = self.drawn('flowchart LR\n  A["</script><b>bold</b>"] --> B[Last]\n')

        self.assertIn("Last", self.labels(page))


class MermaidCopyTest(SketchCase):
    def test_draws_without_network_once_the_copy_is_there(self):
        self.draw(FLOW)

        result = self.draw(FLOW, env=NO_NETWORK)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Kept", self.labels(self.open(result.stdout.strip())))

    def test_a_damaged_copy_is_not_used(self):
        self.draw(FLOW)
        cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "sketch"
        damaged = self.folder / "cache"
        shutil.copytree(cache, damaged / "sketch")
        for copy in (damaged / "sketch").iterdir():
            copy.write_text("alert('not mermaid')")

        result = self.draw(FLOW, env={**NO_NETWORK, "XDG_CACHE_HOME": str(damaged)})

        self.assertEqual(result.returncode, 1)
        self.assertIn("Mermaid could not be downloaded", result.stderr)


class HangTest(SketchCase):
    def test_a_browser_that_never_answers_is_killed_and_the_page_stays(self):
        before = self.draw(FLOW)
        bin = self.folder / "bin"
        bin.mkdir()
        pid = self.folder / "pid"
        program(bin / "brave", f"echo $$ > {pid}\nexec sleep 60")

        start = time.monotonic()
        result = self.draw("mindmap\n  Red\n", env={"PATH": f"{bin}:{os.environ['PATH']}"})

        self.assertLess(time.monotonic() - start, 8)
        self.assertEqual(result.returncode, 1)
        self.assertIn("headless Brave was killed", result.stderr)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(pid.read_text()), 0)
        self.assertIn("Kept", self.labels(self.open(before.stdout.strip())))


class HelpTest(SketchCase):
    def test_each_kind_of_drawing_has_an_example_that_works(self):
        help = self.sketch("--help").stdout

        # The examples are one input the command takes as it is.
        examples = textwrap.dedent(help[help.index("\n  === ") :])
        page = self.drawn(examples)

        captions = page.evaluate(
            "[...document.querySelectorAll('figcaption')].map(c => c.innerText)"
        )
        self.assertEqual(
            captions,
            ["A flow", "A timeline", "A state machine", "A mind map", "A chart", "Shares"]
            + ["A table", "A map", "A terminal", "Screens", "A rule to try", "By hand"],
        )
        self.assertEqual(page.evaluate("$$('input[readonly]').map(i => i.value)"), ["108.00 €"])
        self.assertIn("40 left", page.evaluate("$('iframe').contentDocument.body.innerText"))


if __name__ == "__main__":
    unittest.main()

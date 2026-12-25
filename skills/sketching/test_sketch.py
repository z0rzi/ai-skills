"""Tests for the `sketch` command: what it puts on the page, as headless Brave renders it.

Run from this folder: python3 -m unittest test_sketch
The first run needs the network, for the copy of Mermaid the command keeps on the machine.
"""

import colorsys
import os
import re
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
table Orders
  Client | Amount
  Durand | 1 240 €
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
        """Draws `text` where `place` says on the page, or as its section 1, Orders."""
        place = place or ("--section", "1", "Orders")
        return self.sketch("draw", str(self.folder), *place, input=text, env=env)

    def sketch(self, *args, input="", env=None, script=SCRIPT):
        return subprocess.run(
            [str(script), *args],
            input=input,
            capture_output=True,
            text=True,
            env={**os.environ, **(env or {})},
        )

    def drawn(self, text, *place):
        """The page, opened after the command drew `text` where `place` says, or as its section 1, Orders."""
        result = self.draw(text, *place)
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

    def dashed(self, page):
        """The words of each dashed box the owner sees."""
        return page.evaluate(
            "[...document.querySelectorAll('.drawings *')]"
            "  .filter(e => { var s = getComputedStyle(e);"
            "    return [s.borderStyle, s.outlineStyle].includes('dashed'); })"
            "  .map(e => e.innerText ?? e.textContent)"
        )

    def in_frame(self, page, expression):
        """The value of `expression` in the first drawing written by hand, where `document` is its own."""
        return page.evaluate(f"$('iframe').contentWindow.eval({expression!r})")

    def assert_changed_at_the_top_right(self, page, name):
        """The section `name` of `page` says "changed" at its top right, after its title and level with it."""
        word, section, title = page.evaluate(
            "(s => [$$('*', $('.title', s)).find(e => e.innerText == 'changed'), s, $('h3', s)]"
            "  .map(e => e.getBoundingClientRect().toJSON()))"
            f"({SECTION}({name!r}))"
        )
        self.assertAlmostEqual(word["right"], section["right"], delta=2)
        self.assertGreater(word["left"], title["right"])
        self.assertLess(abs((word["top"] + word["bottom"]) / 2 - (title["top"] + title["bottom"]) / 2), title["height"] / 2)

    def three_tall_sections(self):
        """The page, open on three tall sections: Orders, Report and Prices."""
        for number, title in enumerate(["Orders", "Report", "Prices"], 1):
            page = self.draw(TALL, "--section", str(number), title).stdout.strip()
        return self.open(page)

    def top(self, page, name):
        """How far down the window the section `name` is, as the owner sees it at the next frame."""
        return page.evaluate(
            "new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve("
            f"  {SECTION}({name!r}).getBoundingClientRect().top))))"
        )

    def scroll_to(self, page, name, top):
        """Scrolls until the section `name` is `top` pixels down the window."""
        page.evaluate(f"scrollBy(0, {SECTION}({name!r}).getBoundingClientRect().top - {top})")
        self.assertAlmostEqual(self.top(page, name), top, delta=2)

    def refused(self, text, why, *place):
        """The command says `why` it does not draw `text` where `place` says, and the page stays as it was."""
        before = self.draw(ORDERS)

        result = self.draw(text, *place)

        self.assertEqual(result.returncode, 1)
        self.assertIn(why, result.stderr)
        self.assertIn("Durand", self.labels(self.open(before.stdout.strip())))
        return result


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


class TableRuleTest(SketchCase):
    """A table with a script, for the rule being decided."""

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

    def test_a_table_written_as_markdown_is_an_error(self):
        self.refused("table\n  | Client |\n  |---|\n", 'starts with "|"')

    def test_rows_and_columns_marked_new_with_a_plus_are_highlighted(self):
        page = self.drawn("table\n  Client | + Discount | Margin\n  Durand | 10 % | 30 %\n  + Martin | 5 % | 20 %\n")

        new, plain = page.evaluate(
            "['Martin', 'Durand'].map(words => getComputedStyle($$('td').find(e => e.innerText == words)).backgroundColor)"
        )
        self.assertNotEqual(new, plain)
        cells = page.evaluate(
            f"$$('th, td').filter(e => getComputedStyle(e).backgroundColor == {new!r}).map(e => e.innerText)"
        )
        self.assertEqual(cells, ["DISCOUNT", "10 %", "Martin", "5 %", "20 %"])

    def test_a_table_wider_than_its_section_scrolls_inside_its_figure(self):
        page = self.drawn("table\n  Client | Note\n  Durand | " + "already_present_in_the_database_" * 4 + "\n")
        page.send("Emulation.setDeviceMetricsOverride", width=600, height=800, deviceScaleFactor=1, mobile=False)

        # What shows right of the figure, at the height of the widest cell: just past its border, and at the
        # window's edge.
        figure, cell, seen = page.evaluate(
            "(() => { var figure = $('figure').getBoundingClientRect(), cell = $$('td').at(-1).getBoundingClientRect();"
            "  var y = cell.top + cell.height / 2;"
            "  return [figure.toJSON(), cell.toJSON(), [figure.right + 2, figure.right + 12, 595].map(x => document.elementFromPoint(x, y)?.tagName)]; })()"
        )
        page.evaluate("$$('td').at(-1).scrollIntoView({inline: 'end'})")
        scrolled_to_its_end = page.evaluate("$$('td').at(-1).getBoundingClientRect().right")

        self.assertGreater(cell["right"], figure["right"])
        self.assertNotIn("TD", seen)
        self.assertLess(scrolled_to_its_end, figure["right"])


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


class ScatterTest(SketchCase):
    """Scatter charts, drawn by the page."""

    ORDERS = textwrap.dedent("""\
        scatter Orders
          x-axis Amount (€)
          y-axis Days late
          series Paid
            Durand: 120 0
            Martin: 310 2.5
          series Late
            Petit: 80 12
            Roux: 450 9
        """)
    GIVEN = {"Durand": (120, 0), "Martin": (310, 2.5), "Petit": (80, 12), "Roux": (450, 9)}

    # Each point: its label, the centre of its dot, and the colour of its dot.
    POINTS = """$$('.drawings .point').map(p => {
        var r = $('circle', p).getBoundingClientRect();
        return [$('text', p).textContent, r.x + r.width / 2, r.y + r.height / 2, getComputedStyle($('circle', p)).fill];
    })"""

    def points(self, page, count):
        """The points of the page, once `count` of them are drawn."""
        page.evaluate(
            f"new Promise(resolve => setInterval(() => {{ if ($$('.drawings .point').length == {count}) resolve(); }}, 50))"
        )
        return page.evaluate(self.POINTS)

    def ticks(self, page, axis):
        """The numbers along `axis`, each with where it is: its middle across x, or up y."""
        return page.evaluate(
            f"$$('.drawings .ticks.{axis} text').map(t => {{ var r = t.getBoundingClientRect();"
            f"  return [Number(t.textContent), {'r.x + r.width / 2' if axis == 'x' else 'r.y + r.height / 2'}]; }})"
        )

    def test_every_point_is_where_the_numbers_along_its_axes_say_in_the_colour_of_its_series(self):
        page = self.drawn(self.ORDERS)

        points = self.points(page, 4)

        self.assertEqual([p[0] for p in points], ["Durand", "Martin", "Petit", "Roux"])
        for i, axis in [(1, "x"), (2, "y")]:
            ticks = self.ticks(page, axis)
            self.assertGreaterEqual(len(ticks), 3)
            (low, low_at), (high, high_at) = ticks[0], ticks[-1]
            for point in points:
                with self.subTest(point=point[0], axis=axis):
                    value = self.GIVEN[point[0]][i - 1]
                    self.assertAlmostEqual(point[i], low_at + (value - low) / (high - low) * (high_at - low_at), delta=1)
        durand, martin, petit, roux = points
        self.assertLess(petit[2], durand[2])
        self.assertEqual(durand[3], martin[3])
        self.assertEqual(petit[3], roux[3])
        self.assertNotEqual(durand[3], petit[3])

    # Each word of the scatter, with its contrast with the colour of its drawing.
    CONTRASTS = """$$('.drawings svg text').map(t => {
        var light = c => c.match(/[\\d.]+/g).slice(0, 3).map(Number).map(c => c / 255)
            .map(c => c <= .04 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4)
            .reduce((sum, c, i) => sum + c * [.2126, .7152, .0722][i], .05);
        var [a, b] = [getComputedStyle(t).fill, getComputedStyle(t.closest('figure')).backgroundColor].map(light);
        return [t.textContent, Math.max(a, b) / Math.min(a, b)];
    })"""

    def test_the_axes_carry_their_names_and_every_word_reads_in_both_themes(self):
        page = self.drawn(self.ORDERS)

        for theme in ["light", "dark"]:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
            page.evaluate(
                "new Promise(resolve => setInterval(() => {"
                f"  if (matchMedia('(prefers-color-scheme: {theme})').matches) resolve(); }}, 50))"
            )
            self.points(page, 4)
            words = page.evaluate(self.CONTRASTS)
            for word, contrast in words:
                with self.subTest(theme=theme, word=word):
                    self.assertGreater(contrast, 4.5)
            words = [word for word, _ in words]
            for word in ["Amount (€)", "Days late", "Durand", "Roux"]:
                self.assertIn(word, words)
        legend = page.evaluate("$('.drawings .legend').innerText")
        self.assertEqual(legend.split(), ["Paid", "Late"])
        # The name of x under the numbers along it, the name of y above the numbers along it.
        (x_name, x_numbers), (y_name, y_numbers) = page.evaluate(
            "[['Amount (€)', 'x', 'bottom', 'top'], ['Days late', 'y', 'top', 'bottom']].map(([w, axis, near, far]) =>"
            "  [$$('.drawings text').find(t => t.textContent == w).getBoundingClientRect()[far],"
            "   $$('.drawings .ticks.' + axis + ' text').map(t => t.getBoundingClientRect()[near])])"
        )
        self.assertGreater(x_name, max(x_numbers))
        self.assertLess(y_name, min(y_numbers))

    def test_labels_of_points_close_together_cover_neither_each_other_nor_a_dot(self):
        page = self.drawn(
            "scatter\n  x-axis Amount\n  y-axis Days\n  Durand: 120 0\n  Bernard: 125 0.3\n"
            "  Lefebvre: 118 0.6\n  Moreau: 122 0.2\n  Roux: 450 9\n"
        )
        self.points(page, 5)

        overlaps = page.evaluate(
            """(() => {
            var boxes = s => $$('.drawings .point ' + s).map(e => [e.closest('.point'), e.getBoundingClientRect()]);
            var labels = boxes('text'), meet = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
            return labels.flatMap(([point, label]) => labels.concat(boxes('circle'))
                .filter(([other, box]) => other != point && meet(label, box))
                .map(([other]) => [point.textContent, other.textContent]));
            })()"""
        )
        self.assertEqual(overlaps, [])

    def test_a_point_that_is_not_two_numbers_is_an_error(self):
        for point in ["Durand: 120", "Durand: 120 two", "Durand: 120 2,5", "Durand 120 2", "Durand: 120 2 4"]:
            with self.subTest(point):
                self.refused(
                    f"scatter\n  x-axis Amount\n  y-axis Days\n  Martin: 310 2\n  {point}\n",
                    f'"{point}" is not a point "<label>: <x> <y>"',
                )

    def test_a_scatter_names_its_two_axes(self):
        for axes, why in {
            "  x-axis Amount\n": 'names its axes: "x-axis <name>" and "y-axis <name>"',
            "  x-axis Amount\n  y-axis\n": '"y-axis" has no name',
        }.items():
            with self.subTest(axes):
                self.refused(f"scatter\n{axes}  Martin: 310 2\n", why)

    def test_draws_with_no_network(self):
        self.draw(FLOW)

        result = self.draw(self.ORDERS, "--section", "2", "Late", env=NO_NETWORK)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.points(self.open(result.stdout.strip()), 4)), 4)

    def test_can_be_undecided(self):
        page = self.drawn(f"? {self.ORDERS}")

        self.points(page, 4)
        (box,) = self.dashed(page)
        self.assertIn("Durand", box)
        self.assertIn("?", box)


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


class CodeTest(SketchCase):
    """Pseudo-code, coloured by the page, with its holes, its 🤖 lines and its diff."""

    def test_each_kind_of_word_has_a_colour_of_its_own_in_both_themes(self):
        page = self.drawn('code Late payment\n  if total > 100:  # a big order\n    name = "Durand"\n'
                          '    send ship(order).date\n')

        self.assertIn("Late payment", self.labels(page))
        # A keyword, a number, a string, a comment, plain text, an action, a call, a property and an operator.
        words = ["if", "100", '"Durand"', "# a big order", "total", "send", "ship", "date", ">"]
        seen = {}
        for theme in ["light", "dark"]:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
            seen[theme] = self.coloured(page, *words)
            with self.subTest(theme=theme):
                self.assertEqual(len(set(seen[theme])), len(words), dict(zip(words, seen[theme])))
        for light, dark in zip(seen["light"], seen["dark"]):
            self.assertNotEqual(light, dark)

    # Each of `words` as the owner sees it in the code: the first piece of the code that holds it as a whole
    # word, as it is coloured (a word coloured alone, or a run of plain text), and the colour it shows.
    COLOURED = """(words => words.map(w => {
        var walk = document.createTreeWalker($('.drawings'), NodeFilter.SHOW_TEXT), node;
        var whole = new RegExp('(?<![\\\\p{L}\\\\p{M}\\\\p{N}_])' + w.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&')
            + '(?![\\\\p{L}\\\\p{M}\\\\p{N}_])', 'u');
        while ((node = walk.nextNode()))
            if (node.parentElement.closest('.src') && whole.test(node.data))
                return [node.data, getComputedStyle(node.parentElement).color];
    }))"""

    def pieces(self, page, *words):
        """The piece of the code each of `words` is in, and its colour."""
        found = page.evaluate(f"{self.COLOURED}({list(words)!r})")
        self.assertNotIn(None, found, f"not all of {words} are in the code")
        return found

    def coloured(self, page, *words):
        """The colour the owner sees on each of `words` in the code."""
        return [colour for _, colour in self.pieces(page, *words)]

    def test_french_control_words_are_keywords_as_their_english_counterparts_are(self):
        page = self.drawn("code\n  si x:\n  sinon:\n  pour chaque y dans z:\n  quand w\n  tant que v\n"
                          "  if x:\n  else:\n  for each y in z:\n  when w\n  while v\n")

        french = self.coloured(page, "si", "sinon", "pour", "chaque", "dans", "quand", "tant que")
        english = self.coloured(page, "if", "else", "for", "each", "in", "when", "while")
        plain, = self.coloured(page, "x")

        self.assertEqual(set(french), set(english))
        self.assertEqual(len(set(french)), 1, french)
        self.assertNotEqual(french[0], plain)

    def test_sql_keywords_in_capitals_are_keywords_and_a_capitalised_word_of_prose_is_not(self):
        page = self.drawn("code\n  if x:\n    INSERT runs(runid UNIQUE, name)\n  Insert the run once\n")

        keyword, insert, unique, prose, plain = self.coloured(page, "if", "INSERT", "UNIQUE", "Insert", "x")

        self.assertEqual([insert, unique], [keyword] * 2)
        self.assertEqual(prose, plain)

    def test_a_verb_of_pseudo_code_is_an_action_and_the_control_word_after_it_a_keyword(self):
        page = self.drawn("code\n  if x:\n    supprimé quand le batch a 30 jours\n")

        keyword, action, when, plain = self.coloured(page, "if", "supprimé", "quand", "batch")

        self.assertEqual(when, keyword)
        self.assertNotIn(action, [keyword, plain])

    def test_a_name_before_a_bracket_is_a_call_and_a_name_after_a_dot_a_property(self):
        page = self.drawn("code\n  if x:\n    rythme = historique(algo).durées / 2\n")

        found = self.pieces(page, "if", "historique", "durées", "rythme")

        # Each is coloured whole: an accented letter is part of its word.
        self.assertEqual([text for text, _ in found[1:3]], ["historique", "durées"])
        self.assertEqual(len({colour for _, colour in found}), 4, found)

    def test_operators_and_arrows_are_coloured_and_the_names_around_them_left_plain(self):
        page = self.drawn("code\n  fin = maintenant + 1\n  → if x > 0\n  une mise-à-jour et/ou rien\n")

        found = self.pieces(page, "=", "+", "→", ">", "fin", "maintenant", "x", "mise-à-jour", "et/ou")

        operators, names = [c for _, c in found[:4]], [c for _, c in found[4:]]
        self.assertEqual(len(set(operators)), 1, found)
        self.assertEqual(len(set(names)), 1, found)
        self.assertNotEqual(operators[0], names[0])
        # Each name is a piece of plain text of its own: no colour goes over it, nor into it.
        self.assertEqual([text for text, _ in found[4:7]], ["fin", "maintenant", "x"])

    def test_a_hole_shows_its_options_whole_brackets_in_it_included(self):
        page = self.drawn("code\n  wait = [❓ 0 · 3 · 7 days]\n  pick([❓ list[0] · list[-1]])  # first or last\n")

        self.assertEqual(self.dashed(page), ["❓ 0 · 3 · 7 days", "❓ list[0] · list[-1]"])
        self.assertIn("pick(❓ list[0] · list[-1])  # first or last", self.labels(page))

    def test_a_hole_left_open_is_an_error_that_names_its_line(self):
        result = self.refused("code\n  wait = 1\n  wait = [❓ 3 · [7] days\n", "line 4.2", "--section", "4", "Wait")

        self.assertIn('"[❓ 3 · [7] days" is not closed', result.stderr)

    # Each line of code: where its 🤖 ends if it shows one, where its code starts, its code, and all it shows.
    LINES = """$$('.drawings [data-line]').map(line => {
        var robot = [...line.querySelectorAll('*')].find(e => e.innerText == '🤖'), code = $('.src', line);
        return [robot && robot.getBoundingClientRect().right, code.getBoundingClientRect().left,
            code.innerText, line.innerText];
    })"""

    def test_a_line_the_ai_decided_shows_the_mark_apart_from_the_code(self):
        page = self.drawn("code\n  🤖 remind(after=3)\n  ship(today)\n  if late:\n    🤖 stop()\n")

        decided, plain, _, indented = page.evaluate(self.LINES)

        self.assertLessEqual(decided[0], decided[1])
        self.assertEqual(decided[2], "remind(after=3)")
        self.assertIsNone(plain[0])
        self.assertNotIn("🤖", plain[3])
        self.assertEqual(plain[1], decided[1])
        self.assertEqual(indented[2], "  stop()")

    def test_lines_written_with_minus_and_plus_show_as_removed_and_added(self):
        page = self.drawn("code\n  if late:\n    - remind(after=3)\n    🤖 + remind(after=7)\n")

        lines = page.evaluate(self.LINES)
        backgrounds = page.evaluate(
            "$$('.drawings [data-line]').map(l => getComputedStyle(l).backgroundColor.match(/[\\d.]+/g).map(Number))"
        )

        self.assertEqual([line[2] for line in lines], ["if late:", "  remind(after=3)", "  remind(after=7)"])
        self.assertEqual([line[3].replace("🤖", "").split()[0] for line in lines], ["if", "-", "+"])
        plain, removed, added = backgrounds
        self.assertEqual(plain[-1], 0)
        self.assertEqual(max(removed[:3]), removed[0])
        self.assertEqual(max(added[:3]), added[1])

    def test_scrolled_sideways_to_its_end_a_removed_or_added_line_is_coloured_up_to_its_last_character(self):
        page = self.drawn("code\n  - wait()\n  + " + "remind(after=7) and " * 8 + "stop()\n  ship(today)\n")
        page.send("Emulation.setDeviceMetricsOverride", width=600, height=800, deviceScaleFactor=1, mobile=False)

        box, lines = page.evaluate(
            "(() => { var box = $('.code'); box.scrollLeft = box.scrollWidth;"
            "  var r = box.getBoundingClientRect(), right = r.left + box.clientWidth;"
            "  return [{scrolled: box.scrollLeft, right: right}, $$('.drawings [data-line]').map(l =>"
            "    [l.getBoundingClientRect().right, $('.src', l).getBoundingClientRect().right])]; })()"
        )

        self.assertGreater(box["scrolled"], 0)
        (removed, _), (added, last), _ = lines
        self.assertGreaterEqual(added, last)
        # The box is scrolled by whole pixels.
        self.assertGreaterEqual(added, box["right"] - 1)
        self.assertEqual(removed, added)

    def drag(self, page, start, end):
        """The text the owner selects by dragging from the left of the line of code `start` to the end of `end`."""
        left, top, right, bottom = page.evaluate(
            "(([a, b]) => [a.left, (a.top + a.bottom) / 2, b.right, (b.top + b.bottom) / 2])"
            f"([$$('.drawings .cl')[{start}], $$('.drawings .src')[{end}]].map(e => e.getBoundingClientRect()))"
        )
        # Just inside the first line, and past the end of the last.
        left, right = left + 1, right + 20
        self.mouse(page, "mousePressed", left, top)
        self.mouse(page, "mouseMoved", right, bottom)
        self.mouse(page, "mouseReleased", right, bottom)
        return page.evaluate("getSelection().toString()")

    def triple_click(self, page, line):
        """The text the owner selects by a triple click on the code of the line `line`."""
        x, y = page.evaluate(
            f"(r => [r.left + 30, (r.top + r.bottom) / 2])($$('.drawings .src')[{line}].getBoundingClientRect())"
        )
        for count in [1, 2, 3]:
            self.mouse(page, "mousePressed", x, y, count)
            self.mouse(page, "mouseReleased", x, y, count)
        return page.evaluate("getSelection().toString()")

    def mouse(self, page, kind, x, y, count=1):
        page.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", buttons=1, clickCount=count)

    def test_a_triple_click_on_a_line_selects_its_code_alone(self):
        page = self.drawn("code\n  🤖 remind(after=3)\n  + ship(today)\n  if late:\n    stop()\n")

        selected = [self.triple_click(page, line).rstrip("\n") for line in range(4)]

        self.assertEqual(selected, ["remind(after=3)", "ship(today)", "if late:", "  stop()"])

    def test_a_selection_over_several_lines_is_their_code_alone(self):
        page = self.drawn("code\n  🤖 if late:\n    + remind(after=7)\n  ship(today)\n")

        self.assertEqual(self.drag(page, 0, 2), "if late:\n  remind(after=7)\nship(today)")

    # Each numbered line of code, its box not scrolled: where its number ends, measured on a copy of the line
    # whose number takes no more room than it needs; where its 🤖 and its sign are, if it has them; where its
    # code starts; and how wide a character is.
    GUTTERS = """(() => {
        var fit = document.createElement('style');
        fit.textContent = '.fit::before { width: auto !important; min-width: 0 !important }';
        document.head.append(fit);
        var lines = $$('.drawings [data-line]').map(line => {
            var copy = line.cloneNode(true), unit = document.createElement('span'), span = e => e && e.innerText.trim()
                && [e.getBoundingClientRect().left, e.getBoundingClientRect().right];
            copy.classList.add('fit');
            $$('.robot, .sign', copy).forEach(e => e.remove());
            unit.style.cssText = 'display: inline-block; width: 1ch';
            copy.append(unit);
            line.after(copy);
            var number = $('.src', copy).getBoundingClientRect().left, ch = unit.getBoundingClientRect().width;
            copy.remove();
            return {number: number, robot: span($('.robot', line)), sign: span($('.sign', line)),
                code: $('.src', line).getBoundingClientRect().left, ch: ch};
        });
        fit.remove();
        return lines;
    })()"""

    def gutters(self, text, section):
        return self.drawn(text, "--section", section, "Orders").evaluate(self.GUTTERS)

    def test_with_no_mark_and_no_diff_the_code_starts_right_after_the_number(self):
        first, *_ = self.gutters("code\n  total = price\n  if total > 100:\n    round(total)\n", "3")

        self.assertGreaterEqual(first["code"], first["number"])
        self.assertLessEqual(first["code"] - first["number"], 2 * first["ch"])

    def test_with_a_mark_or_a_diff_every_line_keeps_its_columns_and_starts_its_code_at_the_same_place(self):
        for text in [
            "code\n  if late:\n    - remind(after=3)\n    🤖 + remind(after=7)\n  ship(today)\n",
            "code\n  🤖 wait()\n  ship(today)\n",
            "code\n  wait()\n  + ship(today)\n",
        ]:
            with self.subTest(text=text):
                lines = self.gutters(text, "3")

                self.assertEqual(len({line["code"] for line in lines}), 1, lines)
                for line in lines:
                    shown = [line["number"]] + (line["robot"] or []) + (line["sign"] or []) + [line["code"]]
                    # Laid out to a fraction of a pixel.
                    for left, right in zip(shown, shown[1:]):
                        self.assertLessEqual(left, right + 0.1, line)

    def test_numbers_as_long_as_12_10_do_not_overlap_the_code(self):
        lines = self.gutters("code\n" + "".join(f"  step_{i}()\n" for i in range(1, 11)), "12")

        self.assertEqual(len(lines), 10)
        for line in lines:
            self.assertGreaterEqual(line["code"], line["number"])
        self.assertEqual(len({line["code"] for line in lines}), 1, lines)

    def test_scrolled_sideways_to_its_end_each_line_shows_its_number_mark_and_sign_at_the_left_over_its_colour(self):
        page = self.drawn(
            "code\n  - " + "remind(after=3) and " * 8 + "wait()\n  🤖 + " + "remind(after=7) and " * 8 + "stop()\n"
            "  ship(today)\n"
        )
        page.send("Emulation.setDeviceMetricsOverride", width=600, height=800, deviceScaleFactor=1, mobile=False)
        gutters = [[line["number"], line["code"]] for line in page.evaluate(self.GUTTERS)]

        # Each line, scrolled: what is seen along it from the box's left up to where its code started, its number
        # (the line itself), its 🤖 or sign, or its code; and its colours.
        scrolled, box, lines = page.evaluate(
            "(() => { var box = $('.code'), left = box.getBoundingClientRect().left, start = box.scrollLeft;"
            "  box.scrollLeft = box.scrollWidth;"
            # A colour, `rgb(...)` or mixed, `color(srgb ...)`, with its channels out of 255.
            "  var colour = (e, part) => { var c = getComputedStyle(e, part).backgroundColor;"
            "    return c.match(/[\\d.]+/g).map((n, i) => c.startsWith('color(') && i < 3 ? n * 255 : Number(n)); };"
            f"  return [box.scrollLeft - start, colour(box), $$('.drawings [data-line]').map((line, i) => {{"
            f"    var [number, code] = {gutters}[i], r = line.getBoundingClientRect(), y = (r.top + r.bottom) / 2,"
            "      robot = $('.robot', line), sign = $('.sign', line), hit = x => document.elementFromPoint(x, y),"
            "      onTop = e => { var b = e.getBoundingClientRect(); return hit((b.left + b.right) / 2) === e; };"
            "    return {number: number - left, seen: [...Array(Math.floor(code - left)).keys()].map(x => hit(left + x + .5))"
            "        .map(e => e === line ? 'number' : $('.src', line).contains(e) ? 'code' : 'mark'),"
            "      line: colour(line), gutter: colour(line, '::before'),"
            "      robot: robot && robot.innerText ? [onTop(robot), colour(robot)] : null,"
            "      sign: sign && sign.innerText ? [onTop(sign), colour(sign)] : null}; })]; })()"
        )

        self.assertGreater(scrolled, 0)
        for line in lines:
            self.assertNotIn("code", line["seen"])
            self.assertEqual(set(line["seen"][: int(line["number"])]), {"number"})
        removed, added, _ = lines
        self.assertEqual([removed["sign"][0], added["robot"][0], added["sign"][0]], [True, True, True])
        for line in lines:
            # What the owner sees under the line: its colour over the box's.
            alpha = line["line"][3] if len(line["line"]) > 3 else 1
            seen = [round(c * alpha + b * (1 - alpha)) for c, b in zip(line["line"][:3], box[:3])]
            for part in [line["gutter"]] + [line[name][1] for name in ["robot", "sign"] if line[name]]:
                self.assertEqual(len(part), 3, part)
                for got, want in zip(part, seen):
                    self.assertAlmostEqual(got, want, delta=2)


class LineNumbersTest(SketchCase):
    """Lines numbered <section>.<line>, so that the owner can answer "4.3 no"."""

    SECTION = textwrap.dedent("""\
        === Before
        code
          total = price
          round(total)
        === After
        code

          total = price - discount

          round(total)
        ===
        table
          Client | Amount
          Durand | 1 €
          Martin | 2 €
        ===
        terminal
          > Rebuild
          Done
            in 2s
        """)

    def test_count_across_the_drawings_of_a_section(self):
        result = self.draw(self.SECTION, "--section", "4", "Discount")
        self.assertEqual(result.returncode, 0, result.stderr)
        page = self.open(result.stdout.strip())

        lines = page.evaluate(
            "$$('.drawings [data-line]').map(e => [getComputedStyle(e, '::before').content.replaceAll('\"', ''),"
            "  e.innerText.split('\\n')[0]])"
        )

        self.assertEqual(
            lines,
            [
                ["4.1", "total = price"],
                ["4.2", "round(total)"],
                ["4.3", "total = price - discount"],
                ["4.4", "round(total)"],
                ["4.5", "Durand"],
                ["4.6", "Martin"],
                ["4.7", "> Rebuild"],
                ["4.8", "Done"],
                ["4.9", "in 2s"],
            ],
        )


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

    def test_is_drawn_and_its_script_works(self):
        page = self.drawn(self.STEPS)
        self.assertIn("3 chairs left", self.in_frame(page, "document.body.innerText"))

        self.in_frame(page, "document.querySelector('a').click()")

        self.assertIn("2 chairs left", self.in_frame(page, "document.body.innerText"))

    def test_its_styles_do_not_change_the_other_drawings(self):
        looks = (
            "$$('svg[id^=drawing] p').map(e => { var s = getComputedStyle(e);"
            "  return [s.display, s.color, s.fontSize]; })"
        )
        alone = self.drawn(FLOW).evaluate(looks)
        self.assertTrue(alone)

        page = self.drawn(f"===\n{FLOW}===\n{self.STEPS}")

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


class MockupTest(SketchCase):
    """A mockup written by hand, in three levels: decided as drawn, `filler` and `open`."""

    MOCKUP = textwrap.dedent("""\
        html
          <style> .card { background: rgb(37, 99, 235); color: rgb(250, 204, 21) } </style>
          <h3 id="decided" style="color: rgb(219, 39, 119)">Your order</h3>
          <div id="filler" class="card filler" style="padding: 12px">Lorem ipsum
            <button style="background: rgb(22, 163, 74); color: rgb(255, 0, 0)">Buy</button></div>
          <p><button id="open" class="card open">Pay later</button></p>
        """)

    # From a picture of the page: the colours seen in each element of the drawing named, the most seen first.
    COLOURS_IN = """(async (picture, ids) => {
        var image = new Image();
        image.src = 'data:image/png;base64,' + picture;
        await image.decode();
        var canvas = document.createElement('canvas'), pen = canvas.getContext('2d');
        [canvas.width, canvas.height] = [image.width, image.height];
        pen.drawImage(image, 0, 0);
        var frame = $('iframe').getBoundingClientRect();
        return ids.map(id => {
            var r = $('iframe').contentDocument.getElementById(id).getBoundingClientRect(), seen = {};
            var pixels = pen.getImageData(frame.x + r.x, frame.y + r.y, r.width, r.height).data;
            for (var i = 0; i < pixels.length; i += 4) {
                var colour = pixels.slice(i, i + 3).join();
                seen[colour] = (seen[colour] || 0) + 1;
            }
            return Object.keys(seen).sort((a, b) => seen[b] - seen[a]).map(c => c.split(',').map(Number));
        });
    })"""

    def colours(self, page, *ids):
        """The colours the owner sees in each element of the drawing named by `ids`."""
        picture = page.send("Page.captureScreenshot")["data"]
        return page.evaluate(f"{self.COLOURS_IN}({picture!r}, {list(ids)!r})")

    def test_a_filler_is_grey_with_a_dashed_outline_and_what_is_decided_is_as_drawn(self):
        page = self.drawn(self.MOCKUP)

        filler, decided = self.colours(page, "filler", "decided")

        self.assertEqual(
            self.in_frame(page, "getComputedStyle(document.getElementById('filler')).outlineStyle"), "dashed"
        )
        self.assertGreater(len(filler), 1)
        for colour in filler:
            self.assertLessEqual(max(colour) - min(colour), 4, colour)
        self.assertIn([219, 39, 119], decided)

    def test_what_is_open_shows_the_question_mark_in_the_colour_of_a_hole_in_code(self):
        page = self.drawn(f"===\n{self.MOCKUP}===\ncode\n  wait = [❓ 3 · 7 days]\n")

        marker, outline, background = self.in_frame(
            page,
            "(() => { var open = document.getElementById('open');"
            "  return [getComputedStyle(open, '::before').content,"
            "    [getComputedStyle(open).outlineStyle, getComputedStyle(open).outlineColor],"
            "    getComputedStyle(open).backgroundColor]; })()",
        )
        hole = page.evaluate("(s => [s.borderStyle, s.borderColor, s.backgroundColor])(getComputedStyle($('.hole')))")

        self.assertIn("❓", marker)
        self.assertEqual(outline, hole[:2])
        self.assertEqual(background, hole[2])

    @staticmethod
    def light(rgb):
        """The relative luminance of a colour, plus the flare of the contrast ratio."""
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb)]
        return sum(c * w for c, w in zip(linear, [0.2126, 0.7152, 0.0722])) + 0.05

    def test_filler_and_what_is_open_read_in_both_themes(self):
        page = self.drawn(self.MOCKUP)
        behind = {}
        for theme in ["light", "dark"]:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
            self.in_frame(
                page,
                "new Promise(resolve => setInterval(() => {"
                f"  if (matchMedia('(prefers-color-scheme: {theme})').matches) resolve(); }}, 50))",
            )
            texts = self.in_frame(
                page,
                "['filler', 'open'].map(id => getComputedStyle(document.getElementById(id)).color"
                "  .match(/\\d+/g).map(Number))",
            )
            # The colour seen most in each is the one behind its words.
            behind[theme] = [colours[0] for colours in self.colours(page, "filler", "open")]
            for name, text, back in zip(["filler", "open"], texts, behind[theme]):
                with self.subTest(theme=theme, name=name):
                    a, b = self.light(text), self.light(back)
                    self.assertGreater(max(a, b) / min(a, b), 4.5)
        self.assertNotEqual(behind["light"], behind["dark"])

    def test_the_levels_do_not_reach_the_other_drawings(self):
        flow = "flowchart LR\n  A[Kept]:::filler --> B[Paid]:::open\n"
        looks = (
            "$$('.drawings svg *').map(e => { var s = getComputedStyle(e);"
            "  return [s.color, s.fill, s.filter, s.outlineStyle, getComputedStyle(e, '::before').content]; })"
        )
        alone = self.drawn(flow)
        self.assertEqual(alone.evaluate("$$('.drawings svg .filler, .drawings svg .open').length"), 2)

        page = self.drawn(f"===\n{flow}===\n{self.MOCKUP}")

        self.assertEqual(page.evaluate(looks), alone.evaluate(looks))
        self.assertEqual(self.dashed(page), [])


class SideBySideTest(SketchCase):
    """The drawings of a section, side by side while each has room for a line of code, as sections."""

    THREE = "".join(f"=== {name}\ncode\n  + total = price - discount  # {name}\n" for name in ["a", "b", "c"])

    def figures(self, page, width):
        """Where each drawing is, in a window `width` wide."""
        page.send("Emulation.setDeviceMetricsOverride", width=width, height=800, deviceScaleFactor=1, mobile=False)
        return page.evaluate(
            "$$('figure').map(f => { var r = f.getBoundingClientRect();"
            "  return {text: f.innerText, left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width}; })"
        )

    def test_drawings_given_together_are_side_by_side_under_their_captions(self):
        page = self.drawn(
            "=== Before tax\nflowchart LR\n  A[100] --> B[90]\n"
            "=== After tax\nflowchart LR\n  A[120] --> B[108]\n"
        )

        before, after = self.figures(page, 1600)

        self.assertIn("Before tax", before["text"])
        self.assertIn("90", before["text"])
        self.assertIn("After tax", after["text"])
        self.assertIn("108", after["text"])
        self.assertEqual(before["top"], after["top"])
        self.assertLess(before["right"], after["left"])

    def test_drawings_with_no_room_for_a_line_of_code_beside_each_other_each_have_a_row(self):
        # Section 2 beside section 1, under the same heading: half the window, as the owner saw it.
        self.draw(STORY, "--story")
        self.draw(FLOW, "--section", "1", "Discount")
        page = self.open(self.draw(self.THREE, "--section", "2", "Rounding").stdout.strip())

        _, *three = self.figures(page, 1600)

        for upper, lower in zip(three, three[1:]):
            self.assertGreaterEqual(lower["top"], upper["bottom"])
        for figure in three:
            self.assertGreaterEqual(figure["width"], 34 * 16)

    def test_two_drawings_that_have_room_sit_side_by_side_and_the_third_goes_below(self):
        page = self.drawn(self.THREE)

        first, second, third = self.figures(page, 1600)

        self.assertEqual(first["top"], second["top"])
        self.assertLess(first["right"], second["left"])
        self.assertGreaterEqual(third["top"], first["bottom"])
        for figure in first, second:
            self.assertGreaterEqual(figure["width"], 34 * 16)


class RolesTest(SketchCase):
    """A drawing says what it is, in brackets at the head of its caption: what exists today, an option, or what
    the AI proposes. Its role shows as a badge at its top left, and by its border."""

    # What the owner sees of each drawing: its badge, its caption, and the colour of its border.
    SEEN = """$$('figure').map(f => ({
        badge: $('.role', f)?.innerText ?? null,
        caption: $('figcaption', f)?.innerText ?? null,
        border: getComputedStyle(f).borderTopColor,
    }))"""

    def seen(self, page):
        return page.evaluate(self.SEEN)

    def colour(self, page, expression):
        """The colour `expression`, a CSS colour, is on the page, as getComputedStyle says it."""
        return page.evaluate(
            f"(e => (document.body.append(e), e.style.color = {expression!r}, getComputedStyle(e).color))"
            "(document.createElement('i'))"
        )

    @staticmethod
    def rgb(page, colour):
        """The red, green and blue of `colour`, a computed colour in any notation, as a pixel painted with it."""
        return page.evaluate(
            f"(c => (c.fillStyle = {colour!r}, c.fillRect(0, 0, 1, 1), [...c.getImageData(0, 0, 1, 1).data.slice(0, 3)]))"
            "(Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d'))"
        )

    @staticmethod
    def contrast(a, b):
        """The contrast ratio of two colours, each its red, green and blue."""
        light = MockupTest.light
        return max(light(a), light(b)) / min(light(a), light(b))

    def test_today_shows_its_badge_at_the_top_left_and_a_grey_border(self):
        page = self.drawn(f"=== [today] By mail\n{FLOW}=== By card\n{FLOW}")

        today, settled = self.seen(page)
        self.assertEqual(today["badge"], "today")
        self.assertEqual(today["caption"], "By mail")
        self.assertTopLeft(page)
        # Nothing covers it, the title of its section neither.
        self.assertTrue(
            page.evaluate(
                "(r => document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 4).matches('.role'))"
                "($('figure .role').getBoundingClientRect())"
            )
        )
        self.assertNotEqual(today["border"], settled["border"])

    # Code with a word of each kind: a keyword, a number, a string, a call, plain text and a comment.
    WORDS_OF_EACH_KIND = 'code\n  if total > 100:  # a big order\n    name = "Durand"\n    ship(order)\n'

    # From a picture of the page: for each drawing, the colours seen in the box of its caption, then in that of each
    # of `words` in its code (the first piece of text holding it as a whole word, null if none does), the most seen
    # first.
    COLOURS_IN = """(async (picture, words) => {
        var image = new Image();
        image.src = 'data:image/png;base64,' + picture;
        await image.decode();
        var canvas = document.createElement('canvas'), pen = canvas.getContext('2d');
        [canvas.width, canvas.height] = [image.width, image.height];
        pen.drawImage(image, 0, 0);
        var scale = image.width / innerWidth;
        var colours = r => {
            var pixels = pen.getImageData(r.x * scale, r.y * scale, r.width * scale, r.height * scale).data, seen = {};
            for (var i = 0; i < pixels.length; i += 4) {
                var colour = pixels.slice(i, i + 3).join();
                seen[colour] = (seen[colour] || 0) + 1;
            }
            return Object.keys(seen).sort((a, b) => seen[b] - seen[a]).map(c => c.split(',').map(Number));
        };
        var box = (f, w) => {
            var walk = document.createTreeWalker(f, NodeFilter.SHOW_TEXT), node, found;
            var whole = new RegExp('(?<![\\\\p{L}\\\\p{M}\\\\p{N}_])' + w.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&')
                + '(?![\\\\p{L}\\\\p{M}\\\\p{N}_])', 'u');
            while ((node = walk.nextNode()))
                if (node.parentElement.closest('.src') && (found = whole.exec(node.data))) {
                    var range = document.createRange();
                    range.setStart(node, found.index);
                    range.setEnd(node, found.index + w.length);
                    return range.getBoundingClientRect();
                }
        };
        return $$('figure').map(f => [$('figcaption', f).getBoundingClientRect(), ...words.map(w => box(f, w))]
            .map(r => r ? colours(r) : null));
    })"""

    def ink(self, page, words):
        """For each drawing of `page`, as the owner sees them, the ink of its caption then of each of `words` in its
        code, each with what is behind it: the colour most seen in its box, and the one seen there that stands out
        the most from it."""
        picture = page.send("Page.captureScreenshot")["data"]
        drawings = page.evaluate(f"{self.COLOURS_IN}({picture!r}, {words!r})")
        for boxes in drawings:
            self.assertNotIn(None, boxes, f"not all of {words} are in the code")
        return [
            [(max(colours, key=lambda colour: self.contrast(colour, colours[0])), colours[0]) for colours in boxes]
            for boxes in drawings
        ]

    def test_today_code_keeps_the_colours_of_a_drawing_with_no_role_and_reads_in_both_themes(self):
        page = self.drawn(f"=== [today] By mail\n{self.WORDS_OF_EACH_KIND}=== By card\n{self.WORDS_OF_EACH_KIND}")
        page.send("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=2, mobile=False)
        coloured = ["if", "100", '"Durand"', "ship"]
        plain = ["total", "# a big order"]

        for theme in ["light", "dark"]:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
            page.evaluate(
                "new Promise(resolve => setInterval(() => {"
                f"  if (matchMedia('(prefers-color-scheme: {theme})').matches) resolve(); }}, 50))"
            )
            (caption, *today), (_, *settled) = self.ink(page, coloured + plain)
            for word, (ink, _), (settled_ink, _) in zip(coloured, today, settled):
                with self.subTest(theme=theme, word=word):
                    hue, saturation, _ = colorsys.rgb_to_hsv(*(c / 255 for c in ink))
                    settled_hue, settled_saturation, _ = colorsys.rgb_to_hsv(*(c / 255 for c in settled_ink))
                    self.assertLess(min(abs(hue - settled_hue), 1 - abs(hue - settled_hue)), 0.03, (ink, settled_ink))
                    self.assertGreater(saturation, 0.8 * settled_saturation, (ink, settled_ink))
            # The caption, muted, the plain text and the comments: each as readable as with no role.
            for words, (ink, behind) in zip(["caption", *plain], [caption, *today[len(coloured):]]):
                with self.subTest(theme=theme, words=words):
                    self.assertGreaterEqual(self.contrast(ink, behind), 4.5, (ink, behind))
            self.assertEqual(
                page.evaluate("getComputedStyle($('figure figcaption')).color"), self.colour(page, "var(--muted)")
            )

    def assertTopLeft(self, page):
        """Each badge is at the top left of its drawing."""
        for badge, figure in page.evaluate(
            "$$('figure .role').map(b => [b, b.closest('figure')].map(e => e.getBoundingClientRect().toJSON()))"
        ):
            self.assertLess(abs(badge["left"] - figure["left"] - 20), 20)
            self.assertLess(abs(badge["top"] - figure["top"]), 20)

    def test_options_show_their_letter_with_the_neutral_border_of_a_settled_drawing(self):
        page = self.drawn(f"=== [A] By mail\n{FLOW}=== [B] By card\n{FLOW}=== Settled\n{FLOW}")

        a, b, settled = self.seen(page)
        self.assertEqual([a["badge"], b["badge"], settled["badge"]], ["A", "B", None])
        self.assertTopLeft(page)
        self.assertEqual(a["border"], settled["border"])
        self.assertEqual(b["border"], settled["border"])

    def test_a_proposal_shows_its_badge_and_an_orange_border(self):
        page = self.drawn(f"=== [proposal B] By card\n{FLOW}=== [proposal] Weekly\n{FLOW}")

        option, alone = self.seen(page)
        self.assertEqual([option["badge"], alone["badge"]], ["proposal · B", "proposal"])
        self.assertEqual([option["caption"], alone["caption"]], ["By card", "Weekly"])
        orange = self.colour(page, "var(--c2)")
        self.assertEqual([option["border"], alone["border"]], [orange, orange])

    def test_a_drawing_with_no_role_shows_no_badge_and_keeps_its_border(self):
        plain = self.seen(self.drawn(FLOW))

        page = self.drawn(f"=== [A]\n{FLOW}=== By card\n{FLOW}")

        role_only, settled = self.seen(page)
        self.assertEqual(settled, {**plain[0], "caption": "By card"})
        # A role with no caption: the badge alone.
        self.assertEqual(role_only["badge"], "A")
        self.assertIn(role_only["caption"], [None, ""])

    def test_brackets_further_in_a_caption_are_part_of_it(self):
        page = self.drawn(f"=== Price [old]\n{FLOW}")

        (drawing,) = self.seen(page)
        self.assertEqual(drawing["badge"], None)
        self.assertEqual(drawing["caption"], "Price [old]")

    def test_an_unknown_role_is_refused_with_the_roles_there_are(self):
        result = self.refused(f"=== [maybe] By card\n{FLOW}", '"[maybe]"')

        for role in ["[today]", "[A]", "[proposal]", "[proposal B]"]:
            self.assertIn(role, result.stderr)

    def test_a_role_is_today_a_capital_letter_or_proposal(self):
        for role in ["a", "Today", "AB", "proposal b", "proposal today", ""]:
            with self.subTest(role=role):
                self.refused(f"=== [{role}] By card\n{FLOW}", f'"[{role}]"')

    ROLES = f"=== [today] By mail\n{FLOW}=== [A] By card\n{FLOW}=== [proposal B] By phone\n{FLOW}"

    def test_badges_and_borders_read_in_both_themes(self):
        page = self.drawn(self.ROLES)
        seen = {}
        for theme in ["light", "dark"]:
            page.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
            page.evaluate(
                "new Promise(resolve => setInterval(() => {"
                f"  if (matchMedia('(prefers-color-scheme: {theme})').matches) resolve(); }}, 50))"
            )
            behind = self.rgb(page, self.colour(page, "var(--card)"))
            looks = page.evaluate(
                "$$('figure .role').map(b => { var s = getComputedStyle(b), f = getComputedStyle(b.closest('figure'));"
                "  return [s.color, s.backgroundColor, f.borderTopColor]; })"
            )
            seen[theme] = looks
            for badge, (words, back, border) in zip(["today", "A", "proposal · B"], looks):
                with self.subTest(theme=theme, badge=badge):
                    self.assertGreater(self.contrast(self.rgb(page, words), self.rgb(page, back)), 4.5)
                    self.assertGreater(self.contrast(self.rgb(page, border), behind), 1.4)
        self.assertNotEqual(seen["light"], seen["dark"])

    def test_the_changed_word_stays_at_the_top_right_of_a_section_with_roles(self):
        self.sketch("round", str(self.folder))
        self.draw(FLOW)
        self.sketch("round", str(self.folder))

        self.assert_changed_at_the_top_right(self.drawn(self.ROLES), "Orders")

    def test_the_roles_of_the_help_are_drawn_with_their_badges(self):
        help = self.sketch("--help").stdout
        lines = re.findall(r"^ +(=== \[.*)$", help, re.M)

        page = self.drawn("".join(f"{line}\n{FLOW}" for line in lines))

        self.assertEqual(
            [drawing["badge"] for drawing in self.seen(page)], ["today", "A", "proposal · B"]
        )


class PlaceTest(SketchCase):
    def test_a_drawing_given_again_takes_the_place_of_the_first(self):
        self.draw("mindmap\n  Prices\n", "--section", "2", "Report")
        self.draw("mindmap\n  Draft\n", "--section", "1", "Orders")
        result = self.draw("mindmap\n  Dates\n", "--section", "2", "Report on time")

        words = self.labels(self.open(result.stdout.strip())).split()
        self.assertEqual(words, ["1", "Orders", "Draft", "2", "Report", "on", "time", "Dates"])


STORY = """\
## Money
1 Discount before tax
2 🤖 Rounded to the cent
## Delivery
3 Shipped from Lyon
"""
TALL = "flowchart TB\n  A --> B --> C --> D --> E --> F --> G --> H --> I --> J\n"
# The section whose words hold a name, on the page.
SECTION = "(name => $$('section').find(s => s.innerText.includes(name)))"


class StoryTest(SketchCase):
    """The story at the top of the page: a line per decision, under its headings, above the sections."""

    def story(self, page):
        return page.evaluate("$('.story').innerText").splitlines()

    def links(self, page):
        """The story lines that take the owner to a section."""
        return page.evaluate("$$('.story a').map(a => a.innerText)")

    def titles(self, page):
        """The headings and section titles below the story, from top to bottom."""
        return page.evaluate("$$('h2, h3').filter(h => !h.closest('.story')).map(h => h.innerText)")

    def test_shows_its_headings_and_lines_above_the_sections(self):
        self.draw(ORDERS, "--section", "1", "Discount")
        result = self.draw(STORY, "--story")

        self.assertEqual(result.returncode, 0, result.stderr)
        page = self.open(result.stdout.strip())
        self.assertEqual(
            self.story(page),
            ["Money", "1 Discount before tax", "2 🤖 Rounded to the cent", "Delivery", "3 Shipped from Lyon"],
        )
        self.assertLess(
            page.evaluate("$('.story').getBoundingClientRect().bottom"),
            page.evaluate("$('section').getBoundingClientRect().top"),
        )

    def test_a_line_takes_the_owner_to_the_section_of_its_number_right_under_its_stuck_heading(self):
        for number, title in enumerate(["Discount", "Rounding", "Lyon"], 1):
            self.draw(TALL, "--section", str(number), title)
        page = self.open(self.draw(STORY, "--story").stdout.strip())

        page.evaluate("$$('.story a').find(a => a.innerText.startsWith('2 ')).click()")

        self.assertGreater(page.evaluate("scrollY"), 0)
        self.assertAlmostEqual(
            page.evaluate("$(location.hash).getBoundingClientRect().top"),
            page.evaluate("$('.heading > h2').getBoundingClientRect().bottom"),
            delta=2,
        )
        self.assertEqual(page.evaluate("$(location.hash + ' h3').innerText"), "2 Rounding")

    def test_sections_follow_in_number_order_under_the_heading_of_their_line(self):
        self.draw("## Delivery\n3 Shipped from Lyon\n## Money\n2 Rounded to the cent\n1 Discount before tax\n", "--story")
        for number, title in [(3, "Lyon"), (1, "Discount"), (2, "Rounding")]:
            result = self.draw(FLOW, "--section", str(number), title)

        page = self.open(result.stdout.strip())
        self.assertEqual(self.titles(page), ["Delivery", "3 Lyon", "Money", "1 Discount", "2 Rounding"])

    def test_a_section_named_under_two_headings_sits_under_the_heading_of_its_first_line(self):
        self.draw("## Delivery\n3 Shipped from Lyon\n2 Rounded to the cent\n## Money\n2 Rounded down\n1 Discount\n", "--story")
        for number, title in [(3, "Lyon"), (1, "Discount"), (2, "Rounding")]:
            result = self.draw(FLOW, "--section", str(number), title)

        page = self.open(result.stdout.strip())
        self.assertEqual(self.titles(page), ["Delivery", "2 Rounding", "3 Lyon", "Money", "1 Discount"])

    def test_a_line_with_no_section_and_a_section_with_no_line_are_both_shown(self):
        self.draw(FLOW, "--section", "5", "Late fees")
        self.draw(FLOW, "--section", "1", "Discount")
        result = self.draw(STORY, "--story")

        self.assertEqual(result.returncode, 0, result.stderr)
        page = self.open(result.stdout.strip())
        self.assertIn("3 Shipped from Lyon", self.story(page))
        self.assertEqual(self.links(page), ["1 Discount before tax"])
        self.assertEqual(self.titles(page), ["Money", "1 Discount", "5 Late fees"])

    def test_a_line_with_a_dash_shows_no_number_and_takes_the_owner_nowhere(self):
        self.draw(FLOW, "--section", "1", "Discount")
        story = "## Scope\n- Orders only, not quotes\n- 🤖 Called a basket\n1 Discount before tax\n"
        page = self.open(self.draw(story, "--story").stdout.strip())

        self.assertEqual(self.story(page), ["Scope", "Orders only, not quotes", "🤖 Called a basket", "1 Discount before tax"])
        self.assertEqual(self.links(page), ["1 Discount before tax"])
        self.assertEqual(self.titles(page), ["Scope", "1 Discount"])

    def test_a_section_with_no_line_goes_last_when_only_dashed_lines_are_under_no_heading(self):
        self.draw(FLOW, "--section", "5", "Late fees")
        self.draw(FLOW, "--section", "1", "Discount")
        page = self.open(self.draw("- Orders only\n## Money\n1 Discount before tax\n", "--story").stdout.strip())

        self.assertEqual(self.titles(page), ["Money", "1 Discount", "5 Late fees"])

    def test_a_story_drawn_again_replaces_the_one_shown(self):
        page = self.open(self.draw(STORY, "--story").stdout.strip())

        self.draw("1 Discount after tax\n", "--story")

        self.shows(page, "Discount after tax")
        self.assertEqual(self.story(page), ["1 Discount after tax"])

    def test_a_line_that_is_neither_a_heading_nor_a_decision_is_an_error(self):
        for line in ["Discount before tax", "#Money", "1.2 Rounded", "0 Nothing", "-", "-Rounded"]:
            with self.subTest(line):
                self.refused(f"## Money\n1 Discount\n{line}\n", f'"{line}"', "--story")

    def test_two_lines_of_one_number_both_take_the_owner_to_its_section_drawn_once(self):
        self.draw(TALL, "--section", "1", "Discount")
        self.draw(TALL, "--section", "5", "Rounding")
        page = self.open(self.draw("1 Discount before tax\n5 Rounded to the cent\n5 🤖 Rounded down\n", "--story").stdout.strip())

        self.assertEqual(self.story(page), ["1 Discount before tax", "5 Rounded to the cent", "5 🤖 Rounded down"])
        for line in ["5 Rounded to the cent", "5 🤖 Rounded down"]:
            with self.subTest(line):
                page.evaluate("scrollTo(0, 0)")
                page.evaluate(f"$$('.story a').find(a => a.innerText == {line!r}).click()")
                self.assertEqual(page.evaluate("$(location.hash + ' h3').innerText"), "5 Rounding")
        self.assertEqual(page.evaluate("$$('section h3').map(h => h.innerText)"), ["1 Discount", "5 Rounding"])

    def test_a_heading_given_twice_is_an_error(self):
        self.refused("## Money\n1 Discount\n## Delivery\n3 Lyon\n## Money\n2 Rounded\n", "Money twice", "--story")

    def test_no_story_is_an_error(self):
        self.refused("\n  \n", "no story", "--story")


class SectionsSideBySideTest(SketchCase):
    """The sections under one heading, in windows of several widths."""

    def setUp(self):
        super().setUp()
        self.draw(STORY, "--story")
        for number, title in enumerate(["Discount", "Rounding", "Lyon"], 1):
            result = self.draw(FLOW, "--section", str(number), title)
        self.page = self.open(result.stdout.strip())

    def boxes(self, width):
        self.page.send(
            "Emulation.setDeviceMetricsOverride", width=width, height=800, deviceScaleFactor=1, mobile=False
        )
        return self.page.evaluate(
            "$$('section').map(s => { var r = s.getBoundingClientRect();"
            "  return {left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width}; })"
        )

    def test_sit_side_by_side_in_a_wide_window_each_at_least_34em_wide(self):
        discount, rounding, lyon = self.boxes(1600)

        self.assertEqual(discount["top"], rounding["top"])
        self.assertLess(discount["right"], rounding["left"])
        for box in discount, rounding:
            self.assertGreaterEqual(box["width"], 34 * 16)
        # Lyon is under another heading.
        self.assertGreater(lyon["top"], rounding["bottom"])

    def test_stack_in_a_window_narrower_than_two_of_them(self):
        discount, rounding, _ = self.boxes(1000)

        self.assertGreaterEqual(rounding["top"], discount["bottom"])
        self.assertAlmostEqual(discount["left"], rounding["left"], delta=1)


class RetiredTest(SketchCase):
    """A section removed takes its number with it: no other decision may have it."""

    def setUp(self):
        super().setUp()
        self.draw(ORDERS)
        self.draw(FLOW, "--section", "2", "Report")
        self.sketch("remove", str(self.folder), "--section", "2")

    def test_a_section_under_a_retired_number_is_an_error_and_the_page_stays(self):
        result = self.draw(FLOW, "--section", "2", "Prices")

        self.assertEqual(result.returncode, 1)
        self.assertIn("2 is retired", result.stderr)
        words = self.labels(self.open(self.folder / "sketch.html"))
        self.assertIn("Durand", words)
        self.assertNotIn("Prices", words)

    def test_a_story_line_under_a_retired_number_is_an_error(self):
        result = self.draw("1 Orders by mail\n2 Prices weekly\n", "--story")

        self.assertEqual(result.returncode, 1)
        self.assertIn("2 is retired", result.stderr)
        self.assertNotIn("Prices", self.labels(self.open(self.folder / "sketch.html")))

    def test_a_section_number_is_a_number(self):
        result = self.draw(FLOW, "--section", "two", "Prices")

        self.assertEqual(result.returncode, 1)
        self.assertIn('"two"', result.stderr)


class OpenPageTest(SketchCase):
    """What happens on a page the owner already has open."""

    def test_what_is_on_screen_stays_when_a_section_partly_on_screen_above_is_redrawn(self):
        page = self.three_tall_sections()
        # The owner reads the top of Report, with the end of Orders above it.
        self.scroll_to(page, "Report", 150)

        self.draw(f"{TALL}  J --> K --> L --> Taller\n", "--section", "1", "Orders")
        self.shows(page, "Taller")

        self.assertAlmostEqual(self.top(page, "Report"), 150, delta=2)

    def test_what_is_on_screen_stays_when_a_section_under_a_heading_on_screen_is_redrawn(self):
        self.draw("## Shop\n1 Orders by mail\n2 Report weekly\n3 Prices in euros\n", "--story")
        self.draw(FLOW, "--section", "1", "Orders")
        self.draw(FLOW, "--section", "2", "Report")
        # Below, a page long enough to scroll.
        page = self.open(self.draw(TALL, "--section", "3", "Prices").stdout.strip())
        page.send("Emulation.setDeviceMetricsOverride", width=1000, height=800, deviceScaleFactor=1, mobile=False)
        # The owner reads Report, with the heading and Orders above it on screen.
        page.evaluate("scrollTo(0, $('.heading > h2').getBoundingClientRect().top + scrollY - 10)")
        report = self.top(page, "Report")

        self.draw(f"{TALL}  J --> Taller\n", "--section", "1", "Orders")
        self.shows(page, "Taller")

        self.assertAlmostEqual(self.top(page, "Report"), report, delta=2)

    def test_what_is_on_screen_stays_when_a_section_beside_another_is_redrawn(self):
        self.draw("## Shop\n1 Orders\n2 Report\n3 Prices\n4 Stock\n## Later\n5 Returns\n", "--story")
        for number, title in enumerate(["Orders", "Report", "Prices", "Stock"], 1):
            self.draw(FLOW, "--section", str(number), title)
        # Below, a page long enough to scroll.
        page = self.open(self.draw(TALL, "--section", "5", "Returns").stdout.strip())
        page.send("Emulation.setDeviceMetricsOverride", width=1600, height=800, deviceScaleFactor=1, mobile=False)
        # Orders and Report side by side, on screen above Prices and Stock, which the owner reads.
        self.scroll_to(page, "Stock", 300)

        self.draw(f"{TALL}  J --> Taller\n", "--section", "2", "Report")
        self.shows(page, "Taller")

        self.assertAlmostEqual(self.top(page, "Stock"), 300, delta=2)

    def test_shows_a_new_drawing_by_itself(self):
        page = self.drawn(FLOW)

        self.draw("mindmap\n  Tomorrow\n", "--section", "2", "Report")

        self.shows(page, "Tomorrow")
        self.assertIn("Kept", self.labels(page))

    def test_a_drawing_given_again_replaces_the_one_shown(self):
        page = self.drawn(FLOW)

        self.draw("mindmap\n  Tomorrow\n")

        self.shows(page, "Tomorrow")
        self.assertNotIn("Kept", self.labels(page))

    def test_keeps_the_place_the_owner_scrolled_to(self):
        page = self.three_tall_sections()
        # The owner reads Report, the section above off the window.
        page.evaluate("scrollTo(0, document.querySelectorAll('section')[1].offsetTop + 50)")
        self.assertAlmostEqual(self.top(page, "Report"), -50, delta=2)

        self.draw(f"{TALL}  J --> K --> L --> Taller\n", "--section", "1", "Orders")
        self.shows(page, "Taller")
        self.assertAlmostEqual(self.top(page, "Report"), -50, delta=2)

        self.draw(f"{TALL}  J --> Last\n", "--section", "2", "Report")
        self.shows(page, "Last")
        self.assertAlmostEqual(self.top(page, "Report"), -50, delta=2)

    def test_keeps_the_place_in_a_drawing_written_by_hand(self):
        tall = "html\n  <p style='height: 2000px'>Kept</p>\n"
        page = self.drawn(tall)
        page.evaluate("scrollTo(0, 1000)")

        self.draw(f"=== Last\n{tall}")
        self.shows(page, "Last")
        page.evaluate("$('iframe').checked")

        self.assertAlmostEqual(page.evaluate("scrollY"), 1000, delta=60)


class StickyTest(SketchCase):
    """The heading and the title of the section the owner reads, stuck at the top of the window as they scroll."""

    STORY = "## Estimation\n1 Server cost\n2 Rounding\n3 History\n## Delivery\n4 Shipped from Lyon\n"
    # What sticks at the top of the window, from the top down, seen at `x`: the words of each piece, where it is,
    # and whether the owner sees through it.
    PILE = """(x => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => {
        var pile = [], y = 0;
        for (;;) {
            var e = document.elementFromPoint(x, y + 1);
            while (e && getComputedStyle(e).position !== 'sticky') e = e.parentElement;
            var box = e && e.getBoundingClientRect();
            if (!e || box.bottom <= y) return resolve(pile);
            var [, , , alpha = 1] = getComputedStyle(e).backgroundColor.match(/[\\d.]+/g).map(Number);
            pile.push({words: e.innerText.replace(/\\s+/g, ' ').trim(), top: box.top, bottom: box.bottom, opaque: alpha == 1});
            y = box.bottom;
        }
    }))))"""

    def setUp(self):
        super().setUp()
        self.draw(self.STORY, "--story")
        self.draw(TALL, "--section", "1", "Server cost", "--asking", "Q4")
        for number, title in [(2, "Rounding"), (3, "History"), (4, "Shipped from Lyon")]:
            result = self.draw(TALL, "--section", str(number), title)
        self.page = self.open(result.stdout.strip())
        self.width(1000)

    def width(self, width):
        """Makes the window `width` pixels wide."""
        self.page.send(
            "Emulation.setDeviceMetricsOverride", width=width, height=800, deviceScaleFactor=1, mobile=False
        )

    def pile(self, x=500):
        """What sticks at the top of the window at `x`, from the top down."""
        return self.page.evaluate(f"{self.PILE}({x})")

    def words(self, x=500):
        """The words of each piece of what sticks at the top of the window at `x`, from the top down."""
        return [piece["words"] for piece in self.pile(x)]

    def test_scrolled_into_a_section_its_heading_and_its_title_are_piled_at_the_top(self):
        self.scroll_to(self.page, "Server cost", -100)

        heading, title = self.pile()
        self.assertEqual([heading["words"], title["words"]], ["Estimation", "1 Server cost Q4"])
        self.assertEqual(heading["top"], 0)
        self.assertAlmostEqual(title["top"], heading["bottom"], delta=1)

    def test_the_title_of_the_next_section_under_the_same_heading_takes_the_place_of_the_last(self):
        self.scroll_to(self.page, "History", -100)

        self.assertEqual(self.words(), ["Estimation", "3 History"])

    def test_the_next_heading_takes_the_place_of_the_last(self):
        self.scroll_to(self.page, "Shipped from Lyon", -100)

        self.assertEqual(self.words(), ["Delivery", "4 Shipped from Lyon"])

    def test_the_title_of_a_section_under_no_heading_sticks_at_the_very_top(self):
        self.draw(TALL, "--section", "5", "Returns")
        self.shows(self.page, "5 Returns")

        self.scroll_to(self.page, "Returns", -100)

        (title,) = self.pile()
        self.assertEqual(title["words"], "5 Returns")
        self.assertEqual(title["top"], 0)

    def test_sections_side_by_side_each_keep_their_own_title_under_the_heading(self):
        self.width(1600)
        self.scroll_to(self.page, "Server cost", -100)

        left, right = self.page.evaluate(
            "['Server cost', 'Rounding'].map(name => (box => box.x + box.width / 2)"
            f"  ({SECTION}(name).getBoundingClientRect()))"
        )
        self.assertEqual(self.words(left), ["Estimation", "1 Server cost Q4"])
        self.assertEqual(self.words(right), ["Estimation", "2 Rounding"])

    def test_what_sticks_hides_what_scrolls_under_it(self):
        self.scroll_to(self.page, "Server cost", -100)

        pile = self.pile()

        self.assertEqual(len(pile), 2)
        self.assertTrue(all(piece["opaque"] for piece in pile), pile)

    def test_an_enlarged_diagram_is_drawn_above_what_sticks(self):
        self.scroll_to(self.page, "Server cost", -100)

        for kind in ["mousePressed", "mouseReleased"]:
            self.page.send("Input.dispatchMouseEvent", type=kind, x=500, y=500, button="left", clickCount=1)
        self.assertTrue(self.page.evaluate("!!document.elementFromPoint(500, 5).closest('.enlarged')"))

    def test_the_owner_scrolls_on_under_the_stuck_heading_as_far_as_they_scroll(self):
        self.scroll_to(self.page, "Server cost", -100)

        self.page.evaluate("scrollBy(0, 200)")

        self.assertAlmostEqual(self.top(self.page, "Server cost"), -300, delta=2)

    def test_a_section_redrawn_above_does_not_move_the_one_read_under_the_stuck_heading(self):
        self.scroll_to(self.page, "History", -100)

        self.draw(f"{TALL}  J --> Taller\n", "--section", "1", "Server cost")
        self.shows(self.page, "Taller")

        self.assertAlmostEqual(self.top(self.page, "History"), -100, delta=2)
        self.assertEqual(self.words(), ["Estimation", "3 History"])


# Shift, among the modifiers of a key.
SHIFT = 8


class KeysTest(SketchCase):
    """The keys of a pager: j and k scroll the page, h and l the box in view that scrolls sideways, g and G go to the
    start and the end of the page, n and N to the next and the previous stop."""

    # Wide enough to scroll sideways in a window 600 pixels wide.
    WIDE_CODE = "code\n  " + "remind(after=7) and " * 8 + "stop()\n  ship(today)\n"
    # Wide enough to scroll sideways for seconds.
    LONG_CODE = "code\n  " + "remind(after=7) and " * 300 + "stop()\n"
    # The boxes that scroll sideways, in the order of the page.
    SIDEWAYS = "$$('.code, .table, .scatter')"
    # Where the page is scrolled down, and how far each box that scrolls sideways is.
    POSITION = f"[scrollY, {SIDEWAYS}.map(box => box.scrollLeft)]"

    def open_on(self, *drawings):
        """The page, 600 by 800 pixels, of a tall section, then a section of each of `drawings`, then a tall one."""
        drawings = [TALL, *drawings, TALL]
        for number, text in enumerate(drawings, 1):
            result = self.draw(text, "--section", str(number), f"Part {number}")
        page = self.open(result.stdout.strip())
        page.send("Emulation.setDeviceMetricsOverride", width=600, height=800, deviceScaleFactor=1, mobile=False)
        return page

    def press(self, page, key, modifiers=0, repeats=0):
        """Presses `key` with `modifiers` (Alt 1, Ctrl 2, Meta 4, Shift 8), held down for `repeats` more key downs."""
        for repeat in range(repeats + 1):
            self.key_down(page, key, modifiers, repeat=bool(repeat))
        self.key_up(page, key, modifiers)

    def key_down(self, page, key, modifiers=0, repeat=False):
        """Puts `key` down with `modifiers`, or, with `repeat`, has the keyboard repeat it as it is held down."""
        text = "" if modifiers & 7 else self.typed(key, modifiers)["key"]
        page.send("Input.dispatchKeyEvent", type="keyDown", text=text, autoRepeat=repeat, **self.typed(key, modifiers))

    def key_up(self, page, key, modifiers=0):
        """Lets `key` go, and gives the time on the page it was let go."""
        page.send("Input.dispatchKeyEvent", type="keyUp", **self.typed(key, modifiers))
        return page.evaluate("performance.now()")

    def typed(self, key, modifiers):
        """What the keyboard says of `key` with `modifiers`: Shift writes it in capitals."""
        shifted = key.upper() if modifiers & SHIFT else key
        return dict(key=shifted, code=f"Key{key.upper()}", windowsVirtualKeyCode=ord(key.upper()), modifiers=modifiers)

    def hold(self, page, key, seconds, every=None):
        """Holds `key` down for `seconds`, the keyboard repeating it each `every` seconds or never, then lets it
        go; gives the time on the page it was let go."""
        self.key_down(page, key)
        end = time.monotonic() + seconds
        while (remaining := end - time.monotonic()) > 0:
            time.sleep(min(remaining, every or remaining))
            if every and time.monotonic() < end:
                self.key_down(page, key, repeat=True)
        return self.key_up(page, key)

    def seen(self, page):
        """Where the page is scrolled down, and how far each box that scrolls sideways is, once they stop moving."""
        return page.evaluate(
            "new Promise(resolve => { var last, still = 0; (function look() {"
            f"  var now = JSON.stringify({self.POSITION}); still = now === last ? still + 1 : 0; last = now;"
            "  if (still === 3) resolve(JSON.parse(now)); else requestAnimationFrame(look); })(); })"
        )

    def follow(self, page):
        """Starts writing down, at each frame from now on, its time, where the page is scrolled down, and how far
        each box that scrolls sideways is."""
        page.evaluate(
            "var first = !window.positions; window.positions = [];"
            "if (first) (function look(now) {"
            f"  positions.push([now ?? performance.now(), ...{self.POSITION}]); requestAnimationFrame(look); }})()"
        )

    def frames(self, page, rank=None):
        """The time of each frame since `follow`, and where the page is scrolled down at it, or how far the box of
        rank `rank` is, once they stop moving."""
        self.seen(page)
        return [(now, down if rank is None else sideways[rank]) for now, down, sideways in page.evaluate("positions")]

    def trail(self, page, rank=None):
        """Where the page is scrolled down, or how far the box of rank `rank` is, at each frame since `follow`, from
        the last frame before it moves to the first frame once it stops."""
        places = [place for _, place in self.frames(page, rank)]
        start, end = 0, len(places)
        while start + 1 < end and places[start + 1] == places[start]:
            start += 1
        while end - 1 > start + 1 and places[end - 2] == places[end - 1]:
            end -= 1
        return places[start:end]

    def assertHeldSteadily(self, frames, let_go):
        """Asserts that, held down until `let_go`, a key moved its scroller forward on every frame, at a pace
        that changes little once under way, and that it stopped within a few frames of being let go."""
        start = next(rank for rank, (_, place) in enumerate(frames) if place != frames[0][1]) - 1
        held = [frame for frame in frames[start:] if frame[0] <= let_go]
        after = [place for now, place in frames if now > let_go]
        self.assertTrue(all(later > place for (_, place), (_, later) in zip(held, held[1:])), held)

        # The pace in each tenth of a second, from a third of a second on.
        paces, (since, there) = [], next(frame for frame in held if frame[0] >= held[0][0] + 300)
        for now, place in held:
            if now - since >= 100:
                paces.append((place - there) / (now - since))
                since, there = now, place
        self.assertGreaterEqual(len(paces), 4, held)
        middle = sorted(paces)[len(paces) // 2]
        for pace in paces:
            self.assertAlmostEqual(pace, middle, delta=middle / 4, msg=paces)

        moving = sum(1 for place, later in zip(after, after[1:]) if later != place)
        self.assertGreater(moving, 0)
        self.assertLessEqual(moving, 10, after)

    def middle_on(self, page, rank):
        """Scrolls the page until the middle of the box of rank `rank` that scrolls sideways is the window's."""
        page.evaluate(
            f"(box => scrollBy(0, box.top + box.height / 2 - innerHeight / 2))"
            f"  ({self.SIDEWAYS}[{rank}].getBoundingClientRect())"
        )
        return self.seen(page)

    def test_j_scrolls_the_page_down_by_a_few_lines_and_k_back_up_by_the_same_step(self):
        page = self.three_tall_sections()
        page.evaluate("scrollTo(0, 300)")

        self.press(page, "j")
        down, _ = self.seen(page)
        self.press(page, "k")
        back, _ = self.seen(page)

        self.assertGreaterEqual(down - 300, 40)
        self.assertLessEqual(down - 300, 100)
        self.assertEqual(back, 300)

    def test_one_press_glides_one_step_over_several_frames(self):
        page = self.open_on(self.WIDE_CODE)
        self.middle_on(page, 0)
        page.evaluate("$('.code').scrollLeft = 100")
        steps = {}

        for key, rank, way in [("j", None, 1), ("k", None, -1), ("l", 0, 1), ("h", 0, -1)]:
            with self.subTest(key):
                self.follow(page)
                self.press(page, key)
                trail = self.trail(page, rank)

                # The frame before it moves, at least two frames on the way, and the frame where it stops.
                self.assertGreaterEqual(len(trail), 4, trail)
                self.assertTrue(all((after - before) * way > 0 for before, after in zip(trail, trail[1:])), trail)
                steps[key] = (trail[-1] - trail[0]) * way

        self.assertEqual(len(set(steps.values())), 1, steps)
        self.assertGreaterEqual(steps["j"], 40)
        self.assertLessEqual(steps["j"], 100)

    def test_held_down_j_scrolls_the_page_on_every_frame_at_a_steady_pace_and_stops_once_let_go(self):
        page = self.open_on(TALL, TALL)
        self.follow(page)

        # A key held down repeats about thirty times a second.
        let_go = self.hold(page, "j", 1, every=0.033)

        self.assertHeldSteadily(self.frames(page), let_go)

    def test_held_down_l_scrolls_the_box_in_view_on_every_frame_at_a_steady_pace_and_stops_once_let_go(self):
        page = self.open_on(self.LONG_CODE, self.LONG_CODE)
        self.middle_on(page, 1)
        self.follow(page)

        let_go = self.hold(page, "l", 1, every=0.033)

        self.assertHeldSteadily(self.frames(page, 1), let_go)
        self.assertEqual(self.seen(page)[1][0], 0)

    def test_how_fast_the_keyboard_repeats_a_held_key_changes_nothing(self):
        page = self.open_on(TALL, TALL)
        gone = []
        for every in [None, 0.02, 0.1]:
            before = self.seen(page)[0]
            self.hold(page, "j", 0.6, every)
            gone.append(self.seen(page)[0] - before)

        for far in gone[1:]:
            self.assertAlmostEqual(far, gone[0], delta=gone[0] * 0.15, msg=gone)

    def test_k_pressed_while_j_is_held_turns_the_page_around(self):
        page = self.open_on(TALL, TALL)
        page.evaluate("scrollTo(0, 300)")

        self.key_down(page, "j")
        time.sleep(0.4)
        self.key_down(page, "k")
        turned = page.evaluate("scrollY")
        time.sleep(0.4)
        self.key_up(page, "k")
        self.key_up(page, "j")

        self.assertGreater(turned, 300 + 100)
        self.assertLess(self.seen(page)[0], turned - 100)

    def test_a_held_key_stops_once_the_keys_go_elsewhere(self):
        elsewhere = {
            "another window": "dispatchEvent(new FocusEvent('blur'))",
            "a cell of a table": "$$('input')[1].focus()",
            "an enlarged diagram": "$('svg[id^=drawing]').dispatchEvent(new MouseEvent('click', {bubbles: true}))",
        }
        page = self.open_on(
            "table Discount\n  Order | Total\n  1042 | \n  script en\n    field['Total 1042'] = 1\n", FLOW, TALL
        )
        for where, going in elsewhere.items():
            with self.subTest(where):
                page.evaluate("document.activeElement.blur(), scrollTo(0, 0)")
                self.key_down(page, "j")
                time.sleep(0.3)

                page.evaluate(going)
                stopped = self.seen(page)[0]
                time.sleep(0.3)

                self.assertGreater(stopped, 100)
                self.assertEqual(self.seen(page)[0], stopped)
                self.key_up(page, "j")

    def test_k_during_a_j_glide_turns_it_around_one_step_above_where_it_was_heading(self):
        page = self.three_tall_sections()
        page.evaluate("scrollTo(0, 300)")
        self.press(page, "j")
        step = self.seen(page)[0] - 300

        self.press(page, "j")
        under_way = page.evaluate("new Promise(resolve => requestAnimationFrame(() => resolve(scrollY)))")
        self.press(page, "k")

        self.assertGreater(under_way, 300 + step)
        self.assertLess(under_way, 300 + 2 * step)
        self.assertEqual(self.seen(page)[0], 300 + step)

    def test_a_section_redrawn_above_during_a_glide_neither_stops_it_nor_moves_what_is_read(self):
        page = self.three_tall_sections()
        self.scroll_to(page, "Report", -100)
        start = self.seen(page)[0]
        self.press(page, "j")
        step = self.seen(page)[0] - start
        before = self.top(page, "Report")

        self.press(page, "j")
        # A stand-in for a redraw of Orders, above the window: it grows by 200 pixels.
        under_way = page.evaluate(
            "new Promise(resolve => requestAnimationFrame(() => {"
            f"  {SECTION}('Orders').append(Object.assign(document.createElement('div'), {{style: 'height: 200px'}}));"
            "  resolve(scrollY); }))"
        )

        self.assertGreater(under_way, start + step)
        self.assertEqual(self.seen(page)[0], start + 2 * step + 200)
        self.assertEqual(self.top(page, "Report"), before - step)

    # A story for n and N to go through.
    STOPS = "## Estimation\n1 Server cost\n2 Rounding\n## Delivery\n3 Lyon\n4 Paris\n"

    def open_on_stops(self, story=STOPS, width=600):
        """The page of `story`, `width` pixels wide, with a tall section for each of its four lines."""
        self.draw(story, "--story")
        for number, title in enumerate(["Server cost", "Rounding", "Lyon", "Paris"], 1):
            result = self.draw(TALL, "--section", str(number), title)
        page = self.open(result.stdout.strip())
        page.send("Emulation.setDeviceMetricsOverride", width=width, height=800, deviceScaleFactor=1, mobile=False)
        self.seen(page)
        return page

    def end(self, page):
        """How far down the page can be scrolled."""
        return page.evaluate("document.documentElement.scrollHeight - innerHeight")

    def press_every_key(self, page):
        """Presses each key of the page, as the owner types it."""
        for key in "jkhlgn":
            self.press(page, key)
        for key in "gn":
            self.press(page, key, SHIFT)

    def reached(self, page):
        """The titles of the sections that start right under what is stuck at the top of the window, once the page
        stops moving, each after its heading when that starts at the very top."""
        self.seen(page)
        return page.evaluate(
            "$$('section').flatMap(section => {"
            "  var box = section.parentElement.parentElement, h2 = $('h2', box);"
            "  var stuck = h2 ? h2.getBoundingClientRect().bottom : 0;"
            "  if (Math.abs(section.getBoundingClientRect().top - stuck) > 2) return [];"
            "  var title = $('h3', section).getBoundingClientRect();"
            "  if (title.top < stuck || title.bottom > innerHeight) return [];"
            "  var starts = h2 && Math.abs(box.getBoundingClientRect().top) <= 2;"
            "  return [(starts ? h2.innerText + ' / ' : '') + $('h3', section).innerText]; })"
        )

    def walk(self, page, modifiers=0):
        """What each press of n, or of N with Shift in `modifiers`, reaches, until one leaves the page in place."""
        stops, place = [], self.seen(page)
        for _ in range(10):
            self.press(page, "n", modifiers)
            stops.append(self.reached(page))
            if self.seen(page) == place:
                return stops[:-1]
            place = self.seen(page)
        self.fail(f"it never stops: {stops}")

    def test_shift_g_goes_to_the_end_of_the_page_and_g_to_its_start(self):
        page = self.open_on_stops()
        end = self.end(page)
        self.assertGreater(end, 2000)

        self.press(page, "g", SHIFT)
        self.assertAlmostEqual(self.seen(page)[0], end, delta=1)
        self.press(page, "g")
        self.assertEqual(self.seen(page)[0], 0)

    def test_n_goes_from_stop_to_stop_down_the_page_and_shift_n_back_up(self):
        page = self.open_on_stops()
        stops = [["Estimation / 1 Server cost"], ["2 Rounding"], ["Delivery / 3 Lyon"], ["4 Paris"]]

        self.assertEqual(self.walk(page), stops)
        self.assertEqual(self.walk(page, SHIFT), stops[-2::-1])

    def test_sections_side_by_side_are_one_stop(self):
        page = self.open_on_stops(width=1600)
        stops = [["Estimation / 1 Server cost", "Estimation / 2 Rounding"], ["Delivery / 3 Lyon", "Delivery / 4 Paris"]]

        self.assertEqual(self.walk(page), stops)
        self.assertEqual(self.walk(page, SHIFT), stops[:1])

    def test_with_no_heading_in_the_story_n_goes_from_section_to_section(self):
        page = self.open_on_stops("1 Server cost\n2 Rounding\n3 Lyon\n4 Paris\n")

        self.assertEqual(self.walk(page), [["1 Server cost"], ["2 Rounding"], ["3 Lyon"], ["4 Paris"]])

    def test_a_last_section_too_short_to_reach_the_top_is_a_stop_at_the_end_of_the_page(self):
        self.open_on_stops()
        page = self.open(self.draw(ORDERS, "--section", "5", "Returns").stdout.strip())
        self.press(page, "g", SHIFT)
        end = self.seen(page)[0]
        self.press(page, "g")

        self.walk(page)

        self.assertEqual(self.seen(page)[0], end)
        self.assertTrue(0 < self.top(page, "Returns") < page.evaluate("innerHeight"))

    def test_n_pressed_again_on_the_way_goes_on_to_the_stop_after(self):
        page = self.open_on_stops()

        self.press(page, "n")
        self.press(page, "n")

        self.assertEqual(self.reached(page), ["2 Rounding"])

    def test_each_jump_glides_over_the_page(self):
        page = self.open_on_stops()
        for key, modifiers, way in [("g", SHIFT, 1), ("n", SHIFT, -1), ("g", 0, -1), ("n", 0, 1)]:
            with self.subTest(key, modifiers=modifiers):
                self.follow(page)
                self.press(page, key, modifiers)
                trail = self.trail(page)

                self.assertGreaterEqual(len(trail), 10, trail)
                steps = [(after - before) * way for before, after in zip(trail, trail[1:])]
                self.assertGreaterEqual(min(steps), 0, trail)
                self.assertLess(max(steps), sum(steps) / 3, trail)

    def test_a_section_redrawn_during_a_jump_does_not_change_where_it_ends(self):
        for key, modifiers, start in [
            ("g", 0, "Paris"), ("g", SHIFT, "Server cost"), ("n", 0, "Server cost")
        ]:
            with self.subTest(key, modifiers=modifiers):
                page = self.open_on_stops()
                self.scroll_to(page, start, 0)

                self.press(page, key, modifiers)
                # A stand-in for a redraw: the first section grows by 300 pixels while the page moves.
                page.evaluate(
                    "new Promise(resolve => { var from = scrollY; (function look() {"
                    "  if (scrollY === from) return requestAnimationFrame(look);"
                    f"  {SECTION}('Server cost').append(Object.assign(document.createElement('div'), {{style: 'height: 300px'}}));"
                    "  resolve(); })(); })"
                )
                place = self.seen(page)[0]

                if key == "n":
                    self.assertEqual(self.reached(page), ["2 Rounding"])
                else:
                    self.assertAlmostEqual(place, self.end(page) if modifiers else 0, delta=1)

    def test_n_right_after_k_at_the_top_of_the_page_still_lands_on_the_stop(self):
        page = self.open_on_stops()
        page.evaluate("scrollTo(0, 10)")

        # A frame apart: k still has further to go than the top of the page.
        page.evaluate(
            "(async () => { for (var key of ['k', 'n']) {"
            "  document.body.dispatchEvent(new KeyboardEvent('keydown', {key: key, code: key, bubbles: true}));"
            "  document.body.dispatchEvent(new KeyboardEvent('keyup', {key: key, code: key, bubbles: true}));"
            "  await new Promise(requestAnimationFrame); } })()"
        )

        self.assertEqual(self.reached(page), ["Estimation / 1 Server cost"])

    def test_j_or_k_pressed_during_a_jump_takes_over_from_it(self):
        page = self.open_on_stops()

        self.press(page, "g", SHIFT)
        self.press(page, "k")

        self.assertLess(self.seen(page)[0], self.end(page) - 500)

    def test_a_diagram_enlarged_during_a_jump_stops_it(self):
        page = self.open_on_stops()

        self.press(page, "g", SHIFT)
        under_way = page.evaluate(
            "new Promise(resolve => (function look() { if (!scrollY) return requestAnimationFrame(look);"
            "  $('svg[id^=drawing]').dispatchEvent(new MouseEvent('click', {bubbles: true})); resolve(scrollY); })())"
        )

        end = self.end(page)
        self.assertGreater(under_way, 0)
        self.assertLess(self.seen(page)[0], end - 100)

    def test_h_and_l_scroll_sideways_the_box_whose_middle_is_nearest_the_window_s_middle(self):
        page = self.open_on(self.WIDE_CODE, self.WIDE_CODE, self.WIDE_CODE)
        down, before = self.middle_on(page, 1)
        self.assertEqual(before, [0, 0, 0])

        self.press(page, "l")
        _, right = self.seen(page)
        self.press(page, "h")

        self.assertGreater(right[1], 0)
        self.assertEqual([right[0], right[2]], [0, 0])
        self.assertEqual(self.seen(page), [down, [0, 0, 0]])

    def test_h_and_l_scroll_a_table_and_a_scatter_as_they_do_code(self):
        table = "table Notes\n  Client | Note\n  Durand | " + "already_present_in_the_database_" * 4 + "\n"
        scatter = "scatter Orders\n  x-axis Amount\n  y-axis Days\n  series Paid\n    Durand: 120 0\n"
        page = self.open_on(table, scatter)
        # A scatter is never narrower than 300 pixels.
        page.send("Emulation.setDeviceMetricsOverride", width=280, height=800, deviceScaleFactor=1, mobile=False)
        for rank in range(2):
            with self.subTest(["table", "scatter"][rank]):
                self.middle_on(page, rank)

                self.press(page, "l", repeats=1)

                self.assertGreater(self.seen(page)[1][rank], 0)

    def test_with_no_box_that_scrolls_sideways_on_screen_h_and_l_do_nothing(self):
        page = self.open_on(self.WIDE_CODE)
        page.evaluate("scrollTo(0, document.body.scrollHeight)")
        self.assertFalse(page.evaluate("$$('.code').some(box => box.getBoundingClientRect().bottom > 0)"))
        before = self.seen(page)

        for key in "hl":
            self.press(page, key)

        self.assertEqual(self.seen(page), before)

    def test_with_a_modifier_key_none_of_them_moves_anything(self):
        page = self.open_on(self.WIDE_CODE)
        self.middle_on(page, 0)
        page.evaluate("$('.code').scrollLeft = 40")
        before = self.seen(page)

        # Shift alone makes G and N of g and n.
        for modifiers, keys in [(1, "jkhlgn"), (2, "jkhlgn"), (4, "jkhlgn"), (SHIFT, "jkhl"), (2 + SHIFT, "gn")]:
            for key in keys:
                self.press(page, key, modifiers)
                self.assertEqual(self.seen(page), before, (key, modifiers))

    def test_with_a_diagram_enlarged_none_of_them_moves_the_page_under_it(self):
        page = self.open_on(self.WIDE_CODE)
        self.middle_on(page, 0)
        page.evaluate("$('svg[id^=drawing]').dispatchEvent(new MouseEvent('click', {bubbles: true}))")
        self.assertTrue(page.evaluate("!!$('.enlarged')"))
        before = self.seen(page)

        self.press_every_key(page)

        self.assertEqual(self.seen(page), before)

    def test_typed_in_a_cell_of_a_table_they_are_written_and_move_nothing(self):
        page = self.open_on(
            "table Discount\n  Order | Note | Total\n  1042 | " + "already_present_" * 6 + " | \n"
            "  script en\n    field['Total 1042'] = 1\n"
        )
        self.middle_on(page, 0)
        page.evaluate("$$('input')[1].focus()")
        before = self.seen(page)

        self.press_every_key(page)

        self.assertIn("jkhlgnGN", page.evaluate("$$('input')[1].value"))
        self.assertEqual(self.seen(page), before)

    def test_typed_in_a_mockup_they_are_written_and_move_nothing(self):
        page = self.open_on("html\n  <input id=\"name\">\n")
        page.evaluate("$('iframe').contentWindow.focus(), $('iframe').contentDocument.getElementById('name').focus()")
        before = self.seen(page)[0]

        self.press_every_key(page)

        self.assertEqual(self.in_frame(page, "document.getElementById('name').value"), "jkhlgnGN")
        self.assertEqual(self.seen(page)[0], before)


class RedrawnTest(SketchCase):
    """A section redrawn on a page the owner has open."""

    # What floats over the page, seen: fixed to the window, or placed over what is around it, out of the drawings.
    FLOATING = """$$('body *').filter(e => e.checkVisibility() && !e.closest('figure')
        && ['fixed', 'absolute'].includes(getComputedStyle(e).position)).map(e => e.outerHTML)"""

    def test_nothing_floats_over_the_page_and_it_does_not_move(self):
        page = self.three_tall_sections()
        page.evaluate("scrollTo(0, 300)")

        self.draw(f"{TALL}  J --> Taller\n", "--section", "3", "Prices")
        self.shows(page, "Taller")

        self.assertEqual(page.evaluate(self.FLOATING), [])
        self.assertEqual(page.evaluate("scrollY"), 300)


class RedrawingTest(SketchCase):
    """Sections marked as being redrawn, until each is drawn again."""

    # The words of each section, and whether the owner sees "being redrawn" over its drawings.
    SECTIONS = """$$('section').map(s => {
        var drawings = $('.drawings', s).getBoundingClientRect();
        var over = [...s.querySelectorAll('*')].find(e => e.innerText === 'being redrawn' && e.checkVisibility());
        var box = over && over.getBoundingClientRect();
        return [$('h3', s).innerText, box ? box.top >= drawings.top && box.bottom <= drawings.bottom : null];
    })"""

    def setUp(self):
        super().setUp()
        for number, title in [(1, "Orders"), (2, "Report"), (4, "Prices")]:
            self.draw(FLOW, "--section", str(number), title)

    def sections(self):
        """The title of each section, and where "being redrawn" is: over its drawings, or nowhere."""
        return self.open(self.folder / "sketch.html").evaluate(self.SECTIONS)

    def test_shows_the_sections_named_as_being_redrawn_over_their_last_drawing(self):
        result = self.sketch("redrawing", str(self.folder), "4", "1")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.sections(), [["1 Orders", True], ["2 Report", None], ["4 Prices", True]])
        self.assertIn("Kept", self.labels(self.open(self.folder / "sketch.html")))

    def test_a_section_drawn_again_is_no_longer_being_redrawn(self):
        self.sketch("redrawing", str(self.folder), "4", "1")

        self.draw(ORDERS, "--section", "4", "Prices")

        self.assertEqual(self.sections(), [["1 Orders", True], ["2 Report", None], ["4 Prices", None]])

    def test_a_section_that_is_not_there_is_refused_and_the_page_stays(self):
        for numbers in [["3"], ["4", "3"], ["four"]]:
            with self.subTest(numbers):
                result = self.sketch("redrawing", str(self.folder), *numbers)

                self.assertEqual(result.returncode, 1)
                self.assertIn(numbers[-1], result.stderr)
                self.assertEqual(self.sections(), [["1 Orders", None], ["2 Report", None], ["4 Prices", None]])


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

    def test_follows_the_drawing_drawn_again_while_enlarged(self):
        self.click_on("Kept")

        self.draw("flowchart LR\n  A[Redrawn] --> B\n")
        self.page.evaluate(
            "new Promise(resolve => setInterval(() => {"
            "  if ($('.enlarged')?.innerText.includes('Redrawn')) resolve(); }, 50))"
        )

    def test_closes_when_the_drawing_leaves_the_page(self):
        self.click_on("Kept")

        self.sketch("remove", str(self.folder), "--section", "1")

        self.page.evaluate(
            "new Promise(resolve => setInterval(() => { if (!$('.enlarged')) resolve(); }, 50))"
        )


class RemoveTest(SketchCase):
    """What `sketch remove` takes off the page: a section, or the story."""

    def setUp(self):
        super().setUp()
        self.draw("mindmap\n  Prices\n", "--section", "2", "Report")
        self.draw("2 Prices are weekly\n3 Alerts by mail\n", "--story")
        self.page = self.draw("mindmap\n  Dropped\n", "--section", "3", "Alerts").stdout.strip()

    def words(self):
        return self.labels(self.open(self.page)).split()

    def test_a_section_that_no_longer_holds(self):
        self.sketch("remove", str(self.folder), "--section", "3")

        self.assertNotIn("Dropped", self.words())
        self.assertIn("Prices", self.words())

    def test_the_story(self):
        result = self.sketch("remove", str(self.folder), "--story")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.words(), ["2", "Report", "Prices", "3", "Alerts", "Dropped"])

    def test_a_section_or_a_story_that_is_not_there_is_an_error_and_the_page_stays(self):
        self.sketch("remove", str(self.folder), "--story")
        for target, why in [(["--section", "1"], "no section 1"), (["--story"], "no story")]:
            with self.subTest(why):
                result = self.sketch("remove", str(self.folder), *target)

                self.assertEqual(result.returncode, 1)
                self.assertIn(why, result.stderr)
                self.assertIn("Dropped", self.words())

    def test_taking_off_nothing_is_an_error(self):
        result = self.sketch("remove", str(self.folder))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--section", result.stderr)
        self.assertIn("Dropped", self.words())


class MarksTest(SketchCase):
    """Words on what was drawn since the last round, "changed" or "new", and the questions asked now, by number."""

    # What the owner reads on each story line and section title, from the top of the page down.
    READ = """$$('.story .line, section > .title').map(e => e.innerText.replace(/\\s+/g, ' ').trim())"""
    # How each story line and section looks, word for word what a mark could change: the colours and borders
    # of the line, of the section, of its title and of its figures.
    LOOKS = """$$('.story .line, section').map(e => {
        var title = e.matches('section') ? $('.title', e) : e;
        return [e, title, $('h3', e), ...$$('figure', e)].filter(Boolean).map(part => {
            var s = getComputedStyle(part);
            return [s.color, s.backgroundColor, s.borderLeftStyle, s.borderLeftColor, s.borderTopColor, s.paddingLeft].join();
        });
    })"""

    def setUp(self):
        super().setUp()
        self.sketch("round", str(self.folder))
        for number, title in enumerate(["Orders", "Report", "Prices"], 1):
            self.draw(FLOW, "--section", str(number), title)
        story = "1 Orders by mail\n2 Report weekly\n3 Prices in euros\n4 Paid by card\n"
        self.page = self.draw(story, "--story").stdout.strip()
        self.sketch("round", str(self.folder))

    def read(self, page=None):
        """What the owner reads on each story line and section title of `page`, or of the page of the tests."""
        return self.open(page or self.page).evaluate(self.READ)

    def test_a_section_drawn_again_after_a_round_and_its_line_say_changed_until_the_next_round(self):
        self.draw(FLOW, "--section", "2", "Report")

        self.assertEqual(
            self.read(),
            ["1 Orders by mail", "2 Report weekly changed", "3 Prices in euros", "4 Paid by card"]
            + ["1 Orders", "2 Report changed", "3 Prices"],
        )
        self.sketch("round", str(self.folder))
        self.assertNotIn("changed", " ".join(self.read()))

    def test_a_section_whose_number_was_not_on_the_page_at_the_round_says_new_and_then_changed(self):
        self.draw(FLOW, "--section", "4", "Cards")

        self.assertEqual(self.read()[3:], ["4 Paid by card new", "1 Orders", "2 Report", "3 Prices", "4 Cards new"])

        self.sketch("round", str(self.folder))
        self.assertEqual(self.read()[3:], ["4 Paid by card", "1 Orders", "2 Report", "3 Prices", "4 Cards"])
        self.draw(FLOW, "--section", "4", "Cards")
        self.assertEqual(self.read()[-1], "4 Cards changed")

    def test_the_word_is_at_the_top_right_of_its_section(self):
        self.draw(FLOW, "--section", "2", "Report")

        self.assert_changed_at_the_top_right(self.open(self.page), "Report")

    def test_a_page_that_has_had_no_round_yet_says_neither(self):
        fresh = self.folder / "fresh"
        self.sketch("draw", str(fresh), "--section", "1", "Orders", input=FLOW)
        drawn = self.sketch("draw", str(fresh), "--section", "1", "Orders", input=FLOW)
        self.sketch("draw", str(fresh), "--story", input="1 Orders by mail\n")

        self.assertEqual(self.read(drawn.stdout.strip()), ["1 Orders by mail", "1 Orders"])

    def test_a_round_before_the_page_is_drawn_is_no_round_of_the_page(self):
        fresh = self.folder / "fresh"
        fresh.mkdir()
        self.sketch("round", str(fresh))
        drawn = self.sketch("draw", str(fresh), "--section", "1", "Orders", input=FLOW)

        self.assertEqual(self.read(drawn.stdout.strip()), ["1 Orders"])

    def test_nothing_takes_a_colour_for_being_changed_new_or_asked(self):
        plain = self.open(self.page).evaluate(self.LOOKS)

        self.draw(FLOW, "--section", "1", "Orders")
        self.draw("1 Orders by mail\n2 Report weekly\n3 Q7 Prices in euros\n4 Paid by card\n", "--story")
        self.draw(FLOW, "--section", "3", "Prices", "--asking", "Q7")
        self.draw(FLOW, "--section", "4", "Cards")

        page = self.open(self.page)
        self.assertEqual(
            page.evaluate(self.READ),
            ["1 Orders by mail changed", "2 Report weekly", "3 Prices in euros Q7 changed", "4 Paid by card new"]
            + ["1 Orders changed", "2 Report", "3 Prices Q7 changed", "4 Cards new"],
        )
        looks = page.evaluate(self.LOOKS)
        self.assertEqual(looks[:4], plain[:4])
        # Every section looks as section 2 did before, unmarked: section 4 was not on the page then.
        unmarked = plain[5]
        self.assertEqual(looks[4:], [unmarked] * 4)

    def test_a_section_asked_about_and_the_line_naming_its_questions_show_them_until_the_next_round(self):
        self.draw("3 Q7 Q8 Prices in euros\n", "--story")
        result = self.draw(FLOW, "--section", "3", "Prices", "--asking", "Q7", "Q8")

        self.assertEqual(result.returncode, 0, result.stderr)
        read = self.read()
        self.assertEqual([read[0], read[-1]], ["3 Prices in euros Q7 Q8 changed", "3 Prices Q7 Q8 changed"])

        self.sketch("round", str(self.folder))
        self.assertNotIn("Q7", self.labels(self.open(self.page)))

    def test_only_the_lines_naming_a_question_show_it_and_the_lines_of_one_section_say_changed(self):
        self.draw("- Q9 Orders only\n3 Prices in euros\n3 🤖 Q7 Rounded to the cent\n- Paid by card\n", "--story")
        self.draw(FLOW, "--section", "3", "Prices", "--asking", "Q7")

        self.assertEqual(
            self.read(),
            ["Orders only Q9", "3 Prices in euros changed", "3 🤖 Rounded to the cent Q7 changed", "Paid by card"]
            + ["1 Orders", "2 Report", "3 Prices Q7 changed"],
        )

    def test_a_line_naming_its_questions_and_no_decision_is_an_error(self):
        result = self.draw("3 Q7 Q8\n", "--story")

        self.assertEqual(result.returncode, 1)
        self.assertIn('"3 Q7 Q8"', result.stderr)
        self.assertEqual(self.read()[0], "1 Orders by mail")

    def test_a_section_drawn_again_keeps_the_questions_of_the_round(self):
        self.draw(FLOW, "--section", "3", "Prices", "--asking", "Q7")
        self.draw(FLOW, "--section", "3", "Prices")
        self.draw(FLOW, "--section", "3", "Prices", "--asking", "Q9", "Q7")

        self.assertEqual(self.read()[-1], "3 Prices Q7 Q9 changed")

    def test_a_question_is_a_q_and_its_number(self):
        result = self.draw(FLOW, "--section", "3", "Prices", "--asking", "seven")

        self.assertEqual(result.returncode, 1)
        self.assertIn('"seven"', result.stderr)
        self.assertEqual(self.read()[-1], "3 Prices")

    def test_only_a_section_is_asked_about(self):
        result = self.draw("3 Prices in euros\n", "--story", "--asking", "Q7")

        self.assertEqual(result.returncode, 1)
        self.assertIn("--asking", result.stderr)
        self.assertEqual(self.read()[2], "3 Prices in euros")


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
        self.draw(FLOW, "--section", "2", "Report", env=self.env)
        self.draw("2 Reports are weekly\n", "--story", env=self.env)
        self.sketch("remove", str(self.folder), "--section", "2", env=self.env)

        self.assertEqual(opened.read_text(), first.stdout)

    def test_two_first_drawings_at_once_are_both_on_the_page_opened_once(self):
        opened = self.folder / "opened"
        program(self.bin / "xdg-open", f'echo "$@" >> {opened}')

        with ThreadPoolExecutor() as pool:
            first = pool.submit(self.draw, "mindmap\n  Red\n", "--section", "1", "Orders", env=self.env)
            pool.submit(self.draw, "mindmap\n  Blue\n", "--section", "2", "Report", env=self.env)

        self.assertEqual(opened.read_text(), first.result().stdout)
        words = self.labels(self.open(first.result().stdout.strip())).split()
        self.assertEqual(words, ["1", "Orders", "Red", "2", "Report", "Blue"])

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


class PageCodeTest(SketchCase):
    """A page folder kept across a change of the page's code."""

    def draw_with_older_code(self, text, *place):
        """Draws `text` with a copy of the command whose page has another CSS and one script fewer."""
        older = self.folder / "older"
        if not older.exists():
            for skill in [SCRIPT.parent, SCRIPT.parent.parent / "explain-me"]:
                shutil.copytree(skill, older / skill.name)
            (older / "sketching" / "page.css").write_text("body { color: red }")
            command = older / "sketching" / "sketch"
            command.write_text(command.read_text().replace('"keys.js", ', ""))
        result = self.sketch("draw", str(self.folder), *place, input=text, script=older / "sketching" / "sketch")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_draw_rebuilds_a_page_of_older_code_and_keeps_its_drawings(self):
        self.draw_with_older_code("mindmap\n  Red\n", "--section", "1", "Orders")
        self.draw_with_older_code("1 Orders are red\n", "--story")

        page = self.drawn("mindmap\n  Blue\n", "--section", "2", "Report")

        new = self.folder / "new"
        self.sketch("draw", str(new), "--section", "1", "Orders", input=FLOW)
        self.assertEqual((self.folder / "sketch.html").read_text(), (new / "sketch.html").read_text())
        words = " ".join(self.labels(page).split())
        self.assertEqual(words, "1 Orders are red 1 Orders Red 2 Report Blue")

    def test_a_story_drawn_before_its_lines_named_questions_is_kept(self):
        self.draw("1 Orders are red\n", "--story")
        script = self.folder / "sketch.js"
        script.write_text(script.read_text().replace(', "questions": []', ""))
        self.assertNotIn("questions", script.read_text())

        page = self.drawn("mindmap\n  Blue\n")

        self.assertEqual(" ".join(self.labels(page).split()), "1 Orders are red 1 Orders Blue")

    def test_a_draw_leaves_a_page_of_the_current_code_as_it_is(self):
        self.draw(FLOW)
        before = (self.folder / "sketch.html").stat()

        self.draw(ORDERS, "--section", "2", "Report")

        after = (self.folder / "sketch.html").stat()
        self.assertEqual((after.st_ino, after.st_mtime_ns), (before.st_ino, before.st_mtime_ns))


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
        self.sketch("draw", str(one), "--section", "1", "Orders", input="mindmap\n  Red\n")
        drawn = self.sketch("draw", str(other), "--section", "1", "Orders", input="mindmap\n  Blue\n")

        self.sketch("delete", str(one))

        words = self.labels(self.open(drawn.stdout.strip())).split()
        self.assertEqual(words, ["1", "Orders", "Blue"])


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


class GoneTest(SketchCase):
    """What the page no longer has: Sketches, screens, maps and the hand-drawn look."""

    def test_a_sketch_is_refused_and_the_page_stays(self):
        result = self.refused("table\n  Client | Amount\n  Martin | 310 €\n", "Sketches are gone", "--sketch", "Q4")

        self.assertIn("--section", result.stderr)

    def test_a_part_is_refused(self):
        result = self.draw(FLOW, "--part", "Orders")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--section", result.stderr)
        self.assertFalse((self.folder / "sketch.html").exists())

    def test_screens_popups_and_maps_are_no_kinds_of_drawing(self):
        for kind, text in {
            "screen": "screen Orders\n  text 2 orders\n",
            "popup": "popup New order\n  text For which client?\n",
            "map": "map Deliveries\n  point Depot: 10 5\n",
        }.items():
            with self.subTest(kind):
                self.refused(text, f'no kind of drawing "{kind}"')

    def test_the_help_names_no_screen_popup_or_map(self):
        help = self.sketch("--help").stdout + self.sketch("draw", "--help").stdout

        self.assertEqual(re.findall(r"(?i)\bscreens?\b|\bpopups?\b|(?<!mind )\bmaps?\b|--sketch", help), [])

    def test_the_help_names_no_update_pill_and_tells_the_keys(self):
        help = self.sketch("--help").stdout

        self.assertNotRegex(help, r"(?i)\bpills?\b")
        self.assertIn("j and k", help)
        self.assertIn("g and G", help)
        self.assertIn("n and N", help)

    def test_a_diagram_and_its_figure_are_drawn_clean(self):
        page = self.drawn(f"{FLOW}===\nmindmap\n  root((Report))\n    Prices\n")

        rough = page.evaluate(
            "$$('figure, figure *').filter(e => getComputedStyle(e).filter != 'none'"
            "  || e.matches('[class*=rough]')).map(e => e.tagName)"
        )
        self.assertEqual(rough, [])
        radii = page.evaluate("$$('figure').map(f => getComputedStyle(f).borderRadius)")
        self.assertEqual(len(radii), 2)
        for radius in radii:
            self.assertRegex(radius, r"^\d+px$")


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
            ["A flow", "A timeline", "A state machine", "A mind map", "A chart", "Shares", "Two numbers"]
            + ["A table", "A rule to try", "A terminal", "Pseudo-code", "By hand"],
        )
        self.assertEqual(self.dashed(page)[-1], "❓ 3 · 7 days")
        # The weights of a rule are read from any row: the owner sees every factor of it.
        self.assertEqual(page.evaluate("$$('input[readonly]').map(i => i.value)"), ["3.5"])
        self.assertIn("40 left", page.evaluate("$('iframe').contentDocument.body.innerText"))
        page.evaluate("new Promise(resolve => setInterval(() => { if ($$('.drawings .point').length == 3) resolve(); }, 50))")

    def test_the_examples_of_the_commands_work_as_written(self):
        # The section the examples do not draw, and `redrawing` names.
        self.draw(FLOW, "--section", "4", "Late payments")

        self.assertEqual(self.run_examples("draw"), 2)
        self.assertEqual(self.run_examples("redrawing"), 1)
        page = self.open(self.folder / "sketch.html")
        self.assertIn("Paid orders ship the same day", self.labels(page))
        # The story has two lines on one section, and a line on none.
        self.assertEqual(
            page.evaluate("$$('.story .line').map(l => $('a', l)?.getAttribute('href') ?? null)"),
            [None, "#section-3", "#section-3", "#section-4"],
        )
        paid = page.evaluate(f"{SECTION}('Paid orders').innerText")
        self.assertIn("Q7", paid)
        # Section 3 draws its subject: both decisions its story lines name are in it, and Q7 has its place there.
        self.assertIn("ship(order, tomorrow)", paid)
        self.assertIn("❓ 16:00 · 18:00", self.dashed(page))
        self.assertIn("being redrawn", paid)
        self.assertEqual(self.run_examples("remove"), 2)

    def run_examples(self, command):
        """Runs the examples of the help of `command` on this page, and says how many it ran."""
        help = self.sketch(command, "--help").stdout
        # An example: `sketch ...` on a line, with the lines of its here-document if it has one.
        examples = re.findall(r"^  sketch .*?(?:<<'EOF'\n.*?\n  EOF)?$", help, re.M | re.S)
        for example in examples:
            result = subprocess.run(
                ["bash", "-c", textwrap.dedent(example).replace("/tmp/session", str(self.folder))],
                capture_output=True,
                text=True,
                env={**os.environ, "PATH": f"{SCRIPT.parent}:{os.environ['PATH']}"},
            )
            self.assertEqual(result.returncode, 0, f"{example}\n{result.stderr}")
        return len(examples)


if __name__ == "__main__":
    unittest.main()

"""Invented documents in many page layouts, each with a known correct reading.

`make` turns them into PDF files with Chromium. The correct reading comes from the same
HTML, so nobody writes it by hand. The files are kept as test data, so the tests need
no browser:

    uv run python -m scripts.vimo_eval.knowledge.layouts make
    uv run python -m scripts.vimo_eval.knowledge.layouts score

All text is invented. Nothing here describes a real programme.
"""

import argparse
import asyncio
import json
import re
from collections import Counter
from pathlib import Path

from app.modules.knowledge.readers.blocks import clean
from app.modules.knowledge.readers.pdf import read_pdf
from app.modules.knowledge.readers.sections import build_sections

FOLDER = Path(__file__).resolve().parents[3] / "tests/fixtures/knowledge_layouts"

WATER = (
    "The spring protection scheme began in four villages after the dry winter. "
    "Volunteers map each source, clear the channel and plant willow along the bank. "
    "Every spring has a caretaker who records the flow on the first Monday of the month."
)
TRAIL = (
    "Trail teams repair steps, drains and handrails before the rains arrive. A team "
    "has eight people and one leader who carries the first aid kit. Work stops when the "
    "wind is strong or when the leader cannot see the whole group."
)
BOOKS = (
    "The travelling library visits nine schools with a box of sixty books. Pupils may "
    "keep a book for three weeks. A lost book is replaced by the school and never "
    "charged to the pupil who borrowed it."
)
SEEDS = (
    "Seed packets are stored in a cool, dark cupboard and labelled with the harvest "
    "year. Packets older than five years are used for practice only. The store keeper "
    "counts them every autumn and sends the list to the office."
)
RADIO = (
    "Each group carries one radio and one spare battery. The check-in call is made at "
    "noon and again at four. A missed call is repeated after ten minutes, and the "
    "second missed call starts the search plan."
)
KITCHEN = (
    "The kitchen team buys food from growers in the same valley whenever it can. Meals "
    "are free for volunteers on a full day. Allergies are written on the name badge so "
    "the cooks can see them."
)


def page(body: str, size: str = "A4", style: str = "") -> str:
    return f"""<!doctype html><meta charset="utf-8"><style>
@page {{ size: {size}; margin: 0 }}
* {{ box-sizing: border-box }}
body {{ margin: 0; font: 10.5pt/1.4 Georgia, 'DejaVu Serif', serif; color: #222 }}
.page {{ position: relative; break-after: page; overflow: hidden; padding: 18mm }}
.a4 {{ width: 210mm; height: 296mm }} .wide {{ width: 297mm; height: 209mm }}
h1 {{ font-size: 22pt; line-height: 1.15; margin: 0 0 4mm }}
h2 {{ font-size: 14pt; margin: 5mm 0 2mm }} h3 {{ font-size: 11pt; margin: 4mm 0 1mm }}
p {{ margin: 0 0 3mm }} ul, ol {{ margin: 0 0 3mm; padding-left: 6mm }}
table {{ border-collapse: collapse; margin: 3mm 0 }}
td, th {{ text-align: left; padding: 1.2mm 5mm 1.2mm 0; vertical-align: top }}
{style}</style>{body}"""


LAYOUTS: dict[str, str] = {
    # Three panels with unrelated line spacing, drawn bullets and spread-out titles.
    "leaflet": page(
        f"""<div class="page wide">
<section style="left:0;background:#654" class="panel cover"><h1>Clean water<br>for every,<br>
village<br>school</h1></section>
<section style="left:99mm" class="panel"><h2>Healthy springs</h2><p>{WATER}</p>
<p style="font-size:10pt;line-height:1.55">{SEEDS}</p>
<p>The scheme was opened on 14 March 2031 by the valley council.</p></section>
<section style="left:198mm;font-size:9pt;line-height:1.5" class="panel">
<h2 class="spread">WHY IT COUNTS</h2>
<p style="text-align:justify">The valley lost a third of its springs in
twelve years. However, a protected source recovers within two winters.</p>
<p>Your help goes towards:</p>
<ul class="drawn"><li>Strengthening the bank above each source in the upper valley</li>
<li>Training caretakers</li><li>Testing the water twice a year, before and after the
rains</li></ul><h2 class="spread">OUR TARGET</h2><p><b>90 SPRINGS BY 2040</b></p>
<p>The scheme wants every school within an hour of a tested source.</p></section></div>
<div class="page wide"><section style="left:0" class="panel">
<h3 style="font-size:16pt;letter-spacing:3pt;margin-top:60mm"><i>Start small. Stay
with it. Share the work.</i></h3></section>
<section style="left:99mm;font-size:12pt" class="panel"><h2>Look after a spring</h2>
<p>Support one spring for 750 crowns a year.</p><p>Your gift helps pay for:</p>
<ul class="drawn"><li>Stone and sand</li><li>Willow cuttings</li>
<li>Tools for the caretaker</li></ul>
<p>Every gift is an investment in:</p><b><div data-block>CLEAN WATER</div>
<div data-block>STRONG SCHOOLS</div><div data-block>HEALTHY FORESTS</div>
<div data-block>SHARED WORK</div></b></section>
<section style="left:198mm;text-align:center" class="panel"><p
style="margin-top:50mm">Write to us</p><p>springs@example.test</p>
<p>www.example.test/springs</p></section></div>""",
        "A4 landscape",
        """.panel { position:absolute; top:0; width:99mm; height:209mm; padding:9mm }
.cover h1 { color:#fff; text-align:right; margin-top:90mm; font-size:28pt }
.spread { letter-spacing:2.5pt; font-size:11pt; text-align:center }
.drawn { list-style:none } .drawn li { position:relative }
.drawn li::before { content:""; position:absolute; left:-4mm; top:.5em; width:3pt;
height:3pt; border-radius:50%; background:#222 }""",
    ),
    # A title across the page, two columns, then a wide table between two column sets.
    "paper": page(
        f"""<div class="page a4"><h1 style="text-align:center">Measuring spring flow with
school volunteers</h1><p style="text-align:center">A short report from the valley
office</p><div class="two"><h2>1. Background</h2><p>{WATER}</p><p>{SEEDS}</p>
<h2>2. Method</h2><p>{RADIO}</p><p>{TRAIL}</p></div>
<table class="full"><tr><th>Village</th><th>Flow in winter</th><th>Flow in summer</th>
<th>Caretaker trained</th></tr><tr><td>Upper Mill</td><td>12 litres</td><td>31
litres</td><td>Yes</td></tr><tr><td>Lower Mill</td><td>9 litres</td><td>24 litres</td>
<td>No</td></tr><tr><td>Stone Bridge</td><td>17 litres</td><td>40 litres</td>
<td>Yes</td></tr></table><div class="two"><h2>3. Results</h2><p>{BOOKS}</p>
<h2>4. Limits</h2><p>{KITCHEN}</p></div></div>""",
        style=""".two { columns:2; column-gap:7mm; text-align:justify; hyphens:none;
margin-bottom:5mm } .two h2 { margin-top:0 } .full { width:100% }
.full td, .full th { border:.5pt solid #444; padding:1.2mm 2mm }""",
    ),
    "newsletter": page(
        f"""<div class="page a4"><h1 style="font-size:34pt">Valley News</h1>
<p>Autumn issue for volunteers and schools</p><div class="grid">
<article style="grid-column:1/3"><h2>Springs recover after two winters</h2>
<div style="columns:2;column-gap:6mm"><p>{WATER}</p><p>{SEEDS}</p></div></article>
<aside style="background:#eee;padding:3mm"><h3>Dates to keep</h3><ul><li>3 October: tool
check</li><li>17 October: trail day</li><li>2 November: book exchange</li></ul></aside>
<article><h3>Library on the road</h3><p>{BOOKS}</p></article>
<article><h3>Radio rules</h3><p>{RADIO}</p></article>
<article><h3>In the kitchen</h3><p>{KITCHEN}</p></article></div></div>""",
        style=""".grid { display:grid; grid-template-columns:1fr 1fr 1fr; gap:7mm }
article p, aside { font-size:9.5pt }""",
    ),
    # Cards in rows: each card must stay whole.
    "cards": page(
        f"""<div class="page wide"><h1>Ways to help</h1><div class="cards">
<div><h3>Springs</h3><p>{WATER}</p></div><div><h3>Trails</h3><p>{TRAIL}</p></div>
<div><h3>Library</h3><p>{BOOKS}</p></div><div><h3>Seed store</h3><p>{SEEDS}</p></div>
<div><h3>Radio</h3><p>{RADIO}</p></div><div><h3>Kitchen</h3><p>{KITCHEN}</p></div>
</div></div>""",
        "A4 landscape",
        """.cards { display:grid; grid-template-columns:repeat(3,1fr); gap:8mm }
.cards div { border:1pt solid #999; border-radius:3mm; padding:4mm } h3 { margin:0 }""",
    ),
    "sidebar": page(
        f"""<div class="page a4" style="display:grid;grid-template-columns:52mm 1fr;
gap:9mm"><aside><h3>Contact</h3><p>Valley office</p><p>12 Mill Road</p>
<p>office@example.test</p><h3>Opening hours</h3><p>Monday to Thursday</p><p>09:00 to
16:30</p><h3>Languages</h3><p>English and sign language</p></aside><main><h1>Volunteer
handbook</h1><h2>Trail work</h2><p>{TRAIL}</p><p>{RADIO}</p><h2>Books and seeds</h2>
<p>{BOOKS}</p><p>{SEEDS}</p><h2>Meals</h2><p>{KITCHEN}</p></main></div>"""
    ),
    "slides": page(
        "".join(
            f"""<div class="page wide" style="font-family:Arial,sans-serif;
font-size:16pt"><h1 style="font-size:32pt">{title}</h1><div style="display:grid;
grid-template-columns:1fr 1fr;gap:16mm"><div><h2 style="font-size:20pt">{a}</h2><ul>{
                "".join(f"<li>{item}</li>" for item in left)
            }</ul></div><div><h2 style="font-size:20pt">{b}</h2><ul>{
                "".join(f"<li>{item}</li>" for item in right)
            }</ul></div></div></div>"""
            for title, a, left, b, right in (
                (
                    "Before the trail day",
                    "Bring",
                    ["Gloves and boots", "Two litres of water", "A charged torch"],
                    "Leave at home",
                    ["Pets of any kind", "Glass bottles", "Loud speakers"],
                ),
                (
                    "During the trail day",
                    "Leaders",
                    [
                        "Count the group every hour and write the number in the log",
                        "Keep the first aid kit in reach",
                    ],
                    "Volunteers",
                    [
                        "Stay where the leader can see you",
                        "Report loose stones at once, even small ones near the path",
                    ],
                ),
            )
        ),
        "A4 landscape",
    ),
    # Numbers hanging to the left of the text must not become a column.
    "rules": page(
        """<div class="page a4"><h1>Rules of the tool store</h1><h2>Borrowing</h2>
<div class="rule" data-block><span>1.</span><div>A member may borrow two tools at a time
and must return them within ten days, unless the store keeper agrees in writing to a
longer period.</div></div><div class="rule" data-block><span>2.</span><div>A tool that is
late by more than a week is asked for by telephone.</div></div>
<div class="rule" data-block><span>3.</span><div>The member pays for a tool that is lost,
at the price in the store list, but never for ordinary wear.</div></div>
<h2>Safety</h2><div class="rule" data-block><span>4.</span><div>Saws and axes are carried
with their covers on, both on the road and inside the store.</div></div>
<div class="rule" data-block><span>5.</span><div>The store keeper may refuse to lend a
tool to anyone who has not been shown how to use it.</div></div></div>""",
        style=""".rule { display:grid; grid-template-columns:14mm 1fr; margin:0 0 3mm 4mm }
.rule div { text-align:justify }""",
    ),
    "plain_table": page(
        f"""<div class="page a4"><h1>Workshop list</h1><p>{KITCHEN}</p>
<table><tr><th>Workshop</th><th>Day</th><th>Places</th><th>Teacher</th></tr>
<tr><td>Stone walls</td><td>Monday</td><td>14</td><td>R. Alder</td></tr>
<tr><td>Basket weaving</td><td>Tuesday</td><td>10</td><td>T. Hazel</td></tr>
<tr><td>Bread oven</td><td>Thursday</td><td>8</td><td>M. Birch</td></tr>
<tr><td>Bee keeping</td><td>Friday</td><td>12</td><td>S. Rowan</td></tr></table>
<p>{RADIO}</p></div>"""
    ),
    # Cells of several lines, told apart by space only.
    "wrapped_table": page(
        """<div class="page a4"><h1>Who does what</h1><table style="width:100%">
<tr><th style="width:38mm">Role</th><th style="width:70mm">Duties</th><th>Reports to</th>
</tr><tr><td>Store keeper</td><td>Lends the tools, checks every item when it comes back
and keeps the list of repairs up to date</td><td>The valley office, once a month</td></tr>
<tr><td>Trail leader</td><td>Plans the route, counts the group and decides when the work
has to stop</td><td>The safety officer on the same day</td></tr><tr><td>Caretaker</td>
<td>Measures the flow of one spring and clears leaves from the channel</td><td>The water
team every quarter</td></tr><tr><td>Librarian</td><td>Packs the travelling box, mends
torn pages and orders new titles</td><td>The head teachers of the nine schools</td></tr>
</table></div>""",
        style="td, th { padding:2.6mm 6mm 2.6mm 0 }",
    ),
    "table_in_columns": page(
        f"""<div class="page a4"><h1>Price guide</h1><div style="columns:2;
column-gap:9mm"><h2>Hire of rooms</h2><p>{KITCHEN}</p><table class="ruled"><tr>
<th>Room</th><th>Half day</th></tr><tr><td>Mill hall</td><td>240 crowns</td></tr>
<tr><td>Loft</td><td>95 crowns</td></tr><tr><td>Garden room</td><td>130 crowns</td></tr>
</table><p>{SEEDS}</p><h2>Hire of tools</h2><p>{TRAIL}</p><table class="ruled"><tr>
<th>Tool</th><th>Per day</th></tr><tr><td>Barrow</td><td>15 crowns</td></tr><tr>
<td>Ladder</td><td>22 crowns</td></tr></table><p>{RADIO}</p></div></div>""",
        style=""".ruled td, .ruled th { border:.5pt solid #444; padding:1.2mm 3mm }
table { break-inside:avoid }""",
    ),
    "form": page(
        """<div class="page a4"><h1>Grant summary</h1><table style="width:100%">
<tr><td style="width:60mm"><b>Name of the grant</b></td><td>Small Springs Fund</td></tr>
<tr><td><b>Largest amount</b></td><td>4,800 crowns</td></tr><tr><td><b>Who may
apply</b></td><td>Schools and village groups</td></tr><tr><td><b>Last day to
apply</b></td><td>28 February 2032</td></tr><tr><td><b>Time to decide</b></td><td>Six
weeks</td></tr></table></div>"""
    ),
    "faq": page(
        f"""<div class="page a4"><h1>Questions and answers</h1><div style="columns:2;
column-gap:10mm"><h3>Who can join a trail team?</h3><p>{TRAIL}</p>
<h3>How long can I keep a book?</h3><p>{BOOKS}</p><h3>What happens if a call is
missed?</h3><p>{RADIO}</p><h3>Are meals free?</h3><p>{KITCHEN}</p></div></div>"""
    ),
    "poster": page(
        """<div class="page a4" style="text-align:center;font-family:Arial,sans-serif">
<h1 style="font-size:44pt;margin-top:20mm">Spring Festival at the Old Mill</h1>
<p style="font-size:20pt">Saturday 9 May, from ten until six</p>
<p style="font-size:14pt">Music, bread and a guided walk to the upper springs. Children
under twelve come free.</p><h2 style="font-size:20pt">Bring a cup</h2>
<p style="font-size:14pt">Water is served from the spring, and there are no paper
cups.</p></div>""",
    ),
    # A wide table printed sideways on an upright page.
    "sideways": page(
        """<div class="page a4"><h1>Yearly plan</h1><p>The table on the next page is
printed sideways.</p></div><div class="page a4"><div style="position:absolute;left:25mm;
top:270mm;width:240mm;transform-origin:0 0;transform:rotate(-90deg)"><h2>Work by
season</h2><table class="ruled"><tr><th>Season</th><th>Springs</th><th>Trails</th>
<th>Library</th></tr><tr><td>Winter</td><td>Measure the flow</td><td>Closed</td><td>Mend
books</td></tr><tr><td>Spring</td><td>Plant willow</td><td>Repair steps</td><td>Visit
schools</td></tr><tr><td>Summer</td><td>Test the water</td><td>Cut grass</td><td>Count
stock</td></tr></table></div></div>""",
        style=".ruled td, .ruled th { border:.5pt solid #444; padding:2mm 4mm }",
    ),
    "single_column": page(
        f"""<div class="page a4" style="text-align:justify;padding:25mm 45mm"><h1>Seed
store guide</h1><h2>Storage</h2><p>{SEEDS}</p><ol><li>Check the label before you open a
packet.</li><li>Close the lid of the box after use, because damp air spoils the seed
within days.</li><li>Write the amount you took in the book.</li></ol><h2>Lending</h2>
<p>{BOOKS}</p><p>{TRAIL}</p><h2>Contact by radio</h2><p>{RADIO}</p><p>{WATER}</p></div>"""
    ),
    # Headers, footers and page numbers around two columns on several pages.
    "report": page(
        "".join(
            f"""<div class="page a4"><div class="head">Valley office<span>Annual report
2031</span></div><div style="columns:2;column-gap:8mm"><h2>{title}</h2><p>{first}</p>
<p>{second}</p><h3>{small}</h3><p>{third}</p></div><div class="foot">Page {number} of
3</div></div>"""
            for number, (title, first, second, small, third) in enumerate(
                (
                    ("Springs", WATER, SEEDS, "Radio checks", RADIO),
                    ("Trails", TRAIL, KITCHEN, "Books on tour", BOOKS),
                    ("Stores", SEEDS, RADIO, "Shared meals", KITCHEN),
                ),
                start=1,
            )
        ),
        style=""".head { position:absolute; top:9mm; left:18mm; right:18mm;
font-size:8.5pt } .head span { float:right } .foot { position:absolute; bottom:9mm;
left:0; right:0; text-align:center; font-size:8.5pt }""",
    ),
    # The layouts below were added after the reader was finished, to test it on pages
    # nobody had tuned it for.
    "side_titles": page(
        "<div class='page a4'><h1>Code of the trail team</h1>"
        + "".join(
            f"<div class='pair' data-block><b>{name}</b><div>{text}</div></div>"
            for name, text in (
                ("Purpose", TRAIL),
                ("Safety", RADIO),
                ("Tools", SEEDS),
                ("Food", KITCHEN),
            )
        )
        + "</div>",
        style=""".pair { display:grid; grid-template-columns:38mm 1fr; gap:6mm;
margin-bottom:6mm }""",
    ),
    "quote_between": page(
        f"""<div class="page a4"><h1>A year at the springs</h1><div style="display:grid;
grid-template-columns:1fr 1fr;gap:5mm 8mm;text-align:justify"><div><p>{WATER}</p>
<p>{SEEDS}</p></div><div><p>{TRAIL}</p><p>{RADIO}</p></div></div>
<p style="font-size:17pt;text-align:center;margin:8mm 15mm"><i>The water came back before
the birds did.</i></p><div style="display:grid;grid-template-columns:1fr 1fr;gap:8mm;
text-align:justify"><div><h2 style="margin-top:0">Books on the road</h2><p>{BOOKS}</p>
</div><div><h2 style="margin-top:0">Meals for all</h2><p>{KITCHEN}</p></div></div></div>"""
    ),
    "narrow_columns": page(
        f"""<div class="page a4" style="padding:12mm"><h1>Bulletin</h1><div
style="columns:3;column-gap:4.5mm;text-align:justify;font-size:9pt"><h3>Springs</h3>
<p>{WATER}</p><h3>Seeds</h3><p>{SEEDS}</p><h3>Trails</h3><p>{TRAIL}</p><h3>Books</h3>
<p>{BOOKS}</p><h3>Radio</h3><p>{RADIO}</p><h3>Food</h3><p>{KITCHEN}</p></div></div>"""
    ),
    "directory": page(
        "<div class='page a4'><h1>People to call</h1><div style='display:grid;"
        "grid-template-columns:repeat(3,1fr);gap:9mm'>"
        + "".join(
            f"<div><h3>{role}</h3><p>{name}</p><p>{room}</p><p>{mail}</p></div>"
            for role, name, room, mail in (
                (
                    "Store keeper",
                    "Robin Alder",
                    "Room 4, Mill hall",
                    "store@example.test",
                ),
                (
                    "Trail leader",
                    "Toni Hazel",
                    "Room 7, Mill hall",
                    "trail@example.test",
                ),
                ("Librarian", "Max Birch", "The travelling van", "books@example.test"),
                ("Cook", "Sam Rowan", "Kitchen, ground floor", "food@example.test"),
                ("Caretaker", "Kim Willow", "Upper spring hut", "water@example.test"),
                ("Radio desk", "Jo Aspen", "Tower, second floor", "radio@example.test"),
            )
        )
        + "</div></div>"
    ),
    "timetable": page(
        """<div class="page wide"><h1>Week of the festival</h1><table style="width:100%">
<tr><th>Time</th><th>Monday</th><th>Tuesday</th><th>Wednesday</th><th>Thursday</th></tr>
<tr><td>09:00</td><td>Opening walk</td><td>Stone walls</td><td>Seed exchange</td>
<td>Radio practice</td></tr><tr><td>11:00</td><td>Water test</td><td>Bread oven</td>
<td>Book repair</td><td>First aid</td></tr><tr><td>14:00</td><td>Trail work</td><td>Bee
keeping</td><td>Trail work</td><td>Closing meal</td></tr><tr><td>16:00</td><td>Music</td>
<td>Story hour</td><td>Music</td><td>Clean up</td></tr></table></div>""",
        "A4 landscape",
    ),
    "numbers": page(
        f"""<div class="page wide" style="font-family:Arial,sans-serif"><h1>The year in
numbers</h1><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10mm;
text-align:center;margin:10mm 0"><div data-block><b style="font-size:30pt">90</b><br>
springs protected</div><div data-block><b style="font-size:30pt">412</b><br>volunteers
trained</div><div data-block><b style="font-size:30pt">37</b><br>trails repaired</div>
<div data-block><b style="font-size:30pt">9</b><br>schools visited</div></div>
<div style="columns:2;column-gap:12mm"><p>{WATER}</p><p>{TRAIL}</p></div></div>""",
        "A4 landscape",
    ),
    "checklist_boxes": page(
        """<div class="page a4"><h1>Before you leave</h1><div style="display:grid;
grid-template-columns:1fr 1fr;gap:10mm"><div><h2>In your bag</h2><ul class="boxes"><li>
Water for the whole day and a small snack</li><li>A dry pair of socks</li><li>The map of
the valley</li></ul></div><div><h2>At the office</h2><ul class="boxes"><li>Sign the list
by the door</li><li>Take one radio for each group and test it</li><li>Tell the desk when
you plan to return</li></ul></div></div></div>""",
        style=""".boxes { list-style:none; padding-left:8mm } .boxes li { position:relative;
margin-bottom:2mm } .boxes li::before { content:""; position:absolute; left:-7mm;
top:.25em; width:7pt; height:7pt; border:.8pt solid #222 }""",
    ),
    "background_box": page(
        f"""<div class="page a4" style="background:#f3efe2"><div style="background:#345;
color:#fff;padding:8mm;margin:-18mm -18mm 8mm"><h1>Spring care</h1><p>For caretakers and
school groups</p></div><div style="display:grid;grid-template-columns:2fr 1fr;gap:8mm">
<div><h2>Every month</h2><p>{WATER}</p><p>{RADIO}</p><h2>Every year</h2><p>{SEEDS}</p>
</div><div style="background:#fff;border:1pt solid #345;padding:4mm"><h3>Call us
first</h3><p>If the water smells or changes colour, close the tap and ring the water
team.</p><ul><li>Day: 555 0140</li><li>Night: 555 0199</li></ul></div></div></div>"""
    ),
}

# What a reader should find: blocks in order, each with its nearest heading.
CORRECT = """() => {
  const plain = (node) => node.innerText.replace(/\\s+/g, " ").trim();
  const items = []; let heading = null, parent = null;
  for (const node of document.querySelectorAll(
    "h1, h2, h3, p, li, tr, [data-block], .head, .foot")) {
    if (node.closest("[data-block]") && !node.matches("[data-block]")) continue;
    const text = plain(node);
    if (/^H[123]$/.test(node.tagName)) { heading = text; parent = node.parentElement;
      items.push({ kind: "heading", text }); continue; }
    if (node.matches(".head, .foot")) { items.push({ kind: "margin", text }); continue; }
    const near = parent && parent.contains(node) ? heading : null;
    if (node.tagName === "TR") items.push({ kind: "row", heading: near,
      cells: [...node.cells].map(plain) });
    else items.push({ kind: node.tagName === "LI" ? "item" : "text", text,
      heading: near });
  }
  return items;
}"""


def normal(text: str) -> str:
    """Compare words only: spacing and line-end marks may differ."""
    return re.sub(r"[^a-z0-9@.]+", " ", clean(text).casefold()).strip()


async def make(only: list[str]) -> None:
    from playwright.async_api import async_playwright

    FOLDER.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        tab = await browser.new_page()
        for name in only or LAYOUTS:
            await tab.set_content(LAYOUTS[name])
            correct = await tab.evaluate(CORRECT)
            await tab.pdf(
                path=FOLDER / f"{name}.pdf",
                prefer_css_page_size=True,
                tagged=False,
                print_background=True,
            )
            (FOLDER / f"{name}.json").write_text(
                json.dumps(correct, indent=1, ensure_ascii=False) + "\n", "utf-8"
            )
        await browser.close()


def check(name: str) -> tuple[dict[str, tuple[int, int]], list[str]]:
    """How much of one layout was read correctly, and what was not."""
    correct = json.loads((FOLDER / f"{name}.json").read_text("utf-8"))
    sections = build_sections(
        name, read_pdf((FOLDER / f"{name}.pdf").read_bytes()).blocks
    )
    sections = [
        item for item in sections if item.headings[:1] != ["Contents of this document"]
    ]
    bodies = [normal(item.content) for item in sections]
    names = [normal(" ".join(item.headings)) for item in sections]
    lines = [normal(line) for item in sections for line in item.content.split("\n")]
    counts = {key: [0, 0] for key in ("words", "whole", "heading", "row", "margin")}
    wrong: list[str] = []

    def record(key: str, good: bool, label: str) -> None:
        counts[key][0] += good
        counts[key][1] += 1
        if not good:
            wrong.append(f"{key}: {label[:90]}")

    read = Counter(word for body in bodies + names for word in body.split())
    for item in correct:
        written = " ".join([item.get("text", ""), *item.get("cells", ())])
        if item["kind"] != "margin":
            missing = [word for word in normal(written).split() if not read[word]]
            record("words", not missing, f"missing {missing}")
        if item["kind"] == "row":
            cells = [normal(cell) for cell in item["cells"]]
            good = any(" ".join(filter(None, cells)) in line for line in lines)
            record("row", good, " | ".join(item["cells"]))
            continue
        text = normal(item["text"])
        if item["kind"] == "margin":
            record("margin", not any(text in body for body in bodies), text)
            continue
        if item["kind"] == "heading":
            record(
                "whole",
                any(text in n for n in names) or any(text in b for b in bodies),
                text,
            )
            continue
        places = [index for index, body in enumerate(bodies) if text in body]
        # A list item or paragraph must also end where it ends.
        if item["kind"] == "item":
            places = [
                index
                for index, section in enumerate(sections)
                if any(
                    text in (normal(line), re.sub(r"^\d+\. ", "", normal(line)))
                    for line in section.content.split("\n")
                )
            ]
        # A short line in large letters may be read as a title.
        places = places or [i for i, name in enumerate(names) if text in name]
        record("whole", bool(places), text)
        if item["heading"] and places:
            wanted = normal(item["heading"])
            record(
                "heading",
                any(wanted in names[i] or wanted in bodies[i] for i in places),
                f"{item['heading']} <- {text}",
            )
    return {key: (good, total) for key, (good, total) in counts.items()}, wrong


def score(only: list[str], *, details: bool) -> None:
    totals: dict[str, list[int]] = {}
    for name in only or LAYOUTS:
        counts, wrong = check(name)
        for key, (good, total) in counts.items():
            sums = totals.setdefault(key, [0, 0])
            sums[0] += good
            sums[1] += total
        print(f"{name:18}", *(f"{k} {g}/{t}" for k, (g, t) in counts.items() if t))
        for item in wrong if details else ():
            print("    ", item)
    print("TOTAL", *(f"{key} {good}/{total}" for key, (good, total) in totals.items()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("make", "score"))
    parser.add_argument("layouts", nargs="*")
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    if args.action == "make":
        asyncio.run(make(args.layouts))
    else:
        score(args.layouts, details=args.details)


if __name__ == "__main__":
    main()

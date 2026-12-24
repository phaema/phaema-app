# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build website pages from documents in the procurement pack.

    python3 website/build.py       # builds these with the home page

Each page is made from the Markdown document, so the website and the procurement pack always say the same. Edit the
document in docs/procurement/, then rebuild. Needs the Markdown package (in requirements.txt).
"""
import html
import re
from pathlib import Path

import markdown
from build_docs import PAGE, contents

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PACK = REPO / "docs" / "procurement"
GITHUB = "https://github.com/phaema/phaema-app/blob/main/"

PAGES = [
    # page, document, title on the page, one-line description
    ("merging-councils", "local-government-reorganisation.md", "PHAEMA and local government reorganisation",
     "Where PHAEMA fits in before and after vesting day, and how to bring two estates' records together."),
    ("corporate-landlord", "corporate-landlord-model.md", "PHAEMA and the corporate landlord model",
     "One estate record, with each department as an occupier of the council's buildings."),
]

# The corporate landlord document's diagram, drawn for the website. DIAGRAM_WORDS is what the document's own diagram
# says: if it changes there, the build stops until this drawing is changed to match.
DIAGRAM_WORDS = [
    "Department liaison<br/>headcount and occupancy counts<br/>repair reports<br/>space requests<br/>April confirmation",
    "Managing surveyor<br/>(corporate landlord team)<br/>each item arrives on their<br/>dashboard to check, answer<br/>"
    "or deal with",
    "Figures checked", "Space request case", "Repair job raised",
    "reply, progress and target shown on the department's own page",
]
DIAGRAM = """<figure class="flow">
<div class="flow__steps">
<div class="flow__box"><strong>Department liaison</strong><ul><li>Headcount and occupancy counts</li><li>Repair reports</li>
<li>Space requests</li><li>April confirmation</li></ul></div>
<p class="flow__arrow">sends</p>
<div class="flow__box"><strong>Managing surveyor</strong><p>In the corporate landlord team. Each item arrives on their dashboard
to check, answer or deal with.</p></div>
<p class="flow__arrow">leads to</p>
<div class="flow__box"><ul class="flow__results"><li>Figures checked</li><li>Space request case</li><li>Repair job raised</li></ul></div>
</div>
<p class="flow__back">The reply, progress and target are shown on the department's own page</p>
<figcaption>How a department's figures, reports and requests reach the corporate landlord, and how the answer comes
back.</figcaption>
</figure>"""

STYLE = """
.flow__steps { display:grid; grid-template-columns:minmax(0,1.1fr) auto minmax(0,1.1fr) auto minmax(0,1fr); gap:10px; align-items:center; }
.flow__box { background:var(--tint); border:1px solid var(--line); border-top:4px solid var(--survey); border-radius:6px; padding:14px 16px; font-size:.95rem; align-self:stretch; }
.flow__box p { margin:.4em 0 0; } .flow__box ul { margin:.4em 0 0; padding-left:1.1em; }
.flow__box .flow__results { list-style:none; padding:0; margin:0; display:grid; gap:8px; font-weight:700; }
.flow__arrow { margin:0; color:var(--muted); font-size:.85rem; text-align:center; }
.flow__arrow::after { content:"\\2192" / ""; display:block; font-size:1.5rem; line-height:1; color:var(--survey); }
.flow__back { margin:10px 0 0; max-width:none; text-align:center; border:2px dashed var(--survey); border-radius:6px; padding:8px 12px; font-size:.95rem; }
.flow__back::before { content:"\\2190" / ""; color:var(--survey); font-size:1.3rem; line-height:1; margin-right:.5em; }
@media (max-width:700px) { .flow__steps { grid-template-columns:minmax(0,1fr); }
  .flow__arrow::after { content:"\\2193" / ""; } .flow__back::before { content:"\\2191" / ""; } }
</style>"""


def reviewed(document):
    """When the document was last reviewed, from document control."""
    for line in (PACK / "document-control.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("|") and f"({document})" in line:
            return re.findall(r"\d{1,2} [A-Z][a-z]+ \d{4}", line)[-1]
    raise SystemExit(f"{document} is not in document-control.md")


def web_link(target, pages):
    """Where a link in the document goes from the website."""
    if target.startswith("https://phaema.co.uk/"):
        return "index.html" + target.removeprefix("https://phaema.co.uk/")
    if target.startswith(("http", "mailto:", "#")):
        return target
    path, hash_, part = target.partition("#")
    if path in pages:
        return f"{pages[path]}.html{hash_}{part}"
    file = (PACK / path).resolve()
    if not file.exists():
        raise SystemExit(f"The link to {target} goes nowhere")
    return GITHUB + file.relative_to(REPO).as_posix() + hash_ + part


def draw(match):
    words = re.findall(r'"([^"]+)"', match.group(1))
    if words != DIAGRAM_WORDS:
        raise SystemExit("The corporate landlord diagram has changed: update DIAGRAM and DIAGRAM_WORDS in build_pages.py")
    return DIAGRAM


def build():
    pages = {document: page for page, document, _, _ in PAGES}
    # The shared template is written for pages in docs/, one folder down.
    template = PAGE.replace('"../', '"').replace('href="user-manual.html"', 'href="docs/user-manual.html"')
    for old, new in (
        ('<a href="index.html#resources" aria-current="page">', '<a href="index.html#resources">'),
        ('<a href="index.html#councils">For councils</a></li><li><a href="index.html#capabilities">What it does</a></li>\n',
         '<a href="index.html#councils" aria-current="page">For councils</a></li><li>'
         '<a href="index.html#capabilities">What it does</a></li>\n'),
        ('<p class="eyebrow"><a href="index.html#resources">Resources</a></p>',
         '<p class="eyebrow"><a href="index.html#councils">For councils</a></p>'),
        ('<a class="button" href="{slug}.pdf" download>Download PDF</a>',
         f'<a href="{GITHUB}docs/procurement/README.md">Part of the procurement and assurance pack</a>'),
        ("Screenshots show fictional demonstration data. Questions or corrections:", "Questions or corrections:"),
        ("PHAEMA is free software under the GNU Affero General Public License v3.0. Screenshots show fictional "
         "demonstration data.", "PHAEMA is free software under the GNU Affero General Public License v3.0."),
    ):
        if template.count(old) != 1:
            raise SystemExit(f"The template in build_docs.py has changed: {old[:60]}")
        template = template.replace(old, new)

    for page, document, title, description in PAGES:
        text = (PACK / document).read_text(encoding="utf-8")
        text = re.sub(r"\A# .*\n", "", text)
        text = re.sub(r"```mermaid\n(.*?)```", draw, text, flags=re.S)
        body = markdown.markdown(text, extensions=["tables", "toc", "md_in_html"])
        body = re.sub(r'href="([^"]+)"', lambda m: f'href="{html.escape(web_link(html.unescape(m[1]), pages))}"', body)
        body = body.replace("<table>", '<div class="table" tabindex="0"><table>').replace("</table>", "</table></div>")
        body = body.replace("<th>", '<th scope="col">')
        out = template.format(title=html.escape(title), description=html.escape(description), slug=page, body=body,
                              contents=contents(body), updated=f"<span>Updated {reviewed(document)}</span>")
        out = out.replace("</style>", STYLE.strip("\n"), 1)
        (HERE / f"{page}.html").write_text(out, encoding="utf-8")
        print(f"Wrote {HERE / page}.html")

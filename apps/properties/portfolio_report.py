# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portfolio report: for a portfolio manager to take to the departments the portfolio serves. Word and Excel.

Written in the document library's simple markup (apps/documents/render.py), like the property report."""
import io

from .report import _date, _head, _money, _name, _row, _table


def _place(event):
    return ", ".join(f"{p.reference} {p.name}" for p in list(event.lease.properties.all())[:3])


def _count(n):
    return "1 agreement" if n == 1 else f"{n} agreements"


def facts(p):
    """The figures at the top of the page, the Word report and the spreadsheet."""
    f = p.portfolio
    rows = [("Portfolio manager", _name(f.manager) or "Not set"), ("Deputy", _name(f.deputy)),
            ("Departments served", ", ".join(d.name for d in p.departments)),
            ("Properties", f"{len(p.properties)}, {p.vacant} vacant"),
            ("Let by the council", f"{_count(p.lettings)}, {_money(p.rent)} a year" if p.lettings else "None")]
    if p.held:
        rows.append(("Held by the council", _count(p.held)
                     + (f", {_money(p.paid)} a year" if p.paid is not None else "")))
    if p.arrears is not None:
        rows.append(("Rent overdue", f"{_money(p.arrears['total'])} on {_count(p.arrears['count'])}" if p.arrears["count"] else "None"))
    if p.certificates is not None and p.certificates["total"]:
        c = p.certificates
        rows.append(("Certificates", f"{c['valid']} of {c['total']} in date with nothing outstanding"))
    if p.energy is not None:
        rows.append((f"Energy, {p.energy.label}", f"{p.energy.kwh:,.0f} kWh, {p.energy.total:,.1f} tonnes of CO2e"))
    return [(k, v) for k, v in rows if v]


def build(p, user=None):
    out = [f"# Portfolio report: {p.portfolio.name}", "",
           f"Prepared {_date(p.today)}" + (f" by {_name(user)}" if user else "") + ".", ""]
    out += _table(facts(p)) + [""]
    if p.requests or p.reports:
        out += ["# Requests from departments", "", _head("Department", "Request", "Property", "Received", "Being dealt with by")]
        out += [_row(c.occupier.name, c.title, c.property.name if c.property else "", _date(c.received_on), _name(c.owner))
                for c in p.requests]
        out += [_row(r.occupier.name, f"Repair: {r.description[:80]}", r.property.name, _date(r.created_at.date()),
                     _name(r.property.managing_surveyor)) for r in p.reports] + [""]
    out += ["# Key dates in the next year", ""]
    if p.dates:
        out += [_head("Date", "Event", "Agreement", "Property")]
        out += [_row(_date(e.due_date) + (" (overdue)" if e.due_date < p.today else ""), e.display_title,
                     f"{e.lease.reference} {e.lease.counterparty.name}", _place(e)) for e in p.dates] + [""]
    else:
        out += ["None.", ""]
    out += ["# Open cases", ""]
    if p.cases:
        out += [_head("Case", "Type", "Property", "Target", "Owner")]
        out += [_row(f"{c.display_reference} {c.title}", c.case_type.name, c.property.name if c.property else "",
                     _date(c.target_date), _name(c.owner)) for c in p.cases] + [""]
    else:
        out += ["None.", ""]
    if p.jobs:
        out += ["# Open repairs", "", _head("Repair", "Property", "Priority", "Target")]
        out += [_row(j.title, j.property.name, j.get_priority_display(), _date(j.target_date)) for j in p.jobs] + [""]
    if p.problems:
        out += ["# Certificates needing attention", "", _head("Property", "Certificate", "Position")]
        out += [_row(r.property.name, r.kind.name, s[1]) for r, s in p.problems] + [""]
    if p.projects:
        out += ["# Projects", "", _head("Project", "Lead")]
        out += [_row(str(x), _name(x.lead)) for x in p.projects] + [""]
    out += ["# Properties", "", _head("Reference", "Name", "Occupation", "Managing surveyor")]
    out += [_row(x.reference, x.name, x.get_occupation_display(), _name(x.managing_surveyor)) for x in p.properties
            if x.parent is None or x.managing_surveyor_id or x.portfolio_id != x.parent.portfolio_id]
    return "\n".join(out)


def to_xlsx(p):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    from apps.reports.export import _clean

    wb = Workbook()
    bold = Font(bold=True)

    def sheet(title, headings, rows, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(headings)
        for cell in ws[1]:
            cell.font = bold
        for row in rows:
            ws.append([_clean(v) for v in row])
        for column in ws.columns:
            ws.column_dimensions[column[0].column_letter].width = min(
                60, max(12, *(len(str(c.value or "")) + 2 for c in column)))
        ws.freeze_panes = "A2"

    sheet("Summary", ["Portfolio report", p.portfolio.name], [("Prepared", p.today), *facts(p)], first=True)
    sheet("Work by person", ["Person", "Properties", "Open cases", "Open repairs", "Dates overdue"],
          [(_name(w.person) or "Not assigned", w.properties, w.cases, w.jobs, w.overdue) for w in p.workers])
    sheet("Properties", ["Reference", "Name", "Type", "Occupation", "Part of", "Managing surveyor"],
          [(x.reference, x.name, x.get_property_type_display(), x.get_occupation_display(),
            x.parent.reference if x.parent else "", _name(x.managing_surveyor)) for x in p.properties])
    sheet("Key dates", ["Date", "Event", "Agreement", "Other party", "Property", "Assigned to"],
          [(e.due_date, e.display_title, e.lease.reference, e.lease.counterparty.name, _place(e), _name(e.assigned_to))
           for e in p.dates])
    sheet("Open cases", ["Case", "Title", "Type", "Property", "Received", "Target", "Owner"],
          [(c.display_reference, c.title, c.case_type.name, c.property.reference if c.property else "", c.received_on,
            c.target_date, _name(c.owner)) for c in p.cases])
    if p.jobs is not None:
        sheet("Open repairs", ["Repair", "Title", "Property", "Priority", "Status", "Target", "Owner"],
              [(j.reference, j.title, j.property.reference, j.get_priority_display(), j.get_status_display(),
                j.target_date, _name(j.owner)) for j in p.jobs])
    if p.certificates is not None:
        sheet("Certificates", ["Property", "Name", "Certificate", "Position"],
              [(r.property.reference, r.property.name, r.kind.name, s[1]) for r, s in p.problems])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()

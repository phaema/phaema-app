# SPDX-License-Identifier: AGPL-3.0-or-later
"""What other systems rely on, written down so that a change to it cannot be merged unnoticed.

``build()`` describes the interfaces covered by docs/api-changes.md: the REST API, the map layers, open data, the
finance export and the health check. The agreed description is kept in docs/api-contract.json. A test compares the two,
and ``compare()`` says which differences would break a system already connected.

It sees names, types, choices, limits and order. It cannot see a change of meaning, such as a rent for a year becoming a
rent for a quarter: that still needs a person.
"""
import json
import re
from pathlib import Path

from django.conf import settings
from django.urls import reverse

PATH = Path(settings.BASE_DIR) / "docs" / "api-contract.json"
ABOUT = ("What other systems rely on. Made by 'python manage.py api_contract --update': do not edit by hand. "
         "See docs/api-changes.md.")
LINE = 118


# ---------------------------------------------------------------------------------------------- describing PHAEMA

def _name(ref):
    return ref.rsplit("/", 1)[-1]


def _describe(schema, components):
    """One field or parameter as a small dictionary: type, choices, limits and whether it may be empty."""
    found = {}
    parts = [schema, *schema.get("allOf", []), *schema.get("oneOf", [])]
    choices = []
    for part in parts:
        if part.get("maxLength") == 0:  # drf-spectacular's way of saying "or left blank"
            found["may be empty"] = True
            continue
        if "$ref" in part:
            target = components[_name(part["$ref"])]
            if "enum" not in target:
                found["type"] = _name(part["$ref"])
                continue
            part = target
        if "enum" in part:
            choices += part["enum"]
        if "type" in part:
            found["type"] = part["type"] + (f" ({part['format']})" if "format" in part else "")
        if "items" in part:
            found["type"] = f"list of {_describe(part['items'], components).get('type', 'anything')}"
        for key in ("maxLength", "minLength", "maximum", "minimum"):
            if key in part:
                found[key] = part[key]
        if "pattern" in part:
            digits = re.fullmatch(r"\^-\?\\d\{0,(\d+)\}(?:\(\?:\\\.\\d\{0,(\d+)\}\)\?)?\$", part["pattern"])
            if digits:
                found["digits"], found["decimals"] = int(digits[1]), int(digits[2] or 0)
            else:
                found["pattern"] = part["pattern"]
        for key, name in (("nullable", "may be null"), ("readOnly", "read only"), ("writeOnly", "write only"),
                          ("deprecated", "deprecated")):
            if part.get(key):
                found[name] = True
    if choices:
        if None in choices:
            found["may be null"] = True
        found["choices"] = sorted({str(c) for c in choices if c is not None})
    return found


def _body(content, components):
    return {kind: _describe(value.get("schema", {}), components).get("type", "anything")
            for kind, value in content.items()}


def _rest_api():
    from drf_spectacular.generators import SchemaGenerator

    schema = json.loads(json.dumps(SchemaGenerator().get_schema(request=None, public=True), default=str))
    components = schema["components"]["schemas"]
    addresses = {}
    for path, methods in schema["paths"].items():
        for method, operation in methods.items():
            entry = {"answers": {code: _body(r.get("content", {}), components)
                                 for code, r in operation["responses"].items()},
                     "sign in": sorted(name for way in operation.get("security", []) for name in way)}
            if operation.get("deprecated"):
                entry["deprecated"] = True
            if "requestBody" in operation:
                entry["accepts"] = _body(operation["requestBody"]["content"], components)
            entry["parameters"] = {
                p["name"]: {**_describe(p.get("schema", {}), components), "in": p["in"],
                            **({"required": True} if p.get("required") else {}),
                            **({"deprecated": True} if p.get("deprecated") else {})}
                for p in operation.get("parameters", [])}
            addresses[f"{method.upper()} {path}"] = entry
    records = {}
    for name, component in components.items():
        if "enum" in component:
            continue  # written out in each field that uses it
        required = component.get("required", [])
        records[name] = {field: {**_describe(value, components), **({"required": True} if field in required else {})}
                         for field, value in component.get("properties", {}).items()}
    sign_in = {name: {k: v for k, v in way.items() if k != "description"}
               for name, way in schema["components"]["securitySchemes"].items()}
    return {"addresses": addresses, "records": records, "sign in": sign_in}


def _map_layers():
    from apps.properties import ogc
    from apps.properties.models import Property

    example = Property(reference="EXAMPLE")
    example.gj = None
    return {
        "collections": sorted(ogc.COLLECTIONS), "filters": sorted(ogc.FILTERS),
        "co-ordinate systems": sorted(ogc.SRIDS),
        "properties": sorted(ogc._feature(example, ogc.CRS84, lambda p: "")["properties"]),
    }


def build():
    from apps.ledger import finance
    from apps.properties import opendata

    collection = "properties"
    return {
        "rest api": _rest_api(),
        "map layers": _map_layers(),
        "open data": {slug: {"formats": sorted(opendata.FORMATS), "columns": [list(c) for c in columns]}
                      for slug, (_title, _text, columns, _pick) in opendata.DATASETS.items()},
        "finance export": {"columns": [[c.label, c.type] for c in finance.COLUMNS]},
        "other addresses": {
            "map layers": reverse("ogc-landing"), "map layers, conformance": reverse("ogc-conformance"),
            "map layers, collections": reverse("ogc-collections"),
            "map layers, one collection": reverse("ogc-collection", args=[collection]),
            "map layers, items": reverse("ogc-items", args=[collection]),
            "map layers, one item": reverse("ogc-item", args=[collection, "EXAMPLE"]),
            "open data": reverse("open-data"),
            "open data, a dataset": reverse("open-data-file", args=["land-and-assets", "csv"]),
            "health check": reverse("health"), "health check, full": reverse("health-full"),
        },
    }


# ------------------------------------------------------------------------------------------------- the agreed file

def _dump(value, indent=0):
    """JSON with anything that fits on one line kept on one line, so a change shows as one line on GitHub."""
    short = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if not isinstance(value, (dict, list)) or not value or (indent >= 4 and len(short) + indent < LINE):
        return short
    pad = " " * (indent + 2)
    if isinstance(value, dict):
        rows = [f"{pad}{json.dumps(k, ensure_ascii=False)}: {_dump(v, indent + 2)}" for k, v in sorted(value.items())]
        return "{\n" + ",\n".join(rows) + "\n" + " " * indent + "}"
    return "[\n" + ",\n".join(pad + _dump(v, indent + 2) for v in value) + "\n" + " " * indent + "]"


def load(path=None):
    """The agreed description, and the breaking changes accepted so far."""
    data = json.loads((path or PATH).read_text(encoding="utf-8"))
    return data["interfaces"], data["accepted breaking changes"]


def save(interfaces, accepted, path=None):
    (path or PATH).write_text(_dump({"about": ABOUT, "interfaces": interfaces,
                                     "accepted breaking changes": accepted}) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------------------------- comparing the two

class _Differences:
    def __init__(self):
        self.breaking, self.safe = [], []

    def add(self, breaks, text):
        (self.breaking if breaks else self.safe).append(text)

    def names(self, old, new, where, what):
        """Names that were there before must still be there; returns the names in both."""
        for name in old:
            if name not in new:
                self.add(True, f"{where}: {what} {name} removed")
        for name in new:
            if name not in old:
                self.add(False, f"{where}: {what} {name} added")
        return [name for name in old if name in new]

    def field(self, old, new, where, sent=True):
        """One field or parameter. ``sent``: other systems may send it to PHAEMA."""
        for key in ("type", "pattern", "decimals", "in"):
            if old.get(key) != new.get(key):
                self.add(True, f"{where}: {key} changed from {old.get(key)} to {new.get(key)}")
        if "choices" in old or "choices" in new:
            if "choices" not in new:
                self.add(False, f"{where}: any value is now allowed")
            elif "choices" not in old:
                self.add(True, f"{where}: now limited to a list of choices")
            else:
                self.names(old["choices"], new["choices"], where, "choice")
        for key, tighter in (("maxLength", min), ("maximum", min), ("digits", min), ("minLength", max),
                             ("minimum", max)):
            a, b = old.get(key), new.get(key)
            if a != b:
                self.add(b is not None and (a is None or tighter(a, b) == b),
                         f"{where}: {key} changed from {a} to {b}")
        for key in ("may be null", "may be empty", "read only", "write only", "required", "deprecated"):
            a, b = bool(old.get(key)), bool(new.get(key))
            if a == b:
                continue
            breaks = {
                # an answer that was always filled can be empty, or a blank that was accepted is refused
                "may be null": b or (sent and not new.get("read only")),
                "may be empty": b or (sent and not new.get("read only")),
                "read only": b, "write only": b,
                "required": b if sent and not new.get("read only") else not b,
                "deprecated": False,
            }[key]
            self.add(breaks, f"{where}: {'now' if b else 'no longer'} {key}")

    def fields(self, old, new, where, what):
        for name in self.names(old, new, where, what):
            self.field(old[name], new[name], f"{where}: {what} {name}")
        for name in new:
            if name not in old and new[name].get("required") and not new[name].get("read only"):
                self.add(True, f"{where}: new {what} {name} must be sent")

    def same(self, old, new, where):
        for name in self.names(old, new, where, "entry"):
            if old[name] != new[name]:
                self.add(True, f"{where}: {name} changed from {old[name]} to {new[name]}")

    def columns(self, old, new, where):
        """Columns are read by position as well as by name, so new ones go at the end."""
        if new[:len(old)] != old:
            self.add(True, f"{where}: columns removed, renamed, reordered or added before the end")
        elif len(new) > len(old):
            self.add(False, f"{where}: columns added at the end: {', '.join(c[0] for c in new[len(old):])}")


def compare(old, new):
    """(breaking, safe): what changed from the description ``old`` to ``new``, in plain sentences."""
    d = _Differences()
    a, b = old["rest api"], new["rest api"]
    for name in d.names(a["addresses"], b["addresses"], "REST API", "address"):
        before, after, where = a["addresses"][name], b["addresses"][name], f"REST API: {name}"
        d.names(before["sign in"], after["sign in"], where, "way to sign in")
        d.same(before["answers"], after["answers"], f"{where}: answers")
        if "accepts" in before and "accepts" not in after:
            d.add(True, f"{where}: no longer accepts data")
        elif "accepts" not in before and "accepts" in after:
            d.add(False, f"{where}: now accepts data")
        d.same(before.get("accepts", {}), after.get("accepts", {}), f"{where}: accepts")
        d.fields(before["parameters"], after["parameters"], where, "parameter")
        if bool(before.get("deprecated")) != bool(after.get("deprecated")):
            d.add(False, f"{where}: {'now' if after.get('deprecated') else 'no longer'} deprecated")
    for name in d.names(a["records"], b["records"], "REST API", "record"):
        d.fields(a["records"][name], b["records"][name], f"REST API: {name}", "field")
    d.same(a["sign in"], b["sign in"], "REST API: sign in")

    for part in d.names(old["map layers"], new["map layers"], "Map layers", "part"):
        d.names(old["map layers"][part], new["map layers"][part], "Map layers", part)
    for slug in d.names(old["open data"], new["open data"], "Open data", "dataset"):
        before, after = old["open data"][slug], new["open data"][slug]
        d.names(before["formats"], after["formats"], f"Open data: {slug}", "format")
        d.columns(before["columns"], after["columns"], f"Open data: {slug}")
    d.columns(old["finance export"]["columns"], new["finance export"]["columns"], "Finance export")
    d.same(old["other addresses"], new["other addresses"], "Addresses")
    return d.breaking, d.safe

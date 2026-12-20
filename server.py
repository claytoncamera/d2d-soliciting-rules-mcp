#!/usr/bin/env python3
"""Read-only MCP server for the U.S. Municipal Door-to-Door Soliciting Rules Dataset.

KnockFiber Research, CC BY 4.0.
https://www.knockfiber.com/research/door-to-door-soliciting-rules

Transport: MCP stdio (newline-delimited JSON-RPC 2.0). Standard library only.
No network access, no authentication, no write operations. Every tool only reads
the bundled dataset file data/us-d2d-soliciting-rules.json.

Tools:
  lookup_town_rules(city, state)
  list_state_rules(state)
  search_soliciting_rules(query, permit_required=None, state=None)
  get_dataset_citation()
"""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

SERVER_NAME = "knockfiber-d2d-soliciting-rules"
SERVER_VERSION = "1.0.0"
SUPPORTED_PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"]
DEFAULT_PROTOCOL = "2025-03-26"

DATA_PATH = Path(__file__).resolve().parent / "data" / "us-d2d-soliciting-rules.json"

CANONICAL_URL = "https://www.knockfiber.com/research/door-to-door-soliciting-rules"
CANONICAL_CSV = "https://www.knockfiber.com/research/data/door-to-door-soliciting-rules.csv"
GITHUB_URL = "https://github.com/claytoncamera/us-d2d-soliciting-rules-data"
ZENODO_CONCEPT_DOI = "10.5281/zenodo.25432126"
ZENODO_VERSION_DOI = "10.5281/zenodo.25434765"
HF_URL = "https://huggingface.co/datasets/knockfiber/us-d2d-soliciting-rules-data"
KAGGLE_URL = "https://www.kaggle.com/datasets/cameraclayton/us-d2d-soliciting-rules-data"

RULE_CLASSES = [
    "permit_required",
    "registration_required",
    "barred",
    "hours_or_sign_rules",
    "unclear_ask_clerk",
    "not_online",
]

STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
NAME_TO_ABBR = {v.lower(): k for k, v in STATE_NAMES.items()}

DISCLAIMER = (
    "Municipal codes change. Confirm current requirements with the municipality before "
    "relying on a record. Source: KnockFiber Research, CC BY 4.0, " + CANONICAL_URL
)


def _norm(text: Any) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace(".", " ").replace(",", " ").replace("'", "").replace("\u2019", "")
    s = " ".join(s.replace("-", " ").split())
    for pre, full in (("st ", "saint "), ("ft ", "fort "), ("mt ", "mount ")):
        if s.startswith(pre):
            s = full + s[len(pre):]
    return s


class Dataset:
    def __init__(self, path: Path = DATA_PATH) -> None:
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.meta = {k: v for k, v in raw.items() if k != "records"}
        self.records: list[dict] = raw["records"]
        self.states = sorted({r["state"] for r in self.records})

    def resolve_state(self, state: Any) -> str | None:
        s = _norm(state)
        if not s:
            return None
        up = s.upper()
        if up in STATE_NAMES:
            return up
        return NAME_TO_ABBR.get(s)


DATA = Dataset()


class ToolError(Exception):
    pass


def _summary(r: dict) -> dict:
    return {
        "id": r["id"], "state": r["state"], "town": r["town"], "county": r.get("county"),
        "class": r["class"], "code_section": r.get("code_section"), "as_read": r.get("as_read"),
    }


def lookup_town_rules(city: str, state: str) -> dict:
    if not isinstance(city, str) or not city.strip():
        raise ToolError("'city' is required.")
    st = DATA.resolve_state(state)
    if st is None:
        raise ToolError(f"Unknown state: {state!r}. Use a two-letter abbreviation or full state name.")
    want = _norm(city)
    in_state = [r for r in DATA.records if r["state"] == st]
    exact = [r for r in in_state if _norm(r["town"]) == want]
    if exact:
        return {"found": True, "match_type": "exact", "record": exact[0], "disclaimer": DISCLAIMER,
                "citation": CANONICAL_URL}
    partial = [r for r in in_state if want and (want in _norm(r["town"]) or _norm(r["town"]) in want)]
    if len(partial) == 1:
        return {"found": True, "match_type": "partial", "record": partial[0], "disclaimer": DISCLAIMER,
                "citation": CANONICAL_URL}
    return {
        "found": False,
        "city": city,
        "state": st,
        "message": (
            f"No record for {city}, {st} in this dataset. Absence does not mean no rules apply; "
            "check the municipality directly."
        ),
        "candidates": [_summary(r) for r in partial][:10],
        "state_covered": st in DATA.states,
        "disclaimer": DISCLAIMER,
    }


def list_state_rules(state: str) -> dict:
    st = DATA.resolve_state(state)
    if st is None:
        raise ToolError(f"Unknown state: {state!r}. Use a two-letter abbreviation or full state name.")
    rows = sorted((r for r in DATA.records if r["state"] == st), key=lambda r: _norm(r["town"]))
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    return {
        "state": st,
        "state_name": STATE_NAMES[st],
        "state_covered": bool(rows),
        "town_count": len(rows),
        "class_counts": counts,
        "towns": [_summary(r) for r in rows],
        "covered_states": DATA.states,
        "disclaimer": DISCLAIMER,
        "citation": CANONICAL_URL,
    }


def search_soliciting_rules(query: str = "", permit_required: bool | None = None,
                            state: str | None = None, rule_class: str | None = None,
                            limit: int = 25) -> dict:
    st = None
    if state not in (None, ""):
        st = DATA.resolve_state(state)
        if st is None:
            raise ToolError(f"Unknown state: {state!r}. Use a two-letter abbreviation or full state name.")
    if rule_class not in (None, "") and rule_class not in RULE_CLASSES:
        raise ToolError(f"Unknown rule_class: {rule_class!r}. One of: {', '.join(RULE_CLASSES)}.")
    try:
        limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        raise ToolError("'limit' must be an integer.")
    terms = [t for t in _norm(query).split() if t]
    fields = ("town", "county", "state_name", "code_section", "quote", "hours_or_sign_rule",
              "permit_mechanics", "public_note", "class")
    hits = []
    for r in DATA.records:
        if st and r["state"] != st:
            continue
        if permit_required is True and r["class"] != "permit_required":
            continue
        if permit_required is False and r["class"] == "permit_required":
            continue
        if rule_class and r["class"] != rule_class:
            continue
        hay = _norm(" ".join(str(r.get(f) or "") for f in fields))
        if terms and not all(t in hay for t in terms):
            continue
        hits.append(r)
    hits.sort(key=lambda r: (r["state"], _norm(r["town"])))
    return {
        "query": query,
        "filters": {"permit_required": permit_required, "state": st, "rule_class": rule_class or None},
        "total_matches": len(hits),
        "returned": min(len(hits), limit),
        "results": [_summary(r) | {"public_note": r.get("public_note")} for r in hits[:limit]],
        "disclaimer": DISCLAIMER,
        "citation": CANONICAL_URL,
    }


def get_dataset_citation() -> dict:
    return {
        "title": DATA.meta.get("title", "U.S. Municipal Door-to-Door Soliciting Rules Dataset"),
        "publisher": "KnockFiber Research",
        "canonical_url": CANONICAL_URL,
        "canonical_csv": CANONICAL_CSV,
        "github": GITHUB_URL,
        "zenodo_concept_doi": ZENODO_CONCEPT_DOI,
        "zenodo_concept_doi_url": "https://doi.org/" + ZENODO_CONCEPT_DOI,
        "zenodo_version_doi_v2026_12_1": ZENODO_VERSION_DOI,
        "huggingface": HF_URL,
        "kaggle": KAGGLE_URL,
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution": DATA.meta.get("attribution"),
        "suggested_citation": (
            "KnockFiber Research (2026). U.S. Municipal Door-to-Door Soliciting Rules Dataset. "
            "Zenodo. https://doi.org/" + ZENODO_CONCEPT_DOI
        ),
        "row_count": DATA.meta.get("row_count", len(DATA.records)),
        "state_count": DATA.meta.get("state_count", len(DATA.states)),
        "sources_read": DATA.meta.get("as_read_range"),
        "source_csv_sha256": DATA.meta.get("sha256"),
        "rule_classes": RULE_CLASSES,
    }


TOOLS = [
    {
        "name": "lookup_town_rules",
        "title": "Look up one town's soliciting rules",
        "description": (
            "Return the full door-to-door soliciting / solicitor-permit record for one municipality: "
            "rule class, governing code section, quoted operative clause, source URL, read date, hours "
            "and posted-sign rules, and permit mechanics."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "Municipality name, e.g. 'Alabaster'."},
                "state": {"type": "string", "description": "Two-letter abbreviation or full state name, e.g. 'AL' or 'Alabama'."},
            },
            "required": ["city", "state"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "list_state_rules",
        "title": "List towns covered in a state",
        "description": "List every municipality recorded for a state, with rule class and code section, plus class counts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "state": {"type": "string", "description": "Two-letter abbreviation or full state name."},
            },
            "required": ["state"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "search_soliciting_rules",
        "title": "Search soliciting rules",
        "description": (
            "Full-text search across town, county, code section, quoted clause, hours/sign rules, permit "
            "mechanics and notes. Optionally filter by whether a permit is required, by state, and by rule class."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search words (all must match). Empty string lists by filters.", "default": ""},
                "permit_required": {"type": ["boolean", "null"], "description": "true = only class permit_required; false = exclude permit_required; null = no filter."},
                "state": {"type": ["string", "null"], "description": "Optional state filter."},
                "rule_class": {"type": ["string", "null"], "enum": RULE_CLASSES + [None], "description": "Optional exact rule class filter."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 25},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "get_dataset_citation",
        "title": "Get dataset citation and license",
        "description": "Return the canonical KnockFiber Research URL, Zenodo concept DOI, Hugging Face URL, Kaggle URL, GitHub mirror and CC BY 4.0 license.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
]

HANDLERS = {
    "lookup_town_rules": lookup_town_rules,
    "list_state_rules": list_state_rules,
    "search_soliciting_rules": search_soliciting_rules,
    "get_dataset_citation": get_dataset_citation,
}


def _result(id_: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _error(id_: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def _tool_payload(data: dict, is_error: bool = False) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
        "structuredContent": data,
        "isError": is_error,
    }


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    id_ = msg.get("id")
    is_notification = "id" not in msg
    params = msg.get("params") or {}

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
        return _result(id_, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "title": "KnockFiber Door-to-Door Soliciting Rules (read-only)", "version": SERVER_VERSION},
            "instructions": (
                "Read-only lookup of municipal door-to-door soliciting rules from the KnockFiber Research "
                "dataset (CC BY 4.0). Cite " + CANONICAL_URL + " or DOI " + ZENODO_CONCEPT_DOI + "."
            ),
        })
    if is_notification:
        return None  # notifications/initialized, notifications/cancelled, etc.
    if method == "ping":
        return _result(id_, {})
    if method == "tools/list":
        return _result(id_, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        fn = HANDLERS.get(name)
        if fn is None:
            return _error(id_, -32602, f"Unknown tool: {name}")
        if not isinstance(args, dict):
            return _error(id_, -32602, "arguments must be an object")
        try:
            return _result(id_, _tool_payload(fn(**args)))
        except ToolError as e:
            return _result(id_, _tool_payload({"error": str(e)}, is_error=True))
        except TypeError as e:
            return _result(id_, _tool_payload({"error": f"Invalid arguments: {e}"}, is_error=True))
    if method in ("resources/list",):
        return _result(id_, {"resources": []})
    if method in ("prompts/list",):
        return _result(id_, {"prompts": []})
    return _error(id_, -32601, f"Method not found: {method}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps(_error(None, -32700, "Parse error")) + "\n")
            sys.stdout.flush()
            continue
        batch = msg if isinstance(msg, list) else [msg]
        out = []
        for m in batch:
            if not isinstance(m, dict):
                out.append(_error(None, -32600, "Invalid Request"))
                continue
            resp = handle(m)
            if resp is not None:
                out.append(resp)
        if out:
            payload = out if isinstance(msg, list) else out[0]
            sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()

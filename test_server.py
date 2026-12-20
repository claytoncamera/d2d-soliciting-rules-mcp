#!/usr/bin/env python3
"""End-to-end test for the read-only soliciting-rules MCP server.

Starts server.py as a subprocess and talks MCP over stdio (newline-delimited
JSON-RPC 2.0). Exercises initialize, tools/list, ping and all 4 tools, plus
error paths. Exit code 0 = all checks passed.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE / "server.py"
DATA = HERE / "data" / "us-d2d-soliciting-rules.json"
EXPECTED_JSON_SHA256 = "1790053efd019434a2c2f2d50839b431dc38251fbde6ec5672826c28e53a3300"

passed = 0
failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


class Client:
    def __init__(self):
        self.p = subprocess.Popen(
            [sys.executable, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8",
        )
        self.n = 0

    def send(self, obj):
        self.p.stdin.write(json.dumps(obj) + "\n")
        self.p.stdin.flush()

    def request(self, method, params=None):
        self.n += 1
        msg = {"jsonrpc": "2.0", "id": self.n, "method": method}
        if params is not None:
            msg["params"] = params
        self.send(msg)
        line = self.p.stdout.readline()
        resp = json.loads(line)
        assert resp.get("id") == self.n, f"id mismatch {resp}"
        return resp

    def notify(self, method):
        self.send({"jsonrpc": "2.0", "method": method})

    def call(self, name, arguments=None):
        resp = self.request("tools/call", {"name": name, "arguments": arguments or {}})
        res = resp["result"]
        data = res.get("structuredContent") or json.loads(res["content"][0]["text"])
        return res, data

    def close(self):
        self.p.stdin.close()
        return self.p.wait(timeout=10), self.p.stderr.read()


def main():
    sha = hashlib.sha256(DATA.read_bytes()).hexdigest()
    check("bundled dataset SHA-256 matches GitHub/HF mirror", sha == EXPECTED_JSON_SHA256, sha)
    records = json.loads(DATA.read_text(encoding="utf-8"))["records"]
    check("dataset has 426 records", len(records) == 426, len(records))
    check("dataset covers 40 states", len({r["state"] for r in records}) == 40)

    c = Client()
    init = c.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                    "clientInfo": {"name": "test", "version": "1"}})
    check("initialize returns protocolVersion", init["result"]["protocolVersion"] == "2025-06-18", init)
    check("initialize advertises tools capability", "tools" in init["result"]["capabilities"])
    check("server name", init["result"]["serverInfo"]["name"] == "knockfiber-d2d-soliciting-rules")
    c.notify("notifications/initialized")
    check("ping", c.request("ping")["result"] == {})

    tl = c.request("tools/list")["result"]["tools"]
    names = [t["name"] for t in tl]
    check("tools/list exposes exactly the 4 tools",
          names == ["lookup_town_rules", "list_state_rules", "search_soliciting_rules", "get_dataset_citation"], names)
    check("all tools marked readOnlyHint", all(t["annotations"]["readOnlyHint"] is True for t in tl))

    # 1. lookup_town_rules
    res, d = c.call("lookup_town_rules", {"city": "Alabaster", "state": "AL"})
    check("lookup_town_rules exact (Alabaster, AL)",
          not res["isError"] and d["found"] and d["record"]["id"] == "al-alabaster" and d["record"]["class"] == "barred", d)
    check("lookup record carries quote, source url, as_read",
          all(d["record"].get(k) for k in ("quote", "url", "as_read", "code_section")))
    _, d = c.call("lookup_town_rules", {"city": "alabaster", "state": "alabama"})
    check("lookup_town_rules case-insensitive + full state name", d["found"] and d["record"]["id"] == "al-alabaster")
    _, d = c.call("lookup_town_rules", {"city": "Nowheresville", "state": "TX"})
    check("lookup_town_rules not found returns found=false", d["found"] is False and d["state_covered"] is True, d)
    res, d = c.call("lookup_town_rules", {"city": "Austin", "state": "ZZ"})
    check("lookup_town_rules unknown state -> isError", res["isError"] is True, d)
    res, d = c.call("lookup_town_rules", {"state": "TX"})
    check("lookup_town_rules missing city -> isError", res["isError"] is True, d)

    # 2. list_state_rules
    res, d = c.call("list_state_rules", {"state": "Florida"})
    fl = [r for r in records if r["state"] == "FL"]
    check("list_state_rules FL count matches dataset", not res["isError"] and d["town_count"] == len(fl), (d.get("town_count"), len(fl)))
    check("list_state_rules class counts sum to town count", sum(d["class_counts"].values()) == d["town_count"])
    _, d = c.call("list_state_rules", {"state": "DE"})
    check("list_state_rules uncovered state -> 0 towns", d["town_count"] == 0 and d["state_covered"] is False, d)

    # 3. search_soliciting_rules
    res, d = c.call("search_soliciting_rules", {"query": "", "permit_required": True})
    exp = sum(1 for r in records if r["class"] == "permit_required")
    check("search permit_required=true count matches dataset", d["total_matches"] == exp, (d["total_matches"], exp))
    check("search results all permit_required", all(x["class"] == "permit_required" for x in d["results"]))
    _, d = c.call("search_soliciting_rules", {"permit_required": False, "limit": 100})
    check("search permit_required=false excludes permit_required",
          d["total_matches"] == 426 - exp and all(x["class"] != "permit_required" for x in d["results"]))
    _, d = c.call("search_soliciting_rules", {"query": "no soliciting", "state": "TX", "limit": 100})
    check("search text + state filter returns TX only", d["total_matches"] > 0 and all(x["state"] == "TX" for x in d["results"]), d["total_matches"])
    _, d = c.call("search_soliciting_rules", {"rule_class": "barred", "limit": 100})
    check("search rule_class=barred count matches dataset",
          d["total_matches"] == sum(1 for r in records if r["class"] == "barred"))
    _, d = c.call("search_soliciting_rules", {})
    check("search with no args lists all 426 (25 returned)", d["total_matches"] == 426 and d["returned"] == 25)
    res, d = c.call("search_soliciting_rules", {"rule_class": "bogus"})
    check("search invalid rule_class -> isError", res["isError"] is True)

    # 4. get_dataset_citation
    res, d = c.call("get_dataset_citation")
    check("citation canonical URL", d["canonical_url"] == "https://www.knockfiber.com/research/door-to-door-soliciting-rules")
    check("citation Zenodo concept DOI", d["zenodo_concept_doi"] == "10.5281/zenodo.25432126")
    check("citation Hugging Face URL", d["huggingface"] == "https://huggingface.co/datasets/knockfiber/us-d2d-soliciting-rules-data")
    check("citation Kaggle URL", d["kaggle"] == "https://www.kaggle.com/datasets/cameraclayton/us-d2d-soliciting-rules-data")
    check("citation license CC BY 4.0", d["license"] == "CC BY 4.0")

    # protocol errors
    resp = c.request("tools/call", {"name": "delete_everything", "arguments": {}})
    check("unknown tool -> JSON-RPC error", "error" in resp and resp["error"]["code"] == -32602, resp)
    resp = c.request("no/such/method")
    check("unknown method -> -32601", "error" in resp and resp["error"]["code"] == -32601, resp)

    rc, err = c.close()
    check("server exits cleanly on stdin close", rc == 0, (rc, err))
    check("no stderr output", err.strip() == "", err)

    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

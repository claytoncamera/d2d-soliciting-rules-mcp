# d2d-soliciting-rules-mcp

[![d2d-soliciting-rules-mcp MCP server](https://glama.ai/mcp/servers/claytoncamera/d2d-soliciting-rules-mcp/badges/score.svg)](https://glama.ai/mcp/servers/claytoncamera/d2d-soliciting-rules-mcp)

Read-only MCP (Model Context Protocol) server for the **U.S. Municipal Door-to-Door Soliciting Rules Dataset** by KnockFiber Research.

- Canonical dataset: https://www.knockfiber.com/research/door-to-door-soliciting-rules
- Zenodo concept DOI: https://doi.org/10.5281/zenodo.25432126
- License: CC BY 4.0 (dataset and bundled data file)

Status: published on GitHub, listed in the [official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers?search=d2d-soliciting-rules-mcp) as `io.github.claytoncamera/d2d-soliciting-rules-mcp` (v1.0.0) and on [Glama](https://glama.ai/mcp/servers/claytoncamera/d2d-soliciting-rules-mcp). Not deployed as a remote server.

## What it does

Serves the bundled 426-town / 40-state dataset over MCP stdio (newline-delimited JSON-RPC 2.0). It is read-only: no network calls, no authentication, no writes, no filesystem access beyond reading its own data file. Standard library Python only (3.9+), zero dependencies.

The bundled data/us-d2d-soliciting-rules.json is byte-identical to the GitHub mirror and the Hugging Face mirror (SHA-256 1790053efd019434a2c2f2d50839b431dc38251fbde6ec5672826c28e53a3300).

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| lookup_town_rules | city, state | Full record for one town (class, code section, quoted clause, source URL, read date, hours/sign rule, permit mechanics, note). Case-insensitive; accepts "AL" or "Alabama". Not found returns found=false plus close candidates. |
| list_state_rules | state | Every town recorded in a state with rule class and code section, plus class counts. |
| search_soliciting_rules | query="", permit_required=null, state=null, rule_class=null, limit=25 | Full-text search across town, county, code section, quote, hours/sign rule, permit mechanics and note. permit_required=true keeps only class permit_required; false excludes it. |
| get_dataset_citation | none | Canonical URL, CSV URL, GitHub mirror, Zenodo concept DOI and v2026.12.1 DOI, Hugging Face URL, Kaggle URL, CC BY 4.0 license, attribution and suggested citation. |

Rule classes in the data: permit_required (135), registration_required (26), barred (54), hours_or_sign_rules (5), unclear_ask_clerk (152), not_online (54).

Every result carries a disclaimer: municipal codes change; confirm current requirements with the municipality.

## Run

    python3 server.py          # waits for JSON-RPC messages on stdin

MCP client config (Claude Desktop, Cursor and similar):

    {
      "mcpServers": {
        "knockfiber-d2d-soliciting-rules": {
          "command": "python3",
          "args": ["/absolute/path/to/d2d-soliciting-rules-mcp/server.py"]
        }
      }
    }

Quick manual check:

    printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}' \
      '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"lookup_town_rules","arguments":{"city":"Alabaster","state":"AL"}}}' | python3 server.py

## Test

    python3 test_server.py

Starts the server as a subprocess and exercises initialize, ping, tools/list and all 4 tools plus error paths over stdio. Last run: 34 passed, 0 failed.

## Files

- server.py: the MCP server
- test_server.py: end-to-end stdio test
- pyproject.toml: packaging metadata (no dependencies)
- server.json: metadata for the official MCP Registry (io.github.claytoncamera/d2d-soliciting-rules-mcp)
- glama.json: Glama maintainer claim metadata
- data/us-d2d-soliciting-rules.json: bundled dataset
- LICENSE: CC BY 4.0

## Glama listing

Listed on Glama: https://glama.ai/mcp/servers/claytoncamera/d2d-soliciting-rules-mcp

On the listing you can browse the server's 4 tools and check its quality score, and test the server online using [MCP Inspector](https://glama.ai/mcp/inspector) before installing it.

## Possible next steps

1. Host a remote (Streamable HTTP) version, read-only, on existing infrastructure.

## Refreshing the data

Replace data/us-d2d-soliciting-rules.json with the current GitHub mirror copy, update EXPECTED_JSON_SHA256 in test_server.py, and rerun the test.

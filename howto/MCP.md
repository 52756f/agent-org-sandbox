# Superhirn + MCP

Superhirn spricht MCP über den lokalen Prozess. Gemini und DeepSeek sind externe
APIs und können selbst keine stdio-/HTTP-Verbindung öffnen; `tools/mcp_client.py`
tut das stellvertretend, `tools/mcp_policy.py` entscheidet, was erlaubt ist.

## Konfiguration

```bash
python3 superhirn.py "Analysiere die Produktionsdaten read-only" \
  --path /srv/app \
  --mcp-config mcp.json \
  --task audit --mode autonomous
```

`mcp.json`:

```json
{
  "servers": {
    "postgres": {
      "command": "postgres-mcp",
      "args": ["--access-mode=restricted"],
      "env": {
        "DATABASE_URI": "postgresql://superhirn_ro@127.0.0.1:5432/xai"
      }
    }
  },
  "policy": {
    "orchestrator": {"postgres": ["execute_sql", "list_schemas"]},
    "researcher": {"postgres": ["execute_sql"]},
    "coder": {}
  }
}
```

Die Policy ist **Default-Deny**. Ein Tool, das nicht explizit für den Agenten
und Server gelistet ist, wird vor jedem Transportstart abgelehnt. `"*"` erlaubt
alle Tools eines Servers.

Researcher (Gemini) und Coder (DeepSeek) erhalten die erlaubten MCP-Tools als
echte Function-Calls und können sie während ihres Turns mehrfach aufrufen.
Der lokale Prozess führt jeden Call erneut gegen die Policy aus und begrenzt
die Runden über `SUPERHIRN_WORKER_TOOL_MAX_ROUNDS` (Default 8).

## Sicherheit

- MCP ist ein Schreibpfad, wenn der Server Schreib-Tools anbietet. Für die
  Superhirn-Policy read-only wählen und die Datenbankrolle als echte Barriere
  verwenden.
- Secrets gehören in die Prozessumgebung oder eine geschützte Config, nicht in
  Logs. `session_log.py` redaktiert bereits Key-ähnliche Felder; die
  Superhirn-Session speichert nur Servernamen und Policy, keine `env`-Werte.
- HTTP-MCP-Server nur auf Loopback betreiben, sofern sie keine eigene
  Authentifizierung haben.

## Eigener Postgres-Server

Alternativ kann der read-only-psycopg-Server aus
`/root/postgres-mcp-server` verwendet werden:

```json
{
  "servers": {
    "postgres": {
      "command": "/root/postgres-mcp-server/.venv/bin/python",
      "args": ["/root/postgres-mcp-server/server.py"],
      "env": {"POSTGRES_URL": "postgresql://superhirn_ro@127.0.0.1:5432/xai"}
    }
  },
  "policy": {
    "researcher": {"postgres": ["list_tables", "run_readonly_query"]}
  }
}
```

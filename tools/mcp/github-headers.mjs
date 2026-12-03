#!/usr/bin/env node
// headersHelper for the read-only GitHub MCP server in .mcp.json.
// Prints {"Authorization": "Bearer <token>"} using the token the GitHub CLI
// already holds, so no credential is ever written to a tracked file.
// Claude Code runs this at connect time (see docs/MCP.md). Never log the token.
import { execFileSync } from "node:child_process";

let token = "";
try {
  token = execFileSync("gh", ["auth", "token"], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "ignore"],
    timeout: 8000,
    windowsHide: true,
  }).trim();
} catch {
  token = "";
}

if (!/^[A-Za-z0-9_]+$/.test(token)) {
  process.stderr.write("github-headers: no usable token from `gh auth token`; run `gh auth login`.\n");
  process.exit(1);
}

process.stdout.write(JSON.stringify({ Authorization: `Bearer ${token}` }));

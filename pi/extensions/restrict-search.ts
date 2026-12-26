import { homedir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const aisuite = join(homedir(), ".local/share/yandex-aisuite/aisuite-tool");
const marker = "export AISUITE_RESTRICT_SEARCH=1\n";

function shellQuote(value: string): string {
  return `'${value.replace(/'/g, `'"'"'`)}'`;
}

function searchEnv(cwd: string): Record<string, string> | undefined {
  const params = JSON.stringify({
    _search_scope: { project_root: cwd, additional_directories: [] },
  });
  const result = spawnSync(
    aisuite,
    [
      "hook", "run",
      "--type", "session_start",
      "--name", "restrict_search",
      "--agent", "cursor",
      "--timeout-sec", "3",
      "--params", params,
    ],
    {
      cwd,
      input: JSON.stringify({ cwd, workspace_roots: [cwd] }),
      encoding: "utf8",
      timeout: 4000,
    },
  );
  if (result.status !== 0 || !result.stdout) return;
  try {
    const env = JSON.parse(result.stdout).env;
    if (!env?.PATH || !env?.BASH_ENV) return;
    return env;
  } catch {
    return;
  }
}

export default function (pi: ExtensionAPI): void {
  const cache = new Map<string, Record<string, string> | undefined>();

  pi.on("tool_call", (event, ctx) => {
    if (event.toolName !== "bash") return;
    const command = event.input?.command;
    if (typeof command !== "string" || command.startsWith(marker)) return;
    const cwd = ctx.cwd;
    if (!cache.has(cwd)) cache.set(cwd, searchEnv(cwd));
    const env = cache.get(cwd);
    if (!env) return;
    const exports = Object.entries(env)
      .map(([key, value]) => `export ${key}=${shellQuote(value)}`)
      .join("\n");
    event.input.command = `${marker}${exports}\n. ${shellQuote(env.BASH_ENV)}\n${command}`;
  });
}

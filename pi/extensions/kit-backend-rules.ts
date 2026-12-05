import { existsSync, readFileSync, readdirSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { arcadiaContext } from "./lib/arcadia-context.js";

const agentDir = join(homedir(), ".pi", "agent");
type Config = { skillPaths: string[] };

const requiredSkills = [
  { name: "kit-review", path: "ai/artifacts/skills/teams/kit/backend-go/kit-review/SKILL.md" },
  { name: "andree", path: "yastore/.pi/skills/andree/SKILL.md" },
] as const;

export default function (pi: ExtensionAPI): void {
  const config: Config = JSON.parse(readFileSync(join(agentDir, "kit-backend-rules.json"), "utf8"));

  function load(cwd: string) {
    const context = arcadiaContext(cwd);
    if (!context?.yastore) return { names: [] as string[], text: "", skillPaths: [] as string[], missing: [] as string[] };
    const root = context.root;
    const rulesDir = join(root, "ai/artifacts/rules/kit/backend-go");
    const names = existsSync(rulesDir) ? readdirSync(rulesDir).filter(name => name.endsWith(".md")).sort() : [];
    const skillPaths = config.skillPaths.map(path => join(root, path));
    const missing = skillPaths.filter(path => !existsSync(path));
    if (!names.length) missing.push(rulesDir);
    const reviewer = join(root, "yastore/ai/kitsupport-skills/skills/kit-support-run-reviewer");
    const temporal = join(reviewer, "references/temporal-cli.md");
    if (!existsSync(temporal)) missing.push(temporal);
    const required = requiredSkills.map(skill => ({ ...skill, file: join(root, skill.path) }));
    const codeReview = join(agentDir, "skills/code-review-skill/SKILL.md");
    const text = [
      `KIT backend-go and KIT Support are active in this Arcadia checkout: ${root}.`,
      "Read the relevant SKILL.md before using a skill. Support skills are available in the skill catalog; do not load all of their bodies at once.",
      "These review skills are mandatory and already on disk. Read the path from this list. Do not search the filesystem for them and do not report them missing.",
      ...required.map(skill => existsSync(skill.file) ? `- ${skill.name}: ${skill.file}` : `- ${skill.name}: MISSING ${skill.file}`),
      existsSync(codeReview) ? `- code-review-skill: ${codeReview}` : `- code-review-skill: MISSING ${codeReview}`,
      `For Temporal workflow/activity/history/heartbeat questions or temporal.yandex-team.ru URLs, first read ${temporal} and ${join(reviewer, "references/tool-output.md")}.`,
      `Use the official read-only ya tool temporal through bash. A separate Temporal MCP tool is not required. Use ${join(root, "ya")} with YA_SOURCE_ROOT=${root} after checking the CLI help and the protocol.`,
      "Do not try web_fetch, Playwright or browser authentication for an internal Temporal URL. Before claiming that access is unavailable, check the prescribed CLI and report its actual failure, if any. Never mutate workflows or credentials during diagnosis.",
      "The complete backend-go rules below are already in context. Apply each only to matching paths relative to yastore/.",
      ...names.map(name => `\n## Rule file: ${name}\n\n${readFileSync(join(rulesDir, name), "utf8")}`),
      `For commit messages and PR metadata, follow ${join(agentDir, "AGENTS.md")} over shared templates and skill examples. For PR creation or update read ${join(agentDir, "skills/arc-pr/SKILL.md")}.`,
      "Before each commit (including commits made while preparing a PR), check the actual message: one English line, entirely lowercase, no co-author. Do not copy the ticket summary or PR title.",
      "Before submitting PR metadata, check the hand-written description against the final diff: one short readable paragraph explaining what happened before and what happens now. No headings, lists, or commit log. Apply the same check when asked to edit the description.",
    ].join("\n");
    return { names, text, skillPaths: skillPaths.filter(path => existsSync(path)), missing };
  }

  pi.on("resources_discover", event => ({ skillPaths: load(event.cwd).skillPaths }));
  pi.on("session_start", (_event, ctx) => {
    const data = load(ctx.cwd);
    if (data.text && ctx.hasUI) ctx.ui.notify(`KIT: loaded ${data.names.length} rules; backend and support skill paths registered for this mount`, "info");
    if (data.missing.length) ctx.ui.notify(`KIT resources missing from current mount:\n${data.missing.join("\n")}`, "warning");
  });
  let temporalTask = false;
  pi.on("before_agent_start", (event, ctx) => {
    const data = load(ctx.cwd);
    if (data.text) event.systemPromptOptions.sections.kit_backend_go_rules = data.text;
    else delete event.systemPromptOptions.sections.kit_backend_go_rules;
    if (event.messageType === "user" || typeof event.prompt === "string") {
      temporalTask = !!data.text && /temporal|heartbeat|workflow/i.test(event.prompt ?? "");
    }
    const prompt = event.prompt ?? "";
    const root = arcadiaContext(ctx.cwd)?.root;
    const requested = root && /\/(?:skill:)?(?:kit-review|andree|code-review-skill)\b|\b(?:kit-review|andree|code-review-skill)\b/i.test(prompt)
      ? [
          ...requiredSkills.map(skill => ({ name: skill.name, file: join(root, skill.path) })),
          { name: "code-review-skill", file: join(agentDir, "skills/code-review-skill/SKILL.md") },
        ].filter(skill => new RegExp(`\\b${skill.name}\\b`, "i").test(prompt) && existsSync(skill.file))
      : [];
    if (requested.length && root) {
      return { message: {
        customType: "kit-required-skills",
        display: false,
        content: [
          "The requested review skills are already loaded below. Follow them. Do not search the disk for these files and do not say they are missing.",
          ...requested.map(skill => `# ${skill.name}\n${skill.file}\n\n${readFileSync(skill.file, "utf8")}`),
        ].join("\n\n"),
      } };
    }
    if (temporalTask && data.text) {
      const reviewer = join(root!, "yastore/ai/kitsupport-skills/skills/kit-support-run-reviewer");
      const protocol = join(reviewer, "references/temporal-cli.md");
      if (!existsSync(protocol)) return;
      return { message: {
        customType: "kit-temporal-route",
        display: false,
        content: [
          "Local KIT configuration for this Temporal request: use bash and the official ya tool temporal, not MCP browser tools or web_fetch. Do not ask for browser login or screenshots in place of checking the CLI.",
          `Checkout root: ${root}; ya: ${join(root, "ya")}; YA_SOURCE_ROOT=${root}.`,
          `Canonical protocol already loaded below from ${protocol}:`,
          readFileSync(protocol, "utf8"),
          `Before workflow history, read ${join(reviewer, "references/tool-output.md")}. Capture raw output in private tmp files and expose only bounded technical fields.`,
          "Do the requested read-only investigation, not merely a description of what you could do. If the CLI fails, report that specific failure; do not switch to browser authentication. Do not change workflows, authorization or configuration.",
        ].join("\n\n"),
      } };
    }
  });
  pi.on("tool_call", (event, ctx) => {
    if (event.toolName === "bash" && arcadiaContext(ctx.cwd)?.yastore) {
      const command = String((event.input as { command?: string }).command ?? "");
      for (const match of command.matchAll(/\b(?:arc|git)\s+commit\b[^;&|\n]*?\s(?:-m\s*|--message[= ])(?:'([^']*)'|"([^"]*)"|([^\s;&|]+))/g)) {
        const message = match[1] ?? match[2] ?? match[3];
        if (!/^[a-z]/.test(message) || /[A-Z\p{Script=Cyrillic}\r\n]/u.test(message))
          return { block: true, reason: "Use a single lowercase English commit message, separate from the PR title." };
      }
      for (const create of command.matchAll(/\barc\s+pr\s+create\b((?:'[^']*'|"[^"]*"|[^'";&|\n])*)/g)) {
        const args = create[1];
        const file = args.match(/(?:^|\s)-F\s+(?:'([^']+)'|"([^"]+)"|(\S+))/);
        const inline = args.match(/(?:^|\s)-m\s+(?:'([^']*)'|"([^"]*)")/);
        let msg = inline?.[1] ?? inline?.[2] ?? "";
        if (file) {
          const path = file[1] ?? file[2] ?? file[3];
          try { msg = path.startsWith("/") ? readFileSync(path, "utf8") : ""; } catch { msg = ""; }
        }
        if (/\s--no-edit\b/.test(args) || !/^[^\n]+\r?\n\s*\n[^\s][\s\S]*$/u.test(msg.trim()))
          return { block: true, reason: "PR needs an explicit title, blank line and nonempty before/after paragraph. Prepare the message in a separate call, then use --no-commits -F /absolute/path or a quoted multiline -m. Verify the actual description after creation." };
      }
    }
    if (!temporalTask || !arcadiaContext(ctx.cwd)?.yastore) return;
    const input = JSON.stringify(event.input ?? {});
    if (/playwright|chrome.?devtools|browser_/i.test(event.toolName + " " + input) ||
        (event.toolName === "web_fetch" && /temporal\.yandex-team\.ru/i.test(input))) {
      return { block: true, reason: "KIT Temporal diagnosis must use the official read-only ya tool temporal via bash. The canonical temporal-cli.md protocol is already in context. Browser/API bypass is not permitted for this diagnosis." };
    }
  });
  pi.registerCommand("kit-rules", {
    description: "Show KIT rules and skill paths for this Arcadia mount",
    handler: async (_args, ctx) => {
      const data = load(ctx.cwd);
      ctx.ui.notify(data.text ? `Rules:\n${data.names.join("\n")}\nSkills:\n${data.skillPaths.join("\n")}\nMissing:\n${data.missing.join("\n") || "none"}` : "KIT resources are inactive outside Arcadia yastore/", "info");
    },
  });
}

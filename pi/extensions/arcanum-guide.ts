import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const guide = "mcp__devtools__arcanum_usage_guide";
const repeat = "Инструкция Arcanum не изменилась. Полный текст выше в контексте.";

export default function (pi: ExtensionAPI): void {
  let registered = false;
  pi.on("session_start", () => {
    if (registered) return;
    registered = true;
    pi.on("context_with_system", ({ messages }) => {
      let previous: string | undefined;
      let projected: typeof messages | undefined;
      for (const [index, message] of messages.entries()) {
        if (message.role !== "toolResult" || message.toolName !== guide) continue;
        const block = message.content[0];
        if (message.isError || message.content.length !== 1 || block?.type !== "text" || block.text.length < 256) {
          previous = undefined;
          continue;
        }
        if (previous !== block.text) {
          previous = block.text;
          continue;
        }
        projected ??= messages.slice();
        projected[index] = { ...message, content: [{ type: "text", text: repeat }] };
      }
      if (projected) return { messages: projected };
    });
  });
}

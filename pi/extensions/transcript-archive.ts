import { spawnSync } from 'node:child_process';
import { mkdtempSync, openSync, unlinkSync, rmdirSync, writeSync, closeSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

export default function(pi: ExtensionAPI) {
  pi.registerCommand('archive', { description: 'Read the entire current branch; g/G, / search, q return', handler: async (_, ctx) => {
    if (!ctx.hasUI || !process.stdin.isTTY) return;
    const dir = mkdtempSync(join(tmpdir(), 'pi-transcript-'));
    const path = join(dir, 'history');
    const writer = openSync(path, 'wx', 0o600);
    const reader = openSync(path, 'r');
    unlinkSync(path); rmdirSync(dir);
    try {
      for (const e of ctx.sessionManager.getBranch()) {
        let body: string;
        let label: string = e.type;
        if (e.type === 'message') {
          const m = e.message as any; label = m.role;
          const c = m.content;
          body = typeof c === 'string' ? c : Array.isArray(c) ? c.map((b:any) => b.type === 'image' ? '[image]' : b.text ?? b.thinking ?? (b.type === 'toolCall' ? `${b.name} ${JSON.stringify(b.arguments)}` : `[${b.type}]`)).join('\n') : m.role === 'bashExecution' ? `$ ${m.command}\n${m.output}` : JSON.stringify(m);
        } else if (e.type === 'compaction' || e.type === 'branch_summary') body = e.summary;
        else if (e.type === 'custom_message' && e.display) body = typeof e.content === 'string' ? e.content : JSON.stringify(e.content, (k,v) => k === 'data' ? '[data]' : v);
        else continue;
        const bytes = Buffer.from(`\n--- ${label} ${e.timestamp} ---\n${body}\n`.replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f]/g, ''));
        for (let at=0; at<bytes.length;) at += writeSync(writer, bytes, at, bytes.length-at);
      }
      await ctx.ui.custom<void>((tui, _theme, _keys, done) => {
        tui.stop();
        try {
          const r = spawnSync('less', ['-M', '+G'], {stdio:[reader,1,2],env:{...process.env, LESS:'', LESSSECURE:'1', LESSHISTFILE:'-', LESSOPEN:'', LESSCLOSE:''}});
          if (r.error) throw r.error;
        } finally { tui.start(); tui.requestRender(true); }
        done(); return {render:()=>[],invalidate:()=>{}};
      });
    } finally { closeSync(writer); closeSync(reader); }
  }});
}

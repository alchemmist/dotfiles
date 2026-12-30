import {
  AgentSession,
  estimateTokens,
  type compact,
  type CompactionResult,
} from "@earendil-works/pi-coding-agent";

const installed = Symbol.for("local.compact-guard.chunked-v2");
type Prep = Parameters<typeof compact>[0];
type Run = (
  this: AgentSession,
  prep: Prep,
  model: unknown,
  focus: string | undefined,
  signal: AbortSignal,
  reason: string,
) => Promise<CompactionResult>;

export default function compactGuard() {
  const proto = AgentSession.prototype as unknown as {
    _runDefaultCompaction: Run;
    [installed]?: boolean;
  };
  const run = proto._runDefaultCompaction;
  if (proto[installed]) return;
  if (typeof run !== "function" || run.length !== 5) {
    throw new Error("compact-guard: unsupported Pi compaction API");
  }
  proto._runDefaultCompaction = async function (
    prep,
    model,
    focus,
    signal,
    reason,
  ) {
    const attempt = (part: Prep, words: number) =>
      run.call(
        this,
        part,
        model,
        [
          focus,
          `Write a handoff under ${words} words total. Condense prior summaries rather than appending. Keep active user requirements, constraints, key decisions, current state, relevant paths, unresolved errors and next steps. Omit stale history, raw logs, command transcripts and repeated lists.`,
        ]
          .filter(Boolean)
          .join("\n"),
        signal,
        reason,
      );
    try {
      return await attempt(prep, 800);
    } catch (error) {
      if (
        signal.aborted ||
        !(error instanceof Error) ||
        !error.message.includes(
          "generation hit the token cap and the summary is incomplete",
        )
      )
        throw error;
      const messages = [
        ...prep.messagesToSummarize,
        ...(prep.isSplitTurn ? prep.turnPrefixMessages : []),
      ];
      if (messages.length < 2) return attempt(prep, 250);
      const sizes = messages.map(estimateTokens);
      const total = sizes.reduce((a, b) => a + b, 0);
      const limit = Math.max(1, Math.min(32000, Math.ceil(total / 2)));
      let previousSummary = prep.previousSummary;
      let result: CompactionResult | undefined;
      let start = 0;
      while (start < messages.length) {
        signal.throwIfAborted();
        let end = start + 1;
        let size = sizes[start];
        while (end < messages.length && size + sizes[end] <= limit) {
          size += sizes[end++];
        }
        const last = end === messages.length;
        const next = await attempt(
          {
            ...prep,
            messagesToSummarize: messages.slice(start, end),
            previousSummary,
            isSplitTurn: false,
            turnPrefixMessages: [],
            fileOps: last
              ? prep.fileOps
              : {
                  read: new Set(),
                  written: new Set(),
                  edited: new Set(),
                },
          },
          500,
        );
        if (!next.summary.trim()) throw new Error("Empty compaction summary");
        const prior = result?.usage;
        const usage = next.usage;
        if (prior && usage) {
          for (const key of [
            "input",
            "output",
            "cacheRead",
            "cacheWrite",
            "totalTokens",
            "reasoning",
            "cacheWrite1h",
            "imageOutput",
          ] as const) {
            if (prior[key] !== undefined)
              usage[key] = (usage[key] ?? 0) + prior[key];
          }
          for (const key of [
            "input",
            "output",
            "cacheRead",
            "cacheWrite",
            "total",
          ] as const) {
            usage.cost[key] += prior.cost[key];
          }
          usage.cost.totalFromProvider = !!(
            usage.cost.totalFromProvider && prior.cost.totalFromProvider
          );
        }
        result = next;
        previousSummary = next.summary;
        start = end;
      }
      signal.throwIfAborted();
      return result!;
    }
  };
  proto[installed] = true;
}

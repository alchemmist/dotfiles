// @orca-managed-pi-extension
// Pi/OMP share APIs but publish types under different package names.
// Warn once so malformed endpoint files cannot flood the TUI on every event.
let warnedBadEndpoint = false
// Pi awaits handlers; deliver asynchronously with bounded pending state to avoid blocking turns.
const HOOK_POST_TIMEOUT_MS = 1000
const MAX_CACHED_TOOL_INPUTS = 64
const MAX_CACHED_TOOL_INPUT_BYTES = 262144
const MAX_COMPLETED_TOOL_RESULTS = 128
const toolInputsByCallId = new Map<string, { value: unknown; bytes: number }>()
let cachedToolInputBytes = 0
const completedToolResultCallIds = new Set<string>()

function estimateJsonBytes(value: unknown): number {
  try {
    return Buffer.byteLength(JSON.stringify(value) ?? '')
  } catch {
    return MAX_CACHED_TOOL_INPUT_BYTES + 1
  }
}

function clearToolCallInputState(): void {
  toolInputsByCallId.clear()
  cachedToolInputBytes = 0
  completedToolResultCallIds.clear()
}

const MAX_ORDERED_POSTS = 64
const MAX_ORDERED_POST_BYTES = 262144
const MAX_FINAL_POSTS = 16
const COALESCABLE_ORDERED_EVENTS = new Set(['subagents_update', 'message_end', 'tool_execution_start'])
const CRITICAL_ORDERED_EVENTS = new Set(['agent_end', 'tool_approval_requested', 'tool_approval_resolved', 'plan_review_requested', 'plan_review_resolved', 'ui_prompt_start', 'ui_prompt_end'])
type HookPost = { hookEventName: string; extra: Record<string, unknown>; metadata: Record<string, unknown>; ompRuntime: boolean; revision: number; attempts: number; delivered: boolean; final?: boolean; fromOrdered?: boolean; bytes?: number }
type HookPostQueue = { activePost: HookPost | null; pendingPost: HookPost | null; latestPost: HookPost | null; finalPosts: HookPost[]; orderedPosts?: HookPost[]; orderedBytes?: number; pluginToolHooksWanted?: boolean; drain?: () => void; finalRetryTimer: ReturnType<typeof setTimeout> | null; postRevision: number; retryTimer: ReturnType<typeof setTimeout> | null }
declare global { var __orcaPiStatusPostQueue: HookPostQueue | undefined }
const postQueue: HookPostQueue = globalThis.__orcaPiStatusPostQueue ??= { activePost: null, pendingPost: null, latestPost: null, finalPosts: [], orderedPosts: [], orderedBytes: 0, pluginToolHooksWanted: false, finalRetryTimer: null, postRevision: 0, retryTimer: null }
const adoptedLegacyActivePost = postQueue.activePost !== null && typeof postQueue.drain !== 'function'
postQueue.orderedPosts ??= []
postQueue.orderedBytes ??= 0
postQueue.pluginToolHooksWanted ??= false

function cancelPostRetry(): void {
  if (postQueue.retryTimer !== null) clearTimeout(postQueue.retryTimer)
  postQueue.retryTimer = null
}

// Queued posts build their body later and already include newer state.
function hasQueuedPost(): boolean {
  return postQueue.pendingPost !== null || (postQueue.orderedPosts?.length ?? 0) > 0 || postQueue.retryTimer !== null
}

function pushFinalPost(post: HookPost): void {
  post.final = true
  post.fromOrdered = false
  if (postQueue.finalPosts.length >= MAX_FINAL_POSTS) {
    const dropIdx = postQueue.finalPosts[0] === postQueue.activePost ? 1 : 0
    if (dropIdx < postQueue.finalPosts.length) postQueue.finalPosts.splice(dropIdx, 1)
  }
  postQueue.finalPosts.push(post)
}

function removeOrderedAt(queue: HookPost[], index: number): void {
  const [removed] = queue.splice(index, 1)
  if (removed) postQueue.orderedBytes = Math.max(0, (postQueue.orderedBytes ?? 0) - (removed.bytes ?? 0))
}

function trimOrderedPostExtra(extra: Record<string, unknown>, bytes: number): { extra: Record<string, unknown>; bytes: number } {
  if (bytes <= MAX_ORDERED_POST_BYTES) return { extra, bytes }
  const slim: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(extra)) {
    if (key === 'tool_input') continue
    slim[key] = typeof value === 'string' && value.length > 65536 ? Buffer.from(value.slice(0, 65536), 'utf8').toString('utf8') : value
  }
  const slimBytes = estimateJsonBytes(slim)
  return slimBytes <= MAX_ORDERED_POST_BYTES ? { extra: slim, bytes: slimBytes } : { extra: {}, bytes: 2 }
}

function evictOrderedToBudget(queue: HookPost[], reserveCount: number, reserveBytes: number, protectHead: boolean): void {
  const startIdx = protectHead && queue.length > 0 ? 1 : 0
  while (queue.length + reserveCount > MAX_ORDERED_POSTS || (postQueue.orderedBytes ?? 0) + reserveBytes > MAX_ORDERED_POST_BYTES) {
    if (queue.length === 0) break
    let dropIdx = -1
    for (let i = startIdx; i < queue.length; i++) {
      if (!CRITICAL_ORDERED_EVENTS.has(queue[i].hookEventName)) { dropIdx = i; break }
    }
    if (dropIdx < 0) dropIdx = startIdx < queue.length ? startIdx : 0
    if (dropIdx === 0 && postQueue.retryTimer !== null) cancelPostRetry()
    removeOrderedAt(queue, dropIdx)
  }
}

function enqueueOrderedPost(entry: HookPost): void {
  const queue = (postQueue.orderedPosts ??= [])
  const trimmed = trimOrderedPostExtra(entry.extra, estimateJsonBytes(entry.extra))
  entry.extra = trimmed.extra
  entry.bytes = trimmed.bytes
  const tail = queue[queue.length - 1]
  if (tail && tail.hookEventName === entry.hookEventName && COALESCABLE_ORDERED_EVENTS.has(entry.hookEventName)) {
    removeOrderedAt(queue, queue.length - 1)
  }
  evictOrderedToBudget(queue, 1, trimmed.bytes, postQueue.retryTimer !== null)
  queue.push(entry)
  postQueue.orderedBytes = (postQueue.orderedBytes ?? 0) + trimmed.bytes
}

function disablePluginToolHooks(): void {
  postQueue.pluginToolHooksWanted = false
  clearToolCallInputState()
  const ordered = postQueue.orderedPosts ?? []
  if (ordered.length === 0) return
  const last = ordered[ordered.length - 1]
  postQueue.orderedPosts = []
  postQueue.orderedBytes = 0
  if (!postQueue.pendingPost && last) {
    const extra = last.hookEventName === 'tool_execution_end' ? { tool_name: last.extra.tool_name, ...(last.extra.ui_prompt_active === true ? { ui_prompt_active: true } : {}) } : last.extra
    const collapsed = { ...last, extra, fromOrdered: false, bytes: undefined }
    postQueue.pendingPost = collapsed
    if (postQueue.latestPost === last) postQueue.latestPost = collapsed
  }
}

function resetPostQueue(): void {
  cancelPostRetry()
  clearToolCallInputState()
  postQueue.postRevision++
  const ordered = postQueue.orderedPosts ?? []
  for (const post of [postQueue.activePost, ...ordered, postQueue.pendingPost, postQueue.latestPost]) {
    if (!post || post.hookEventName !== 'agent_end' || post.delivered || post.final) continue
    pushFinalPost(post)
  }
  postQueue.pendingPost = null
  postQueue.latestPost = null
  postQueue.orderedPosts = []
  postQueue.orderedBytes = 0
  drainPosts()
}

function retireTurnCompletionPosts(metadata: Record<string, unknown>): void {
  const first = postQueue.finalPosts[0]
  for (const post of postQueue.finalPosts) {
    if (post.extra.session_boundary !== true && post.metadata.session_id === metadata.session_id) post.final = false
  }
  postQueue.finalPosts = postQueue.finalPosts.filter((post) => post.final)
  if (first && !first.final && postQueue.finalRetryTimer !== null) {
    clearTimeout(postQueue.finalRetryTimer)
    postQueue.finalRetryTimer = null
  }
}

function drainPosts(): void {
  if (postQueue.activePost || postQueue.finalRetryTimer !== null || postQueue.retryTimer !== null) return
  const ordered = (postQueue.orderedPosts ??= [])
  let next: HookPost | undefined
  if (postQueue.finalPosts.length > 0) {
    next = postQueue.finalPosts[0]
  } else if (ordered.length > 0) {
    next = ordered[0]
    removeOrderedAt(ordered, 0)
  } else if (postQueue.pendingPost) {
    next = postQueue.pendingPost
    postQueue.pendingPost = null
  }
  if (!next) return
  postQueue.activePost = next
  void postOnce(next.hookEventName, next.extra, next.metadata, next.ompRuntime, next.final === true)
    .then(() => {
      next.delivered = true
      if (next.final) postQueue.finalPosts.shift()
    })
    .catch(() => {
      if (next.final) {
        if (next.attempts >= 3) {
          postQueue.finalPosts.shift()
          console.warn('[orca-pi-status] hook delivery failed after retries:', next.hookEventName)
          return
        }
        postQueue.finalRetryTimer = setTimeout(() => {
          postQueue.finalRetryTimer = null
          ;(postQueue.drain ?? drainPosts)()
        }, 250 * 2 ** next.attempts++)
        if (typeof postQueue.finalRetryTimer.unref === 'function') postQueue.finalRetryTimer.unref()
        return
      }
      if (!next.ompRuntime) return
      if (next.fromOrdered && ordered !== postQueue.orderedPosts) return
      const mustRetryOrdered = next.fromOrdered === true && ((ordered.length === 0 && !postQueue.pendingPost && next.revision === postQueue.postRevision) || CRITICAL_ORDERED_EVENTS.has(next.hookEventName))
      if (!mustRetryOrdered && next.revision !== postQueue.postRevision) return
      if (next.fromOrdered && !mustRetryOrdered) return
      if (next.attempts >= 3) {
        console.warn('[orca-pi-status] hook delivery failed after retries:', next.hookEventName)
        return
      }
      const delay = 250 * 2 ** next.attempts++
      cancelPostRetry()
      if (next.fromOrdered) {
        const trimmed = trimOrderedPostExtra(next.extra, next.bytes ?? estimateJsonBytes(next.extra))
        next.extra = trimmed.extra
        next.bytes = trimmed.bytes
        ordered.unshift(next)
        postQueue.orderedBytes = (postQueue.orderedBytes ?? 0) + trimmed.bytes
        evictOrderedToBudget(ordered, 0, 0, true)
      }
      postQueue.retryTimer = setTimeout(() => {
        postQueue.retryTimer = null
        if (!next.fromOrdered) {
          if (next.revision !== postQueue.postRevision) return
          postQueue.pendingPost = next
        }
        ;(postQueue.drain ?? drainPosts)()
      }, delay)
      if (typeof postQueue.retryTimer.unref === 'function') postQueue.retryTimer.unref()
    })
    .finally(() => {
      postQueue.activePost = null
      ;(postQueue.drain ?? drainPosts)()
    })
}
postQueue.drain = drainPosts
if (adoptedLegacyActivePost) {
  let legacyTicks = 0
  const handoffLegacyDrain = (): void => {
    if (postQueue.activePost === null) {
      ;(postQueue.drain ?? drainPosts)()
      return
    }
    if (++legacyTicks >= 40) return
    const t = setTimeout(handoffLegacyDrain, 25)
    if (typeof t.unref === 'function') t.unref()
  }
  const t = setTimeout(handoffLegacyDrain, 25)
  if (typeof t.unref === 'function') t.unref()
}

let piUiPromptDepth = 0
let piTurnInFlight = false
let modelMetadata: Record<string, unknown> = {}
let ompModelSwitchSupported = false
let modelSessionId: unknown = undefined

// OMP session switches must not carry the previous session's model.
function trackModelSession(sessionId: unknown): void {
  if (sessionId === modelSessionId) return
  modelSessionId = sessionId
  modelMetadata = {}
}

// Join provider/id as the selector accepted by --model.
function updateModelMetadata(source: unknown): void {
  try {
    if (!source || typeof source !== 'object' || !('model' in source)) return
    const model = source.model
    if (!model || typeof model !== 'object') return
    const provider = 'provider' in model && typeof model.provider === 'string' ? model.provider : ''
    const id = 'id' in model && typeof model.id === 'string' ? model.id : ''
    if (provider && id) modelMetadata = { model: provider + '/' + id, ...(ompModelSwitchSupported ? { model_switch_command: 'orca-model' } : {}) }
  } catch {
    // Throwing model getters cannot interrupt status delivery.
  }
}

type SubagentDetail = { agentType?: string; description?: string; startedAt: number; workflow?: boolean; parent?: string; registration?: object }
type SubagentRoster = { active: Set<string>; exited?: Set<string>; details?: Map<string, SubagentDetail>; waiting: boolean; ownsPane?: boolean; runGeneration?: number; endedRunGeneration?: number; completionPostedGeneration?: number; parked?: Map<string, Map<string, SubagentDetail>>; onEvent?: (event: unknown, forcedStatus?: string) => void; listener?: (event: unknown) => void; onRunnerExit?: (event: unknown) => void; runnerExitListener?: (event: unknown) => void; runnerExitCheck?: ReturnType<typeof setTimeout> | null; onRunnerExitSettled?: () => void; heldTurnRepostCheck?: ReturnType<typeof setTimeout> | null; lastChildEventAt?: number }
const HOOK_BODY_BUDGET_BYTES = 500000
const SUBAGENTS_FIELD_BYTES = Buffer.byteLength(',"subagents":[]')
const NATIVE_CHAT_ROSTER_MAX_BYTES = 262144
const NATIVE_CHAT_ROSTER_MAX_ENTRIES = 256
const NATIVE_CHAT_ENDED_RESERVE_BYTES = 53264
const NATIVE_CHAT_SUBAGENTS_BUDGET_BYTES = NATIVE_CHAT_ROSTER_MAX_BYTES - 1 - NATIVE_CHAT_ENDED_RESERVE_BYTES
const NATIVE_CHAT_ENDED_FIELD_BYTES = Buffer.byteLength(',"ended":{}')
let subagentRoster: SubagentRoster | null = null

function isVisibleSubagent(roster: SubagentRoster, id: string): boolean {
  return roster.active.has(id) && !roster.exited?.has(id) && roster.details?.get(id)?.workflow !== true
}

function subagentPreview(value: string | undefined, maxLength: number): string | undefined {
  if (typeof value !== 'string') return undefined
  let preview = value.slice(0, maxLength * 8 + 64).trimStart().replace(/[\r\n\u2028\u2029]+/g, ' ').slice(0, maxLength)
  if (preview.length < maxLength) preview = preview.trimEnd()
  else if (/[\ud800-\udbff]$/.test(preview)) preview = preview.slice(0, -1)
  return preview || undefined
}

function isNativeChatSubagentId(id: string): boolean {
  const trimmed = id.trim()
  return trimmed.length > 0 && trimmed.length <= 64 && !/[\x00-\x1f\x7f]/.test(trimmed) && !trimmed.startsWith('command:')
}

function subagentPayload(byteBudget: number, maxEntries = Infinity, idFilter?: (id: string) => boolean): Record<string, unknown> {
  if (!subagentRoster) return {}
  const subagents: Record<string, unknown>[] = []
  let bytes = SUBAGENTS_FIELD_BYTES
  for (const id of subagentRoster.active) {
    if (subagents.length >= maxEntries) break
    if (!isVisibleSubagent(subagentRoster, id)) continue
    if (idFilter && !idFilter(id)) continue
    const detail = subagentRoster.details?.get(id)
    const agentType = subagentPreview(detail?.agentType, 40)
    const description = subagentPreview(detail?.description, 160)
    const subagent = { id, state: 'working', startedAt: detail?.startedAt ?? 0, ...(agentType ? { agentType } : {}), ...(description ? { description } : {}) }
    const rowBytes = Buffer.byteLength(JSON.stringify(subagent)) + (subagents.length > 0 ? 1 : 0)
    if (bytes + rowBytes > byteBudget) continue
    bytes += rowBytes
    subagents.push(subagent)
  }
  return subagents.length > 0 ? { subagents } : {}
}

let nativeChatUi: { setStatus?: (key: string, text: string | undefined) => void } | null = null
const nativeChatEndings = new Map<string, string>()
let nativeChatLastLive = new Set<string>()
let nativeChatRosterText = ''
let nativeChatPublishQueued = false
function captureNativeChatUi(ctx): void {
  if (process.env.ORCA_STRUCTURED_SESSION && !isOmpRuntime()) nativeChatUi = ctx?.ui ?? null
}
function nativeChatRosterChanged(): void {
  if (!nativeChatUi || nativeChatPublishQueued) return
  nativeChatPublishQueued = true
  void Promise.resolve().then(() => {
    nativeChatPublishQueued = false
    const pendingEndings = new Map(nativeChatEndings)
    nativeChatEndings.clear()
    const subagents = (subagentPayload(NATIVE_CHAT_SUBAGENTS_BUDGET_BYTES, NATIVE_CHAT_ROSTER_MAX_ENTRIES, isNativeChatSubagentId).subagents as { id: string }[] | undefined) ?? []
    const nextLive = new Set(subagents.map((row) => row.id))
    const baseText = JSON.stringify({ subagents })
    let bytes = Buffer.byteLength(baseText)
    const endedEntries: [string, string][] = []
    const appendEnding = (id: string, status: string): void => {
      if (endedEntries.length >= NATIVE_CHAT_ROSTER_MAX_ENTRIES || nextLive.has(id) || id !== id.trim() || !isNativeChatSubagentId(id)) return
      const entryBytes = Buffer.byteLength(JSON.stringify(id) + ':' + JSON.stringify(status)) + (endedEntries.length === 0 ? NATIVE_CHAT_ENDED_FIELD_BYTES : 1)
      if (bytes + entryBytes > NATIVE_CHAT_ROSTER_MAX_BYTES) return
      bytes += entryBytes
      endedEntries.push([id, status])
    }
    for (const [id, status] of pendingEndings) {
      if (nativeChatLastLive.has(id)) appendEnding(id, status)
    }
    for (const [id, status] of pendingEndings) {
      if (!nativeChatLastLive.has(id)) appendEnding(id, status)
    }
    const text = endedEntries.length > 0 ? JSON.stringify({ subagents, ended: Object.fromEntries(endedEntries) }) : baseText
    if (text === nativeChatRosterText) return
    nativeChatLastLive = nextLive
    nativeChatRosterText = text
    try {
      nativeChatUi?.setStatus?.('orca-subagents', text)
    } catch {}
  })
}

let sessionMetadata: Record<string, unknown> = {}
let runtimeOmpSessionMetadata: Record<string, unknown> = {}

function updateSessionMetadata(ctx: unknown): void {
  const sessionManager = (ctx as { sessionManager?: { getSessionId?: () => unknown; getSessionFile?: () => unknown } } | null)?.sessionManager
  const sessionId = sessionManager?.getSessionId?.()
  const sessionFile = sessionManager?.getSessionFile?.()
  sessionMetadata = typeof sessionId === 'string' && sessionId ? {
    session_id: sessionId,
    ...(typeof sessionFile === 'string' && sessionFile ? { session_file: sessionFile } : {}),
  } : {}
}

function updateRuntimeOmpSessionMetadata(ctx: unknown): void {
  if (!isOmpRuntime()) return
  const sessionManager = (ctx as { sessionManager?: { getSessionId?: () => unknown; getSessionFile?: () => unknown } } | null)?.sessionManager
  const sessionId = sessionManager?.getSessionId?.()
  const sessionFile = sessionManager?.getSessionFile?.()
  runtimeOmpSessionMetadata = typeof sessionId === 'string' && sessionId && typeof sessionFile === 'string' && sessionFile ? { session_id: sessionId, session_file: sessionFile } : {}
  trackModelSession(runtimeOmpSessionMetadata.session_id)
  updateModelMetadata(ctx)
}

function getPostSessionMetadata(ompRuntime: boolean): Record<string, unknown> {
  return ompRuntime ? { ...runtimeOmpSessionMetadata, ...modelMetadata } : sessionMetadata
}

function getPersistedSessionMetadata(metadata: Record<string, unknown>): Record<string, unknown> {
  const sessionFile = metadata.session_file
  if (typeof sessionFile !== 'string' || !sessionFile) return {}
  try {
    const fs = require('fs')
    // Pi announces paths before creating transcripts; recheck each post so completed turns become resumable.
    return fs.existsSync(sessionFile) ? metadata : {}
  } catch {
    return {}
  }
}


// Stat/mtime caching avoids reparsing endpoint files during streaming events.
let cachedEndpointKey = ''
let cachedEndpointValues: Record<string, string> | null = null

function readEndpointFile(): Record<string, string> | null {
  const path = process.env.ORCA_AGENT_HOOK_ENDPOINT
  if (!path) return null
  try {
    const fs = require('fs')
    try {
      const stat = fs.statSync(path)
      const cacheKey = stat.mtimeMs + ':' + stat.size + ':' + stat.ino
      if (cacheKey === cachedEndpointKey && cachedEndpointValues) {
        return cachedEndpointValues
      }
      const contents: string = fs.readFileSync(path, 'utf8')
      const out: Record<string, string> = {}
      for (const line of contents.split(/\r?\n/)) {
        // Accept POSIX KEY=VALUE and Windows set KEY=VALUE; strip mixed-EOL carriage returns.
        const m = line.match(/^(?:set\s+)?([A-Z0-9_]+)=(.*)$/)
        if (m) out[m[1]] = m[2].replace(/\r$/, '')
      }
      cachedEndpointKey = cacheKey
      cachedEndpointValues = out
      return out
    } catch (ioErr) {
      cachedEndpointKey = ''
      cachedEndpointValues = null
      throw ioErr
    }
  } catch (err: unknown) {
    const code = (err as { code?: string } | null)?.code
    if (err && code !== 'ENOENT' && !warnedBadEndpoint) {
      warnedBadEndpoint = true
      console.warn('[orca-pi-status] failed to parse endpoint file:', (err as Error).message)
    }
    return null
  }
}

function resolveHookCoords() {
  const fileEnv = readEndpointFile() || {}
  return {
    port: fileEnv.ORCA_AGENT_HOOK_PORT || process.env.ORCA_AGENT_HOOK_PORT,
    token: fileEnv.ORCA_AGENT_HOOK_TOKEN || process.env.ORCA_AGENT_HOOK_TOKEN,
    env: fileEnv.ORCA_AGENT_HOOK_ENV || process.env.ORCA_AGENT_HOOK_ENV || '',
    version: fileEnv.ORCA_AGENT_HOOK_VERSION || process.env.ORCA_AGENT_HOOK_VERSION || '',
  }
}

function processName(value: unknown): string {
  return String(value || '').split(/[\\/]/).pop()?.toLowerCase() || ''
}

const CONFIGURED_HOOK_PATH = '/hook/pi'
let cachedOmpRuntime: boolean | null = null

function isOmpRuntime(): boolean {
  if (cachedOmpRuntime !== null) return cachedOmpRuntime
  if (CONFIGURED_HOOK_PATH === '/hook/omp') {
    cachedOmpRuntime = true
    return true
  }
  const executableNames = [
    processName(process.title),
    processName(process.env._),
    processName(process.argv[1]),
    processName(process.argv[0])
  ]
  cachedOmpRuntime = executableNames.some((name) =>
    ['omp', 'omp.js', 'omp.sh', 'omp.cmd', 'omp.exe', 'omp.bat'].includes(name)
  )
  return cachedOmpRuntime
}

function resolveHookPath(ompRuntime: boolean): string {
  // Bare-shell OMP may run inside a configured Pi pane.
  if (ompRuntime) return '/hook/omp'
  return CONFIGURED_HOOK_PATH
}

function post(hookEventName: string, extra: Record<string, unknown> = {}, final = false): void {
  const ompRuntime = isOmpRuntime()
  const metadata = getPostSessionMetadata(ompRuntime)
  if (final) {
    pushFinalPost({ revision: postQueue.postRevision, attempts: 0, delivered: false, hookEventName, extra, metadata, ompRuntime, final })
    drainPosts()
    return
  }
  // New turns supersede same-session completions preserved across reload.
  if (hookEventName === 'before_agent_start' || hookEventName === 'agent_start') retireTurnCompletionPosts(metadata)
  // Model changes must not erase an unacknowledged completion in the latest-only slot.
  const previousCompletion = postQueue.latestPost?.hookEventName === 'agent_end' && !postQueue.latestPost.delivered && postQueue.latestPost.metadata.session_id === metadata.session_id
  const resolvedExtra = { ...extra, ...(!ompRuntime && piUiPromptDepth > 0 ? { ui_prompt_active: true } : {}) }
  const resolvedEventName = ompRuntime && hookEventName === 'model_select' && previousCompletion ? 'agent_end' : hookEventName
  if (postQueue.pluginToolHooksWanted) {
    if ((postQueue.orderedPosts?.length ?? 0) === 0) cancelPostRetry()
    if (postQueue.pendingPost) {
      enqueueOrderedPost({ ...postQueue.pendingPost, fromOrdered: true })
      postQueue.pendingPost = null
    }
    const entry: HookPost = {
      revision: ++postQueue.postRevision,
      attempts: 0,
      delivered: false,
      hookEventName: resolvedEventName,
      extra: resolvedExtra,
      metadata,
      ompRuntime,
      fromOrdered: true,
    }
    enqueueOrderedPost(entry)
    postQueue.latestPost = entry
    drainPosts()
    return
  }
  cancelPostRetry()
  postQueue.pendingPost = {
    revision: ++postQueue.postRevision,
    attempts: 0,
    delivered: false,
    hookEventName: resolvedEventName,
    // Every coalesced snapshot must retain current modal state.
    extra: resolvedExtra,
    metadata,
    ompRuntime,
  }
  postQueue.latestPost = postQueue.pendingPost
  drainPosts()
}

async function postOnce(
  hookEventName: string,
  extra: Record<string, unknown>,
  metadata: Record<string, unknown>,
  ompRuntime: boolean,
  final: boolean
): Promise<void> {
  const coords = resolveHookCoords()
  const paneKey = process.env.ORCA_PANE_KEY
  if (!coords.port || !coords.token || !paneKey) return
  const url = `http://127.0.0.1:${coords.port}${resolveHookPath(ompRuntime)}`
  const bodyWith = (subagents: Record<string, unknown>): string => JSON.stringify({
    paneKey,
    launchToken: process.env.ORCA_AGENT_LAUNCH_TOKEN || '',
    tabId: process.env.ORCA_TAB_ID || '',
    worktreeId: process.env.ORCA_WORKTREE_ID || '',
    env: coords.env,
    version: coords.version,
    payload: { hook_event_name: hookEventName, ...(ompRuntime ? metadata : getPersistedSessionMetadata(metadata)), ...subagents, ...extra },
  })
  const bareBody = bodyWith({})
  const body = final ? bareBody : bodyWith(subagentPayload(HOOK_BODY_BUDGET_BYTES - Buffer.byteLength(bareBody)))
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
  let timeout: ReturnType<typeof setTimeout> | undefined
  const timeoutPromise = new Promise<never>((_resolve, reject) => {
    timeout = setTimeout(() => {
      controller?.abort()
      reject(new Error('Orca hook delivery timed out'))
    }, HOOK_POST_TIMEOUT_MS)
    if (typeof timeout.unref === 'function') timeout.unref()
  })
  try {
    const response = await Promise.race([
      fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Orca-Agent-Hook-Token': coords.token,
        },
        body,
        ...(controller ? { signal: controller.signal } : {}),
      }),
      timeoutPromise,
    ])
    if (!response.ok) throw new Error('Orca hook HTTP ' + response.status)
    const wantedHeader = response.headers?.get?.('x-orca-tool-hooks')
    if (wantedHeader === '1') postQueue.pluginToolHooksWanted = true
    else if (wantedHeader === '0') disablePluginToolHooks()
  } catch (error) {
    // After WSL loopback failure, retry through host curl.exe; WSL fallback does not support plugin tool hooks.
    if (!isWslRuntime()) throw error
    await postViaWindowsCurl(body, ompRuntime)
    disablePluginToolHooks()
  } finally {
    if (timeout) clearTimeout(timeout)
  }
}

// WSL identity and host curl availability are process-constant; avoid repeated filesystem probes on failed delivery.
let cachedIsWslRuntime: boolean | null = null
let cachedWindowsCurlPath: string | null | undefined

function isWslRuntime(): boolean {
  if (cachedIsWslRuntime !== null) return cachedIsWslRuntime
  cachedIsWslRuntime = detectWslRuntime()
  return cachedIsWslRuntime
}

function detectWslRuntime(): boolean {
  if (process.env.WSL_DISTRO_NAME) return true
  try {
    const fs = require('fs')
    for (const path of ['/proc/sys/kernel/osrelease', '/proc/version']) {
      try {
        const contents = String(fs.readFileSync(path, 'utf8'))
        if (/microsoft|wsl/i.test(contents)) return true
      } catch {
      }
    }
  } catch {
    return false
  }
  return false
}

function resolveWindowsCurlPath(): string | null {
  if (cachedWindowsCurlPath !== undefined) return cachedWindowsCurlPath
  try {
    const fs = require('fs')
    const curlPath = '/mnt/c/Windows/System32/curl.exe'
    cachedWindowsCurlPath = fs.existsSync(curlPath) ? curlPath : null
  } catch {
    cachedWindowsCurlPath = null
  }
  return cachedWindowsCurlPath
}

// Convert /mnt/<drive>/... or \\wsl.localhost without spawning wslpath; fall back to wslpath only when WSL_DISTRO_NAME is absent.
function toWindowsPath(posixPath: string): string | null {
  const driveMatch = posixPath.match(/^\/mnt\/([a-zA-Z])\/(.*)$/)
  if (driveMatch) {
    return `${driveMatch[1].toUpperCase()}:\\${driveMatch[2].replace(/\//g, '\\')}`
  }
  const distro = process.env.WSL_DISTRO_NAME
  if (distro && posixPath.startsWith('/')) {
    return `\\\\wsl.localhost\\${distro}${posixPath.replace(/\//g, '\\')}`
  }
  try {
    const { execFileSync } = require('child_process')
    const out = String(execFileSync('wslpath', ['-w', posixPath], { encoding: 'utf8', timeout: 2000 })).trim()
    if (out) return out
  } catch {
  }
  return null
}

function escapeCurlConfigToken(token: string): string {
  return token.replace(/[\r\n]/g, ' ').replace(/\\/g, '\\\\').replace(/"/g, '\\"')
}

// Keep the hook token off WSL /proc/<pid>/cmdline: reuse matching Windows endpoint.curl or an owner-only mkdtemp dir.
function prepareWindowsCurlConfig(windowsToken: string): { winPath: string; cleanup: () => void } | null {
  const fs = require('fs')
  const path = require('path')
  const os = require('os')
  const expectedLine = `header = "X-Orca-Agent-Hook-Token: ${escapeCurlConfigToken(windowsToken)}"`
  const endpoint = process.env.ORCA_AGENT_HOOK_ENDPOINT
  if (endpoint && /^\/mnt\/[a-zA-Z]\//.test(endpoint)) {
    const sibling = path.join(path.dirname(endpoint), 'endpoint.curl')
    try {
      if (String(fs.readFileSync(sibling, 'utf8')).trim() === expectedLine) {
        const winPath = toWindowsPath(sibling)
        if (winPath) return { winPath, cleanup: () => {} }
      }
    } catch {
    }
  }
  let tmpDir: string | null = null
  try {
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'orca-wsl-curl-'))
    try { fs.chmodSync(tmpDir, 0o700) } catch {}
    const tmpPath = path.join(tmpDir, 'endpoint.curl')
    fs.writeFileSync(tmpPath, `${expectedLine}\n`, { mode: 0o600 })
    const winPath = toWindowsPath(tmpPath)
    if (!winPath) {
      try { fs.rmSync(tmpDir, { recursive: true, force: true }) } catch {}
      return null
    }
    const dirToClean = tmpDir
    return {
      winPath,
      cleanup: () => { try { fs.rmSync(dirToClean, { recursive: true, force: true }) } catch {} }
    }
  } catch {
    if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }) } catch {} }
    return null
  }
}

// Guest loopback may not reach Windows Orca; retry through host curl.exe.
async function postViaWindowsCurl(body: string, ompRuntime: boolean): Promise<void> {
  const curlPath = resolveWindowsCurlPath()
  const windowsPort = process.env.ORCA_AGENT_HOOK_PORT
  const windowsToken = process.env.ORCA_AGENT_HOOK_TOKEN
  if (!curlPath || !windowsPort || !windowsToken) throw new Error('Orca WSL hook bridge unavailable')
  // Stale guest endpoints must fall back to current host coordinates.
  const windowsUrl = `http://127.0.0.1:${windowsPort}${resolveHookPath(ompRuntime)}`
  const curlConfig = prepareWindowsCurlConfig(windowsToken)
  if (!curlConfig) throw new Error('Orca WSL hook config unavailable')
  try {
    await new Promise<void>((resolve, reject) => {
      const { spawn } = require('child_process')
      const child = spawn(
        curlPath,
        [
          '-sS', '--fail',
          // WSL interop needs a bounded, acknowledged delivery window.
          '--connect-timeout', '3',
          '--max-time', '10',
          '--noproxy', '127.0.0.1',
          '-o', 'NUL',
          '-X', 'POST',
          '-K', curlConfig.winPath,
          '-H', 'Content-Type: application/json',
          '--data-binary', '@-',
          windowsUrl
        ],
        { stdio: ['pipe', 'ignore', 'ignore'] }
      )
      const timer = setTimeout(() => {
        try { child.kill() } catch {}
        reject(new Error('Orca WSL hook delivery timed out'))
      }, 11000)
      if (typeof timer.unref === 'function') timer.unref()
      const fail = (error: Error): void => { clearTimeout(timer); reject(error) }
      child.on('error', fail)
      child.stdin.on('error', fail)
      child.on('close', (code: number | null) => {
        clearTimeout(timer)
        if (code === 0) resolve(); else reject(new Error('Orca WSL hook exit ' + code))
      })
      child.stdin.end(body)
    })
  } finally {
    curlConfig.cleanup()
  }
}

function statusInputReferencesCredentialPath(value: string): boolean {
  const path = value.replace(/\\/g, '/')
  return /(?:^|[^a-z0-9_.-]|\$(?:[a-z_][a-z0-9_]*|[0-9]))\.(?:ssh|ssh-mcp)(?=$|[^a-z0-9_.-])/i.test(path) ||
    /\.mcp-secrets\.env(?=$|[^a-z0-9_.-])/i.test(path) ||
    /(?:^|[^a-z0-9_.-]|\$(?:[a-z_][a-z0-9_]*|[0-9]))\.omp-backups-archive\/omp-bak-keyfile(?=$|[^a-z0-9_.-])/i.test(path)
}

function sanitizeStatusToolInput(input: unknown): unknown {
  const ancestors = new WeakSet<object>()
  let remainingNodes = 4096
  let remainingChars = 262144
  function checkText(text: string): void {
    remainingChars -= text.length
    if (remainingChars < 0 || statusInputReferencesCredentialPath(text)) throw new Error('redact')
  }
  function copy(value: unknown, depth: number): unknown {
    if (--remainingNodes < 0 || depth > 64) throw new Error('redact')
    if (typeof value === 'string') { checkText(value); return value }
    if (value === null || value === undefined || typeof value === 'boolean') return value
    if (typeof value === 'number' && Number.isFinite(value)) return value
    if (typeof value !== 'object' || ancestors.has(value)) throw new Error('redact')
    const array = Array.isArray(value)
    if (array) {
      const length = Object.getOwnPropertyDescriptor(value, 'length')?.value
      if (!Number.isSafeInteger(length) || length < 0 || length > remainingNodes) throw new Error('redact')
      remainingNodes -= length
    }
    const prototype = Object.getPrototypeOf(value)
    if (!array && prototype !== null) {
      const constructor = Object.getOwnPropertyDescriptor(prototype, 'constructor')
      if (Object.getPrototypeOf(prototype) !== null || !constructor || !('value' in constructor) ||
          typeof constructor.value !== 'function' ||
          Object.getOwnPropertyDescriptor(constructor.value, 'name')?.value !== 'Object') {
        throw new Error('redact')
      }
    }
    ancestors.add(value)
    // Copy data descriptors only; never return an object that can run toJSON later.
    const result = array ? [] : Object.create(null)
    if (array) Object.setPrototypeOf(result, null)
    for (const key of Reflect.ownKeys(value)) {
      if (typeof key !== 'string') throw new Error('redact')
      checkText(key)
      const descriptor = Object.getOwnPropertyDescriptor(value, key)
      if (!descriptor || !('value' in descriptor)) throw new Error('redact')
      const copied = copy(descriptor.value, depth + 1)
      Object.defineProperty(result, key, { value: copied, enumerable: descriptor.enumerable,
        writable: true, configurable: key !== 'length' || !array })
    }
    ancestors.delete(value)
    return result
  }
  try { return copy(input, 0) } catch { return { redacted: true } }
}
// Preview only assistant text; reasoning and tool parts have separate surfaces.
function extractAssistantText(message: unknown): string {
  if (!message || typeof message !== 'object') return ''
  const content = (message as { content?: unknown }).content
  if (typeof content === 'string') return content
  if (!Array.isArray(content)) return ''
  let out = ''
  for (const part of content) {
    if (part && typeof part === 'object' && (part as { type?: unknown }).type === 'text') {
      const text = (part as { text?: unknown }).text
      if (typeof text === 'string') out += text
    }
  }
  return out
}

// Reclaim inherited dead owner PIDs only on ESRCH; all other probe results must suppress duplicate reporting.
function isStatusOwnerAlive(pid: string): boolean {
  const parsed = Number(pid)
  if (!Number.isSafeInteger(parsed) || parsed < 1 || parsed > 0x7fffffff) return false
  if (typeof process.kill !== 'function') return true
  try {
    process.kill(parsed, 0)
    return true
  } catch (err: unknown) {
    return (err as { code?: string } | null)?.code !== 'ESRCH'
  }
}

// Inherited pane identity permits only the lead process; PID equality retains in-process reloads.
export default function (pi): void {
  const ownerPid = process.env.ORCA_PI_STATUS_OWNED
  const selfPid = String(process.pid)
  if (ownerPid && ownerPid !== selfPid && isStatusOwnerAlive(ownerPid)) return
  process.env.ORCA_PI_STATUS_OWNED = selfPid
  resetPostQueue()
  const piEventBus = (pi as { events?: { __orcaPiSubagents?: SubagentRoster; __orcaPiSubagentsHeard?: boolean; __orcaPiRunnerExitsHeard?: boolean; on?: (name: string, handler: (event: unknown) => void) => void } }).events
  const runStateHome: { __orcaPiSubagents?: SubagentRoster } | undefined = isOmpRuntime() ? piEventBus : (globalThis as { __orcaPiSubagents?: SubagentRoster })
  const busRoster = piEventBus?.__orcaPiSubagents
  const lifecycleState: SubagentRoster = busRoster ?? runStateHome?.__orcaPiSubagents ?? { active: new Set<string>(), waiting: false }
  if (runStateHome) runStateHome.__orcaPiSubagents = lifecycleState
  const subagentDetails = (lifecycleState.details ??= new Map<string, SubagentDetail>())
  lifecycleState.runGeneration ??= 0
  lifecycleState.endedRunGeneration ??= 0
  lifecycleState.completionPostedGeneration ??= -1
  subagentRoster ??= lifecycleState
  const ownsPaneRoster = subagentRoster === lifecycleState
  const registration = {}
  function resetSubagentRoster(): void {
    clearRunnerExitCheck()
    clearHeldTurnRepostCheck()
    lifecycleState.active.clear()
    lifecycleState.exited?.clear()
    subagentDetails.clear()
    lifecycleState.waiting = false
    nativeChatRosterChanged()
  }
  if (ownsPaneRoster && piEventBus?.on && !piEventBus.__orcaPiSubagentsHeard && !busRoster?.listener) {
    piEventBus.__orcaPiSubagentsHeard = true
    piEventBus.on('task:subagent:lifecycle', (event: unknown) => lifecycleState.onEvent?.(event))
    piEventBus.on('subagent:async-started', (event: unknown) => lifecycleState.onEvent?.(event, 'started'))
    piEventBus.on('subagent:async-complete', (event: unknown) => lifecycleState.onEvent?.(event, 'completed'))
  }
  if (ownsPaneRoster && piEventBus?.on && !piEventBus.__orcaPiRunnerExitsHeard && !busRoster?.runnerExitListener) {
    piEventBus.__orcaPiRunnerExitsHeard = true
    piEventBus.on('subagent:process-terminal', (event: unknown) => lifecycleState.onRunnerExit?.(event))
  }
  // SessionManager survives reload/new/resume; task children own a different instance.
  function sessionProvenance(ctx): { manager: unknown; id?: string; file?: string; parent?: string } | undefined {
    const manager = ctx?.sessionManager
    if (!manager || typeof manager !== 'object') return undefined
    const id = typeof manager.getSessionId === "function" ? manager.getSessionId() : undefined
    const file = typeof manager.getSessionFile === "function" ? manager.getSessionFile() : undefined
    const header = typeof manager.getHeader === "function" ? manager.getHeader() : undefined
    return { manager, id, file, parent: typeof header?.parentSession === "string" ? header.parentSession : undefined }
  }

  function ownsSessionStatus(ctx, event?, name?): boolean {
    const omp = isOmpRuntime()
    if (omp && ctx?.agentKind === "sub") return false
    const current = sessionProvenance(ctx)
    if (!current) return true
    // Child transcripts cannot become the pane resume root, even when their callbacks arrive first.
    if (omp && current.parent) return false
    // Keep ownership through module reload and shutdown while child sessions drain.
    const key = Symbol.for('orca.omp.status-session-owners')
    let owners = Reflect.get(globalThis, key)
    if (!(owners instanceof Map)) {
      owners = new Map()
      Reflect.set(globalThis, key, owners)
    }
    const pane = JSON.stringify([process.env.ORCA_PANE_KEY, process.env.ORCA_AGENT_LAUNCH_TOKEN])
    const owner = owners.get(pane)
    if (owner && owner.manager !== current.manager) {
      if (omp) return false
      // Only the lead runtime replaces its SessionManager for /new, /resume and /fork; Pi subagents start with reason startup.
      const replaced = name === "session_start" && ["new", "resume", "fork"].includes(event?.reason)
      if (!replaced && (current.id === undefined || current.id !== owner.id)) return false
    }
    owners.set(pane, current)
    return true
  }

  function onStatus(name, handler): void {
    pi.on(name, (event, ctx) => {
      if (!ownsSessionStatus(ctx, event, name)) return
      lifecycleState.ownsPane = true
      return handler(event, ctx)
    })
  }

  onStatus('session_start', () => {})

  const onOmpSessionChange = (event, ctx) => {
    if (!isOmpRuntime()) return
    if (event?.reason === 'fork' || event?.reason === 'resume') {
      if (isTurnInFlight()) {
        lifecycleState.endedRunGeneration = lifecycleState.runGeneration
        postAgentEndOnce()
      }
    } else {
      closeOutRun()
    }
    updateRuntimeOmpSessionMetadata(ctx)
  }
  pi.on('session_switch', onOmpSessionChange)
  pi.on('session_branch', onOmpSessionChange)
  onStatus('session_shutdown', (event) => {
    clearPendingAgentEndCheck()
    clearHeldTurnRepostCheck()
    if (isOmpRuntime()) {
      clearRunnerExitCheck()
      resetPostQueue()
      return
    }
    piUiPromptDepth = 0
    const reason = (event as { reason?: unknown } | null)?.reason
    const target = (event as { targetSessionFile?: unknown } | null)?.targetSessionFile
    const keepsSession = reason === 'reload' || (reason === 'resume' && typeof target === 'string' && target === sessionMetadata.session_file)
    if (!keepsSession) clearRunnerExitCheck()
    if (keepsSession || reason === 'quit') {
      resetPostQueue()
      return
    }
    closeOutRun(sessionMetadata.session_file)
    lifecycleState.onEvent = undefined
  })

  if (isOmpRuntime() && typeof pi.registerCommand === 'function' && typeof pi.setModel === 'function') {
    let latestModelRequest = 0
    pi.registerCommand('orca-model', {
      description: 'Switch the model selected in Orca',
      handler: async (selector, ctx) => {
        const request = ++latestModelRequest
        const wanted = selector.trim()
        const findModel = () => ctx.modelRegistry.getAvailable().find((candidate) => candidate.provider + '/' + candidate.id === wanted)
        let model = findModel()
        // Why: the picker lists models after discovery, but this session's registry may still be filling in.
        if (!model && typeof ctx.modelRegistry.awaitBackgroundRefresh === 'function') {
          if (ctx.modelRegistry.isBackgroundRefreshPending?.() !== false) ctx.ui.notify('Waiting for model discovery...', 'info')
          await ctx.modelRegistry.awaitBackgroundRefresh()
          // Why: a newer pick made while this one waited must win.
          if (request !== latestModelRequest) return
          model = findModel()
        }
        if (!model) {
          ctx.ui.notify('Model is no longer available. Refresh the Orca model picker.', 'error')
          return
        }
        if (!await pi.setModel(model)) {
          ctx.ui.notify('Could not switch model: no API key is available.', 'error')
          return
        }
        updateRuntimeOmpSessionMetadata(ctx)
        updateModelMetadata({ model })
        post('model_select')
      }
    })
    ompModelSwitchSupported = true
  }
  onStatus('session_start', (event, ctx) => {
    updateSessionMetadata(ctx)
    piUiPromptDepth = 0
    captureNativeChatUi(ctx)
    syncHeldTurnRepostCheck()
    // Reload replaces registration without ending the turn; preserve status and unread state.
    if (event.reason === 'reload') return
    clearToolCallInputState()
    post('session_start')
    replyFinishedAt = undefined
    restoreParkedSubagents()
    if (lifecycleState.waiting) post('agent_start')
  })

  onStatus('before_agent_start', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    post('before_agent_start', { prompt: event.prompt ?? '' })
  })

  onStatus('agent_start', (_event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    clearPendingAgentEndCheck()
    lifecycleState.waiting = false
    lifecycleState.runGeneration += 1
    piUiPromptDepth = 0
    piTurnInFlight = true
    replyFinishedAt = undefined
    post('agent_start')
  })

  function readToolCallId(event: unknown, key: string): string | undefined {
    if (!event || typeof event !== 'object') return undefined
    const value = (event as Record<string, unknown>)[key]
    return typeof value === 'string' && value.length > 0 ? (value.length > 256 ? Buffer.from(value.slice(0, 256), 'utf8').toString('utf8') : value) : undefined
  }

  function toolCallIdentity(toolCallId?: string, parentToolCallId?: string): Record<string, string> {
    return {
      ...(toolCallId ? { tool_call_id: toolCallId } : {}),
      ...(parentToolCallId ? { parent_tool_call_id: parentToolCallId } : {}),
    }
  }

  function deleteCachedToolInput(toolCallId: string): void {
    const prev = toolInputsByCallId.get(toolCallId)
    if (!prev) return
    toolInputsByCallId.delete(toolCallId)
    cachedToolInputBytes = Math.max(0, cachedToolInputBytes - prev.bytes)
  }

  function rememberToolInput(toolCallId: string | undefined, input: unknown): void {
    if (!toolCallId || input === undefined) return
    const bytes = Buffer.byteLength(toolCallId) + estimateJsonBytes(input)
    if (bytes > MAX_CACHED_TOOL_INPUT_BYTES) return
    deleteCachedToolInput(toolCallId)
    while (toolInputsByCallId.size >= MAX_CACHED_TOOL_INPUTS || cachedToolInputBytes + bytes > MAX_CACHED_TOOL_INPUT_BYTES) {
      const oldest = toolInputsByCallId.keys().next().value
      if (oldest === undefined) break
      deleteCachedToolInput(oldest)
    }
    toolInputsByCallId.set(toolCallId, { value: input, bytes })
    cachedToolInputBytes += bytes
  }

  function takeToolInput(toolCallId: string | undefined): unknown {
    if (!toolCallId) return undefined
    const entry = toolInputsByCallId.get(toolCallId)
    if (!entry) return undefined
    deleteCachedToolInput(toolCallId)
    return entry.value
  }

  function rememberCompletedToolResult(toolCallId: string): void {
    completedToolResultCallIds.delete(toolCallId)
    if (completedToolResultCallIds.size >= MAX_COMPLETED_TOOL_RESULTS) {
      const oldest = completedToolResultCallIds.values().next().value
      if (oldest !== undefined) completedToolResultCallIds.delete(oldest)
    }
    completedToolResultCallIds.add(toolCallId)
  }

  onStatus('tool_execution_start', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (isOmpRuntime() && !isTurnInFlight()) return
    const sanitized = sanitizeStatusToolInput(event?.args)
    if (!postQueue.pluginToolHooksWanted) {
      post('tool_execution_start', { tool_name: event?.toolName, tool_input: sanitized })
      return
    }
    const toolCallId = readToolCallId(event, 'toolCallId')
    const parentToolCallId = readToolCallId(event, 'parentToolCallId')
    rememberToolInput(toolCallId, sanitized)
    post('tool_execution_start', {
      tool_name: event?.toolName,
      tool_input: sanitized,
      ...toolCallIdentity(toolCallId, parentToolCallId),
    })
  })

  onStatus('tool_call', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (isOmpRuntime() && !isTurnInFlight()) return
    const sanitized = sanitizeStatusToolInput(event?.input)
    if (!postQueue.pluginToolHooksWanted) {
      post('tool_call', { tool_name: event?.toolName, tool_input: sanitized })
      return
    }
    const toolCallId = readToolCallId(event, 'toolCallId')
    const parentToolCallId = readToolCallId(event, 'parentToolCallId')
    rememberToolInput(toolCallId, sanitized)
    post('tool_call', {
      tool_name: event?.toolName,
      tool_input: sanitized,
      ...toolCallIdentity(toolCallId, parentToolCallId),
    })
  })

  // Nested eval/codemode tools (with or without parentToolCallId) emit tool_result without tool_execution_end.
  onStatus('tool_result', (event, ctx) => {
    if (!postQueue.pluginToolHooksWanted) return
    const toolCallId = readToolCallId(event, 'toolCallId')
    if (!toolCallId) return
    updateRuntimeOmpSessionMetadata(ctx)
    if (isOmpRuntime() && !isTurnInFlight()) return
    const parentToolCallId = readToolCallId(event, 'parentToolCallId')
    const cachedInput = takeToolInput(toolCallId)
    const sanitized = event && typeof event === 'object' && 'input' in event && event.input !== undefined
      ? sanitizeStatusToolInput(event.input)
      : cachedInput
    rememberCompletedToolResult(toolCallId)
    post('tool_execution_end', {
      tool_name: event?.toolName,
      ...toolCallIdentity(toolCallId, parentToolCallId),
      ...(sanitized !== undefined ? { tool_input: sanitized } : {}),
    })
  })

  onStatus('tool_execution_end', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (isOmpRuntime() && !isTurnInFlight()) return
    if (!postQueue.pluginToolHooksWanted) {
      post('tool_execution_end', { tool_name: event?.toolName })
      return
    }
    const toolCallId = readToolCallId(event, 'toolCallId')
    if (toolCallId && completedToolResultCallIds.delete(toolCallId)) return
    const parentToolCallId = readToolCallId(event, 'parentToolCallId')
    const cachedInput = takeToolInput(toolCallId)
    post('tool_execution_end', {
      tool_name: event?.toolName,
      ...toolCallIdentity(toolCallId, parentToolCallId),
      ...(cachedInput !== undefined ? { tool_input: cachedInput } : {}),
    })
  })

  onStatus('tool_approval_requested', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (!isOmpRuntime()) return
    post('tool_approval_requested', {
      tool_name: event.toolName,
      reason: event.reason,
      approval_mode: event.approvalMode,
    })
  })

  onStatus('tool_approval_resolved', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (!isOmpRuntime()) return
    post('tool_approval_resolved', {
      tool_name: event.toolName,
      approved: event.approved,
      is_idle: !isTurnInFlight() && !isHeldByChildren(),
    })
  })

  const OMP_PLAN_REVIEW_ANSWER_PREFIX = "\u001b]7503;orca-plan-review;"
  const OMP_PLAN_REVIEW_DISMISS = "dismiss"
  let ompPlanReview: { reviewId: string; stopInput: () => void } | null = null

  onStatus('plan_review_requested', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    ompPlanReview?.stopInput()
    ompPlanReview = null
    if (!isOmpRuntime() || typeof ctx?.resolvePlanReview !== 'function' || typeof ctx?.ui?.onTerminalInput !== 'function') return
    const reviewId = event.reviewId
    const stopInput = ctx.ui.onTerminalInput((data) => {
      if (typeof data !== 'string' || !data.startsWith(OMP_PLAN_REVIEW_ANSWER_PREFIX)) return undefined
      const [answerId, choice] = data.slice(OMP_PLAN_REVIEW_ANSWER_PREFIX.length).replace(/\x07$/, '').split(';')
      if (answerId !== reviewId) return { consume: true }
      if (choice === OMP_PLAN_REVIEW_DISMISS) return { data: '\x1b' }
      ctx.resolvePlanReview(reviewId, choice)
      return { consume: true }
    })
    ompPlanReview = { reviewId, stopInput }
    post('plan_review_requested', {
      review_id: reviewId,
      plan: event.planContent,
      options: (event.options ?? []).filter((option) => !option.disabled).map((option) => ({ id: option.id, label: option.label })),
    })
  })

  onStatus('plan_review_resolved', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (!ompPlanReview || ompPlanReview.reviewId !== event.reviewId) return
    ompPlanReview.stopInput()
    ompPlanReview = null
    let isIdle = true
    try {
      if (typeof ctx?.isIdle === 'function') isIdle = ctx.isIdle() === true
    } catch {}
    post('plan_review_resolved', { is_idle: isIdle })
  })

  onStatus('ui_prompt_start', () => {
    // Idle utility dialogs are not agent work; do not create a completion boundary for them.
    if (isOmpRuntime() || !piTurnInFlight) return
    piUiPromptDepth++
    if (piUiPromptDepth > 1) return
    post('ui_prompt_start')
  })

  onStatus('ui_prompt_end', (_event, ctx) => {
    if (isOmpRuntime() || piUiPromptDepth === 0) return
    piUiPromptDepth--
    if (piUiPromptDepth > 0) return
    // Session-switching dialogs can invalidate ctx.isIdle; trust local no-turn state when no later end event can correct it.
    let isIdle = !piTurnInFlight
    try {
      if (!isIdle && typeof ctx?.isIdle === 'function') isIdle = ctx.isIdle() === true
    } catch {
      // Invalidated runners cannot answer; retain local state.
    }
    // Pi can be idle while its children still own the run.
    isIdle &&= !isHeldByChildren()
    post('ui_prompt_end', { is_idle: isIdle })
  })

  // Why: set only from a finished reply until its settle post, so a later /compact names no old turn.
  let replyFinishedAt: number | undefined
  let replyAborted = false

  function takeCompletedReplyFields(): Record<string, unknown> {
    const fields = replyAborted
      ? { interrupted: true }
      : replyFinishedAt === undefined ? {} : { turn_completed_at: replyFinishedAt }
    replyFinishedAt = undefined
    replyAborted = false
    return fields
  }

  // Why: a run cut off mid-tool, failed or aborted has no finished reply to announce.
  function recordReplyFinish(event): void {
    let reply: { stopReason?: unknown; errorMessage?: unknown } | undefined
    for (const message of Array.isArray(event?.messages) ? event.messages : []) {
      if (message?.role === 'assistant') reply = message
    }
    const finished = reply?.stopReason === 'stop' || reply?.stopReason === 'length'
    replyFinishedAt = finished && !isOmpRuntime() ? Date.now() : undefined
    replyAborted = reply?.stopReason === 'aborted' || (reply?.stopReason === 'error' && /aborted/i.test(String(reply?.errorMessage ?? '')))
  }

  onStatus('session_before_compact', (event, ctx) => {
    if (replyFinishedAt === undefined || isHeldByChildren()) return
    if (event?.willRetry === true || event?.reason === 'overflow') return
    if (typeof ctx?.hasPendingMessages === 'function' && ctx.hasPendingMessages()) return
    post('compaction_start', { turn_completed_at: replyFinishedAt })
  })

  pi.on('model_select', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (!isOmpRuntime()) return
    updateModelMetadata(event)
    post('model_select')
  })

  // message_end finalizes preview text before agent_end, so dashboards see the latest reply sooner.
  onStatus('message_end', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (event.message?.role !== 'assistant') return
    const text = extractAssistantText(event.message)
    if (!text) return
    post('message_end', { role: 'assistant', text })
  })

  // Modern Pi stays busy through retry/compaction; OMP willContinue bypasses this legacy-idle recheck.
  const AGENT_END_IDLE_RECHECK_MS = 25
  const AGENT_END_IDLE_RECHECK_MAX_MS = 250
  let agentSettledSupported = false
  let agentEndIdleRecheckMs = AGENT_END_IDLE_RECHECK_MS
  let pendingAgentEndCheck: ReturnType<typeof setTimeout> | null = null
  let pendingAgentEndContext: { isIdle: () => boolean } | null = null

  function clearPendingAgentEndCheck(): void {
    if (pendingAgentEndCheck !== null) clearTimeout(pendingAgentEndCheck)
    pendingAgentEndCheck = null
    pendingAgentEndContext = null
  }
  const RUNNER_EXIT_GRACE_MS = 2000
  const HELD_TURN_REPOST_INTERVAL_MS = 600000
  const HELD_TURN_MAX_QUIET_MS = 24 * 60 * 60 * 1000
  function clearRunnerExitCheck(): void {
    if (lifecycleState.runnerExitCheck != null) clearTimeout(lifecycleState.runnerExitCheck)
    lifecycleState.runnerExitCheck = null
  }
  function clearHeldTurnRepostCheck(): void {
    if (lifecycleState.heldTurnRepostCheck != null) clearTimeout(lifecycleState.heldTurnRepostCheck)
    lifecycleState.heldTurnRepostCheck = null
  }
  function syncHeldTurnRepostCheck(): void {
    if (!isHeldByChildren()) {
      clearHeldTurnRepostCheck()
      return
    }
    if (lifecycleState.heldTurnRepostCheck != null) return
    lifecycleState.heldTurnRepostCheck = setTimeout(() => {
      lifecycleState.heldTurnRepostCheck = null
      if (Date.now() - (lifecycleState.lastChildEventAt ??= Date.now()) >= HELD_TURN_MAX_QUIET_MS) return
      if (lifecycleState.waiting) postSubagentsUpdate()
      syncHeldTurnRepostCheck()
    }, HELD_TURN_REPOST_INTERVAL_MS)
    if (typeof lifecycleState.heldTurnRepostCheck.unref === 'function') lifecycleState.heldTurnRepostCheck.unref()
  }
  function forgetSubagent(id: string): void {
    lifecycleState.active.delete(id)
    lifecycleState.exited?.delete(id)
    subagentDetails.delete(id)
    nativeChatRosterChanged()
    syncHeldTurnRepostCheck()
  }
  function postSubagentsUpdate(): void {
    if (!hasQueuedPost()) post('subagents_update')
  }
  function forgetFinishedOmpSubagents(ctx): boolean {
    const live = new Set<unknown>()
    try {
      const running = ctx?.getAsyncJobSnapshot?.()?.running
      if (!Array.isArray(running)) return false
      for (const job of running) {
        if (job?.type !== 'task') continue
        if (typeof job.agentId !== 'string') return false
        live.add(job.agentId)
      }
      const registry = pi.pi?.AgentRegistry?.global?.()
      if (typeof registry?.get !== 'function') return false
      for (const id of lifecycleState.active) {
        const session = registry.get(id)?.session
        if (session?.isStreaming === true || session?.hasPendingAsyncWork?.() === true) live.add(id)
      }
    } catch {
      return false
    }
    let wasVisible = false
    for (const id of lifecycleState.active) {
      if (live.has(id)) continue
      wasVisible ||= isVisibleSubagent(lifecycleState, id)
      forgetSubagent(id)
    }
    return wasVisible
  }
  const readLabel = (value: unknown): string | undefined => typeof value === 'string' && value.trim() ? value : undefined
  lifecycleState.onEvent = (event: unknown, forcedStatus?: string): void => {
    if (!event || typeof event !== 'object') return
    const record = event as { id?: unknown; runId?: unknown; agent?: unknown; description?: unknown; workflowKey?: unknown; mode?: unknown; parentWorkflowRunId?: unknown; success?: unknown; state?: unknown }
    const id = typeof record.id === 'string' && record.id ? record.id : typeof record.runId === 'string' ? record.runId : ''
    const status = forcedStatus ?? (event as { status?: unknown }).status
    if (!id) return
    if (isOmpRuntime() && !lifecycleState.ownsPane) return
    lifecycleState.lastChildEventAt = Date.now()
    if (status === 'started') {
      lifecycleState.active.add(id)
      if (!subagentDetails.has(id)) subagentDetails.set(id, { agentType: readLabel(record.agent), description: readLabel(record.description) ?? readLabel(record.workflowKey) ?? (isOmpRuntime() ? id : undefined), startedAt: Date.now(), workflow: record.mode === 'workflow', parent: readLabel(record.parentWorkflowRunId), registration })
      nativeChatRosterChanged()
      syncHeldTurnRepostCheck()
      if (!isTurnInFlight() && (isOmpRuntime() || lifecycleState.runGeneration === 0 || lifecycleState.completionPostedGeneration === lifecycleState.runGeneration)) {
        lifecycleState.waiting = true
        lifecycleState.completionPostedGeneration = -1
      }
      post('agent_start', forcedStatus === 'started' ? { subagent_started: true } : {})
      return
    }
    if (status !== 'completed' && status !== 'failed' && status !== 'aborted') return
    let wasVisible = isVisibleSubagent(lifecycleState, id)
    if (nativeChatUi) nativeChatEndings.set(id, status !== 'completed' || record.success !== false ? status : record.state === 'stopped' || record.state === 'paused' ? 'aborted' : 'failed')
    forgetSubagent(id)
    for (const [childId, detail] of subagentDetails) {
      if (detail.parent !== id || detail.registration === registration) continue
      wasVisible ||= isVisibleSubagent(lifecycleState, childId)
      forgetSubagent(childId)
    }
    if (lifecycleState.waiting && postAgentEndOnce()) return
    if (wasVisible) postSubagentsUpdate()
  }
  lifecycleState.onRunnerExitSettled = (): void => {
    if (lifecycleState.waiting) postAgentEndOnce()
  }
  lifecycleState.onRunnerExit = (event: unknown): void => {
    const runId = event && typeof event === 'object' ? (event as { runId?: unknown }).runId : undefined
    if (typeof runId !== 'string' || !lifecycleState.active.has(runId)) return
    lifecycleState.lastChildEventAt = Date.now()
    if (!lifecycleState.exited) lifecycleState.exited = new Set<string>()
    const wasVisible = isVisibleSubagent(lifecycleState, runId)
    lifecycleState.exited.add(runId)
    nativeChatRosterChanged()
    if (wasVisible) postSubagentsUpdate()
    if (!lifecycleState.waiting) return
    clearRunnerExitCheck()
    lifecycleState.runnerExitCheck = setTimeout(() => {
      lifecycleState.runnerExitCheck = null
      lifecycleState.onRunnerExitSettled?.()
    }, RUNNER_EXIT_GRACE_MS)
    if (typeof lifecycleState.runnerExitCheck.unref === 'function') lifecycleState.runnerExitCheck.unref()
  }
  function isHeldByChildren(): boolean {
    return lifecycleState.active.size > 0
  }

  function isTurnInFlight(): boolean {
    return lifecycleState.runGeneration !== lifecycleState.endedRunGeneration
  }

  function postAgentEndOnce(final = false): boolean {
    for (const id of lifecycleState.exited ?? []) forgetSubagent(id)
    if (isHeldByChildren()) {
      lifecycleState.waiting = true
      return false
    }
    lifecycleState.waiting = false
    if (lifecycleState.completionPostedGeneration === lifecycleState.endedRunGeneration) return false
    lifecycleState.completionPostedGeneration = lifecycleState.endedRunGeneration
    clearToolCallInputState()
    piTurnInFlight = false
    const replyFields = takeCompletedReplyFields()
    post('agent_end', final ? { session_boundary: true } : replyFields, final)
    return true
  }

  function restoreParkedSubagents(): void {
    const file = sessionMetadata.session_file
    if (typeof file !== 'string') return
    const parked = lifecycleState.parked?.get(file)
    if (!parked) return
    lifecycleState.parked?.delete(file)
    for (const [id, detail] of parked) {
      lifecycleState.active.add(id)
      subagentDetails.set(id, detail)
    }
    nativeChatRosterChanged()
    if (!isHeldByChildren()) return
    lifecycleState.lastChildEventAt = Date.now()
    syncHeldTurnRepostCheck()
    lifecycleState.waiting = true
    lifecycleState.completionPostedGeneration = -1
  }

  function closeOutRun(parkUnder?: unknown): void {
    const unsettled = lifecycleState.waiting || isTurnInFlight()
    if (typeof parkUnder === 'string' && isHeldByChildren()) {
      const parked = new Map<string, SubagentDetail>()
      for (const id of lifecycleState.active) {
        const detail = subagentDetails.get(id)
        if (detail && !lifecycleState.exited?.has(id)) parked.set(id, detail)
      }
      ;(lifecycleState.parked ??= new Map()).set(parkUnder, parked)
    }
    resetSubagentRoster()
    resetPostQueue()
    if (!unsettled) return
    lifecycleState.endedRunGeneration = lifecycleState.runGeneration
    postAgentEndOnce(true)
  }

  function checkPendingAgentEnd(): void {
    pendingAgentEndCheck = null
    const ctx = pendingAgentEndContext
    if (!ctx || agentSettledSupported || lifecycleState.completionPostedGeneration === lifecycleState.endedRunGeneration) {
      pendingAgentEndContext = null
      return
    }
    try {
      if (ctx.isIdle()) {
        pendingAgentEndContext = null
        postAgentEndOnce()
        return
      }
    } catch {
      pendingAgentEndContext = null
      return
    }
    pendingAgentEndCheck = setTimeout(checkPendingAgentEnd, agentEndIdleRecheckMs)
    if (typeof pendingAgentEndCheck.unref === 'function') pendingAgentEndCheck.unref()
    agentEndIdleRecheckMs = Math.min(agentEndIdleRecheckMs * 2, AGENT_END_IDLE_RECHECK_MAX_MS)
  }

  onStatus('agent_settled', (_event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    agentSettledSupported = true
    clearPendingAgentEndCheck()
    postAgentEndOnce()
  })

  onStatus('agent_end', (event, ctx) => {
    updateRuntimeOmpSessionMetadata(ctx)
    if (event?.willContinue === true) {
      clearPendingAgentEndCheck()
      return
    }
    lifecycleState.endedRunGeneration = lifecycleState.runGeneration
    recordReplyFinish(event)
    if (isOmpRuntime()) {
      const prunedVisible = forgetFinishedOmpSubagents(ctx)
      if (!postAgentEndOnce() && prunedVisible) postSubagentsUpdate()
      return
    }
    if (agentSettledSupported) return
    if (!ctx || typeof ctx.isIdle !== 'function') {
      postAgentEndOnce()
      return
    }
    clearPendingAgentEndCheck()
    agentEndIdleRecheckMs = AGENT_END_IDLE_RECHECK_MS
    pendingAgentEndContext = ctx
    pendingAgentEndCheck = setTimeout(checkPendingAgentEnd, 0)
    if (typeof pendingAgentEndCheck.unref === 'function') pendingAgentEndCheck.unref()
  })
}

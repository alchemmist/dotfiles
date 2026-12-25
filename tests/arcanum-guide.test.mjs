import assert from 'node:assert/strict';
import test from 'node:test';
import setup from '../pi/extensions/arcanum-guide.ts';

const hooks = new Map();
setup({ on(name, fn) { assert.ok(!hooks.has(name)); hooks.set(name, fn); } });
hooks.get('session_start')();
hooks.get('session_start')();
const project = messages => hooks.get('context_with_system')({ messages })?.messages ?? messages;
const guide = (id, text = 'guide '.repeat(100)) => ({
  role: 'toolResult', toolName: 'mcp__devtools__arcanum_usage_guide', toolCallId: id,
  isError: false, content: [{ type: 'text', text }],
});

test('only repeated full guides shrink; no changes to history, system or dynamic tools', () => {
  const pr = { ...guide('pr'), toolName: 'mcp__devtools__arcanum_pr_data' };
  const messages = [{ role: 'system' }, guide('1'), pr, pr, guide('2')];
  const before = structuredClone(messages);
  const result = project(messages);
  assert.deepEqual(messages, before);
  assert.deepEqual(result.slice(0, 4), before.slice(0, 4));
  assert.equal(result[4].toolCallId, '2');
  assert.match(result[4].content[0].text, /не изменилась/);
  assert.deepEqual(project(messages), result);
  assert.equal(project(messages.slice(4))[0], messages[4]);
});

test('changes, errors, mixed content and folded references retain the next full guide', () => {
  for (const middle of [guide('2', 'new '.repeat(100)), { ...guide('2'), isError: true },
    { ...guide('2'), content: [...guide('2').content, {type: 'image'}] }, guide('2', 'read_ref(1)')]) {
    const messages = [guide('1'), middle, guide('3')];
    assert.equal(project(messages), messages);
  }
});

/* Telling the server how a practised fix ended, so the "Heute" plan counts it. One id per
   practised fix: a later "Meine Antwort passt auch" replaces its first result on the server. */

export function newPracticeId() {
  const random = Math.random().toString(36).slice(2, 10).padEnd(8, '0');
  return `fx-${Date.now().toString(36)}-${random}`;
}

/** Fire and forget: practice must never wait for (or fail because of) the network. */
export function logPracticeResult(id, { outcome, hintsUsed = 0 }, task = {}, send = globalThis.fetch) {
  if (!['correct', 'accepted', 'revealed', 'wrong'].includes(outcome) || typeof send !== 'function') return;
  send('/api/mira/practice/result', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    keepalive: true,
    body: JSON.stringify({
      id,
      outcome,
      category: String(task.category || '').slice(0, 80),
      hints_used: Math.min(5, Math.max(0, Number(hintsUsed) || 0))
    })
  }).catch(error => console.warn('[Practice] The result was not saved:', error));
}

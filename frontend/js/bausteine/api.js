/* The Bausteine endpoints. */

async function readJson(response) {
  if (!response.ok) {
    const error = new Error(`HTTP ${response.status}`);
    // The server's own sentence for the learner (missing key, model unreachable …).
    const body = await response.json().catch(() => null);
    error.detail = typeof body?.detail === 'string' ? body.detail : null;
    throw error;
  }
  return response.json();
}

const post = (url, body) => fetch(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body)
}).then(readJson);

const SENTENCES = '/api/mira/bausteine/sentences';

export async function fetchBausteine() {
  return readJson(await fetch('/api/mira/bausteine'));
}

/** outcome: 'correct' | 'helped' | 'wrong'. Returns the brick's new state. */
export async function sendReview(chunkId, outcome) {
  return readJson(await fetch('/api/mira/bausteine/review', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    keepalive: true,
    body: JSON.stringify({ chunk_id: chunkId, outcome })
  }));
}

/** source: 'tafel' | 'generated' | 'typed'. */
export const fetchSentences = async source => readJson(await fetch(`${SENTENCES}?source=${source}`));
export const sendTypedSentence = text => post(SENTENCES, { text });
export const writeSentences = (setId, count) => post(`${SENTENCES}/write`, { set_id: setId, count });
export const collectSentences = earlier => post(`${SENTENCES}/collect${earlier ? '?earlier=true' : ''}`);
export const splitSentence = id => post(`${SENTENCES}/${id}/split`);
export const removeSentence = async id => readJson(await fetch(`${SENTENCES}/${id}`, { method: 'DELETE' }));

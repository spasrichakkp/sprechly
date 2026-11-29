/* The Bausteine endpoints. */

async function readJson(response) {
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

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

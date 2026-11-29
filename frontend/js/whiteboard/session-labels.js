/* Tafel sessions (one per page load): ids, start times and picker labels. */

// tafel-<page load ms>-<random>; the server only needs it to be unique.
export function createTafelSessionId() {
  return `tafel-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function tafelSessionStart(session) {
  const legacyDay = /^legacy-(\d{4})-(\d{2})-(\d{2})$/.exec(session.id);
  if (legacyDay) return new Date(Number(legacyDay[1]), Number(legacyDay[2]) - 1, Number(legacyDay[3]));
  const pageLoad = /^tafel-(\d{10,})-/.exec(session.id);
  if (pageLoad) return new Date(Number(pageLoad[1]));
  return session.started_at ? new Date(session.started_at) : null;
}

export const TAFEL_KIND_LABELS = { einfach_reden: 'Einfach Reden', b1: 'B1 Prüfung' };

export function tafelFixCount(session) {
  const rewrites = session?.rewrite_count || 0;
  // Cards without a mistake list that are no rewrites (old ones) count as one each.
  const fixes = session?.fix_count || (rewrites ? 0 : session?.correction_count || 0);
  const parts = [];
  if (fixes) parts.push(`${fixes} Fehler`);
  if (rewrites) parts.push(`${rewrites}× besser gesagt`);
  return parts.join(' · ') || 'noch keine Fehler';
}

export function currentSessionLabel(sessionId, session) {
  const started = tafelSessionStart({ id: sessionId });
  const time = started ? started.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) : '';
  return `Diese Sitzung${time ? ` · seit ${time}` : ''} · ${tafelFixCount(session)}`;
}

export function pastSessionLabel(session) {
  const started = tafelSessionStart(session);
  const day = started ? started.toLocaleDateString('de-DE', { weekday: 'short', day: 'numeric', month: 'short' }) : '';
  const notes = session.item_count === 1 ? '1 Notiz' : `${session.item_count} Notizen`;
  const fixes = session.correction_count ? tafelFixCount(session) : notes;
  if (session.legacy) return `Ältere Tafel · ${day} · ${fixes}`;
  const time = started ? started.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) : '';
  const kinds = (session.kinds || []).map(kind => TAFEL_KIND_LABELS[kind] || kind).join(' + ');
  return [`${day}, ${time}`, kinds, fixes].filter(Boolean).join(' · ');
}

/* Line icons of both exam tabs (24×24, drawn in the current text colour). */
const PATHS = {
  speak: '<circle cx="9" cy="8" r="3.5"/><path d="M3 21v-1.5A5.5 5.5 0 0 1 8.5 14h1a5.5 5.5 0 0 1 5.5 5.5V21"/><path d="M15.500 5.5a4 4 0 0 1 0 5.5M18.500 3a8 8 0 0 1 0 10.5"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
  ear: '<path d="M6.5 9a5.500 5.500 0 0 1 11 0c0 3-2.8 3.800-3.600 6.200-.6 1.800-.6 4.800-3.400 4.800A2.500 2.500 0 0 1 8 17.500"/><path d="M9.500 9a2.500 2.500 0 0 1 5 0c0 1.500-1.500 2-2 3"/>',
  chat: '<path d="M14 4H5a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h1v3l4-3h4a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2Z"/><path d="M19 9a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-1v3l-3.500-3H12"/>',
  people: '<circle cx="9" cy="8" r="3.2"/><path d="M3.5 20a5.5 5.5 0 0 1 11 0"/><path d="M16 5.3a3.2 3.2 0 0 1 0 5.9M17.5 14.2a5.5 5.5 0 0 1 3 5.8"/>',
  examiner: '<circle cx="12" cy="7" r="3.5"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/><path d="m12 14-1.500 2 1.500 4.500 1.500-4.500L12 14Z"/>',
  clipboard: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2.5h6V4M8.5 10h7M8.5 13.5h7M8.5 17h4"/>',
  hello: '<path d="M8 13V5.500a1.500 1.500 0 0 1 3 0V11m0-6.500a1.500 1.500 0 0 1 3 0V11m0-5a1.500 1.500 0 0 1 3 0v8a7 7 0 0 1-7 7c-2.500 0-4-1-5.500-3l-2.2-3a1.500 1.500 0 0 1 2.400-1.800L8 15.500"/>',
  story: '<path d="M3 5.500c3-1.500 6-1 9 1 3-2 6-2.500 9-1V19c-3-1.500-6-1-9 1-3-2-6-2.500-9-1V5.500Z"/><path d="M12 6.500V20"/>',
  scale: '<path d="M12 4v17M7.5 21h9M5 6.5h14"/><path d="m5 6.5-3 7a3 3 0 0 0 6 0l-3-7ZM19 6.500l-3 7a3 3 0 0 0 6 0l-3-7Z"/>',
  plan: '<rect x="3.5" y="5" width="17" height="16" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="m8.5 15.5 2.3 2.3 4.7-4.600"/>',
  trophy: '<path d="M8 4h8v5a4 4 0 0 1-8 0V4Z"/><path d="M8 6H4.500v1A3.500 3.500 0 0 0 8 10.500M16 6h3.500v1a3.500 3.500 0 0 1-3.500 3.500M12 13v4M8 21h8M9.500 21l.5-4h4l.5 4"/>',
  clock: '<circle cx="12" cy="12" r="8.500"/><path d="M12 7.500V12l3 2"/>',
  bell: '<path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4l2-2Z"/><path d="M10 21a2 2 0 0 0 4 0"/>',
  history: '<path d="M3.500 12a8.500 8.500 0 1 0 2.600-6.100L3.500 8.500"/><path d="M3.500 4v4.500H8M12 8v4.500l3 1.800"/>',
  check: '<path d="m5 12.500 4.500 4.500L19 7.500"/>',
  back: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
  chevron: '<path d="m9 6 6 6-6 6"/>',
  pen: '<path d="M4 20l1-4.5L15.5 5a2.1 2.1 0 0 1 3 3L8 18.5 4 20Z"/><path d="m13.5 7 3 3M13 20h7"/>',
  blocks: '<rect x="3.5" y="4" width="7" height="7" rx="1.5"/><rect x="13.5" y="4" width="7" height="7" rx="1.5"/><rect x="3.5" y="14" width="7" height="6" rx="1.5"/><path d="M13.5 17h7"/>',
  chart: '<path d="M4 4v16h16"/><path d="m7 15 3.500-4 3 2.500L19 7"/>',
};

export const icon = name => `<svg class="ex-icon" viewBox="0 0 24 24" aria-hidden="true">${PATHS[name] || ''}</svg>`;

function requestLegal(path, data) {
  return erpApi(path, data, 'POST', { notifyChanges: false, signal: AbortSignal.timeout(95000) });
}

function legalSourceList(sources, start = 1) {
  const list = document.createElement('ol');
  list.className = 'legal-source-list';
  list.start = start;
  for (const source of sources) {
    const item = document.createElement('li');
    const url = URL.canParse(source.url) ? new URL(source.url) : null;
    const official = url?.protocol === 'https:' && url.hostname.endsWith('.go.kr');
    const title = document.createElement(official ? 'a' : 'span');
    title.textContent = source.title;
    if (official) {
      title.href = url.href;
      title.target = '_blank';
      title.rel = 'noopener noreferrer';
    }
    item.append(title);
    if (source.kind || source.date) {
      const metadata = document.createElement('small');
      metadata.textContent = [source.kind, source.date].filter(Boolean).join(' · ');
      item.append(metadata);
    }
    if (source.excerpt) {
      const excerpt = document.createElement('p');
      excerpt.className = 'legal-source-excerpt';
      excerpt.textContent = source.excerpt;
      item.append(excerpt);
    }
    list.append(item);
  }
  return list;
}

function legalAnswerDetails(result) {
  const details = document.createElement('div');
  details.className = 'legal-answer-details';
  for (const [label, entries] of [['검토할 쟁점', result.issues], ['확인할 사실', result.questions]]) {
    if (!Array.isArray(entries) || !entries.length) continue;
    const heading = document.createElement('strong');
    heading.textContent = label;
    const list = document.createElement('ul');
    for (const entry of entries) {
      const item = document.createElement('li');
      item.textContent = entry;
      list.append(item);
    }
    details.append(heading, list);
  }
  if (result.suggested_draft) {
    const heading = document.createElement('strong');
    heading.textContent = '제안 문구';
    const wording = document.createElement('blockquote');
    wording.textContent = result.suggested_draft;
    details.append(heading, wording);
  }
  const sources = Array.isArray(result.sources) ? result.sources.filter(source => source?.title) : [];
  if (!sources.length) return details;
  const heading = document.createElement('strong');
  const needsEvidence = ['unavailable', 'insufficient', 'needs_info'].includes(result.status);
  heading.textContent = needsEvidence ? '관련 공식 자료' : '답변 근거';
  details.append(heading, legalSourceList(sources.slice(0, 3)));
  if (sources.length > 3) {
    const disclosure = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = `근거 더 보기 (전체 ${sources.length}개)`;
    disclosure.append(summary, legalSourceList(sources.slice(3), 4));
    details.append(disclosure);
  }
  return details;
}

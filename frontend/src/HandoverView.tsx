import { Fragment, useCallback, useEffect, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { formatDateTime, type Lang } from './i18n';

// Shift handover (申し送り): readable on screen, and an A4 sheet for print / save as PDF.
// Content comes from POST /handovers/generate: LLM-organised facts, filtered to cited
// events, with notable items flagged by rule on the backend.

type Person = { id: string; name: string; name_en?: string };
type Item = { text?: string; event_ids?: string[]; event_id?: string; resident_ids?: string[]; resident_id?: string; resident_name?: string; occurred_at?: string; notable?: boolean; request_text?: string; status?: string; created_at?: string };
export type Handover = {
  id: string; summary_text?: string; lang?: Lang; period_start?: string; period_end?: string; created_at?: string;
  author?: { name?: string; name_en?: string | null }; cited_event_ids?: string[];
  sections?: Partial<Record<SectionKey, Item[]>>;
};
type SectionKey = 'observations' | 'care_done' | 'open_requests' | 'follow_up';
const SECTIONS: SectionKey[] = ['observations', 'follow_up', 'open_requests', 'care_done'];

const FACILITY = { ja: 'さくら苑', en: 'Sakura-en' };
const L = {
  ja: {
    title: '申し送り', report: '申し送り書', exportPdf: 'PDFで保存', period: '対象期間', created: '作成', author: '作成者', facility: '施設',
    summary: '要約', notable: '要注意', none: '記録なし', time: '時刻', resident: '利用者', content: '内容', request: '依頼内容', status: '状況',
    handedBy: '申し送り者', receivedBy: '受け手', confirmedAt: '確認日時', sources: '根拠記録 {n}件',
    footnote: '確定済みの記録のみをAIが整理したものです。評価・診断は含みません。',
    sections: { observations: '観察・注意事項', care_done: '実施したケア', open_requests: '未対応の依頼', follow_up: '引き継ぎ事項' },
    status_: { submitted: '未対応', acknowledged: '確認済み', in_progress: '対応中' } as Record<string, string>,
  },
  en: {
    title: 'Handover', report: 'Shift handover', exportPdf: 'Save as PDF', period: 'Period', created: 'Created', author: 'Prepared by', facility: 'Facility',
    summary: 'Summary', notable: 'Attention', none: 'Nothing recorded', time: 'Time', resident: 'Resident', content: 'Details', request: 'Request', status: 'Status',
    handedBy: 'Handed over by', receivedBy: 'Received by', confirmedAt: 'Confirmed at', sources: '{n} source records',
    footnote: 'Organised by AI from confirmed records only. Contains no assessments or diagnoses.',
    sections: { observations: 'Observations & alerts', care_done: 'Care completed', open_requests: 'Open requests', follow_up: 'Follow-up' },
    status_: { submitted: 'Not yet seen', acknowledged: 'Acknowledged', in_progress: 'In progress' } as Record<string, string>,
  },
};

const time = (value: string | undefined, lang: Lang) => value ? formatDateTime(value, lang, { hour: '2-digit', minute: '2-digit' }) : '';
const dateTime = (value: string | undefined, lang: Lang) => formatDateTime(value, lang, { month: 'short', day: 'numeric', weekday: 'short', hour: '2-digit', minute: '2-digit' });
function period(data: Handover, lang: Lang) {
  if (!data.period_start || !data.period_end) return '—';
  return `${dateTime(data.period_start, lang)} – ${time(data.period_end, lang)}`;
}

// Bold every resident name mentioned in a sentence, so the reader can scan by person.
function highlightNames(text: string, people: Person[]): ReactNode {
  const names = people.flatMap((p) => [p.name, p.name.replace(/\s+/g, ''), p.name_en || '']).filter((n) => n.length > 1).sort((a, b) => b.length - a.length);
  if (!names.length) return text;
  const pattern = new RegExp(`(${names.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'g');
  return text.split(pattern).map((part, i) => names.includes(part) ? <strong key={i}>{part}</strong> : <Fragment key={i}>{part}</Fragment>);
}
function residentNames(item: Item, people: Person[], lang: Lang) {
  const ids = item.resident_ids || (item.resident_id ? [item.resident_id] : []);
  if (ids.length > 2) return ids.length === people.length && people.length > 0 ? (lang === 'ja' ? `全員（${ids.length}名）` : `All (${ids.length})`) : (lang === 'ja' ? `${ids.length}名` : `${ids.length} residents`);
  const found = ids.map((id) => people.find((p) => p.id === id)).filter((p): p is Person => !!p);
  if (!found.length) return item.resident_name || '';
  return found.map((p) => (lang === 'en' && p.name_en ? p.name_en : p.name)).join(lang === 'ja' ? '、' : ', ');
}

function HandoverPrint({ data, people }: { data: Handover; people: Person[] }) {
  const lang: Lang = data.lang || 'ja'; const s = L[lang]; const sections = data.sections || {};
  return <article className="handover-print" aria-hidden="true">
    <header className="hp-head">
      <h1>{s.report}</h1>
      <table className="hp-meta"><tbody>
        <tr><th>{s.facility}</th><td>{FACILITY[lang]}</td><th>{s.period}</th><td>{period(data, lang)}</td></tr>
        <tr><th>{s.author}</th><td>{(lang === 'en' && data.author?.name_en) || data.author?.name || '—'}</td><th>{s.created}</th><td>{dateTime(data.created_at, lang)}</td></tr>
      </tbody></table>
    </header>
    {data.summary_text && <section className="hp-summary"><h2>{s.summary}</h2><p>{data.summary_text}</p></section>}
    {SECTIONS.map((key) => {
      const items = sections[key] || [];
      if (key === 'follow_up' && !items.length) return null;
      return <section key={key} className="hp-section"><h2>{s.sections[key]}<span>{items.length}</span></h2>
        {!items.length ? <p className="hp-none">{s.none}</p> : key === 'open_requests'
          ? <table className="hp-table"><thead><tr><th className="hp-who">{s.resident}</th><th>{s.request}</th><th className="hp-status">{s.status}</th></tr></thead>
              <tbody>{items.map((item, i) => <tr key={i}><td className="hp-who">{residentNames(item, people, lang)}</td><td>{item.request_text ? `「${item.request_text}」` : item.text}</td><td className="hp-status">{s.status_[item.status || ''] || item.status || ''}</td></tr>)}</tbody></table>
          : <table className="hp-table"><thead><tr><th className="hp-time">{s.time}</th><th className="hp-who">{s.resident}</th><th>{s.content}</th></tr></thead>
              <tbody>{items.map((item, i) => <tr key={i} className={item.notable ? 'hp-notable' : ''}><td className="hp-time">{time(item.occurred_at, lang)}</td><td className="hp-who">{residentNames(item, people, lang)}</td><td>{item.notable && <b className="hp-flag">【{s.notable}】</b>}{item.text}</td></tr>)}</tbody></table>}
      </section>;
    })}
    <footer className="hp-foot">
      <table className="hp-sign"><tbody><tr><th>{s.handedBy}</th><td /><th>{s.receivedBy}</th><td /><th>{s.confirmedAt}</th><td /></tr></tbody></table>
      <p>{s.footnote} {s.sources.replace('{n}', String(data.cited_event_ids?.length || 0))}</p>
    </footer>
  </article>;
}

export function HandoverView({ data, people, uiLang }: { data: Handover; people: Person[]; uiLang: Lang }) {
  const lang: Lang = data.lang || uiLang; const s = L[lang]; const ui = L[uiLang]; const sections = data.sections || {};
  const exportPdf = useCallback(() => {
    const previous = document.title; const stamp = (data.period_end || data.created_at || '').slice(0, 16).replace('T', '_').replace(':', '');
    document.title = `${L[lang].title}_${stamp}`; // becomes the PDF's default file name
    document.body.classList.add('printing-handover');
    const restore = () => { document.title = previous; document.body.classList.remove('printing-handover'); window.removeEventListener('afterprint', restore); };
    window.addEventListener('afterprint', restore);
    window.print();
  }, [data, lang]);
  useEffect(() => () => document.body.classList.remove('printing-handover'), []);
  return <div className="handover-result">
    <div className="handover-head">
      <div><strong>{s.title}</strong><span>{period(data, lang)}{data.author?.name ? ` · ${(lang === 'en' && data.author.name_en) || data.author.name}` : ''}</span></div>
      <button type="button" className="button small secondary" onClick={exportPdf}>{ui.exportPdf}</button>
    </div>
    {data.summary_text && <p className="handover-summary">{highlightNames(data.summary_text, people)}</p>}
    <div className="handover-sections">{SECTIONS.map((key) => {
      const items = sections[key] || [];
      if (key === 'follow_up' && !items.length) return null;
      return <section key={key} className={`handover-section section-${key}`}>
        <h4>{s.sections[key]}<span className="handover-count">{items.length}</span></h4>
        {!items.length ? <p className="empty-state">{s.none}</p> : <ul>{items.map((item, i) => key === 'open_requests'
          ? <li key={i}><span className="handover-who">{residentNames(item, people, lang)}</span><span className="handover-text">{item.request_text ? `「${item.request_text}」` : item.text}</span><span className={`badge status-${item.status || 'unknown'}`}>{s.status_[item.status || ''] || item.status}</span></li>
          : <li key={i} className={item.notable ? 'notable' : ''}>{item.occurred_at && <time>{time(item.occurred_at, lang)}</time>}<span className="handover-text">{item.notable && <span className="handover-flag">{s.notable}</span>}{highlightNames(item.text || '', people)}</span></li>)}</ul>}
      </section>;
    })}</div>
    <p className="microcopy handover-sources">{s.footnote} {s.sources.replace('{n}', String(data.cited_event_ids?.length || 0))}</p>
    {createPortal(<HandoverPrint data={data} people={people} />, document.body)}
  </div>;
}

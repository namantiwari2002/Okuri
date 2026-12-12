import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, json } from './api';
import { EventEditor, categoryBadge, fieldLabel, fieldText, optionLabel } from './EventEditor';
import type { CategorySchema, DraftEvent } from './EventEditor';
import { ProfilePanel } from './ProfilePanel';
import { LifePreview } from './LifePreview';
import { FormPrint } from './FormPrint';
import { formatDateTime, useI18n, type Lang } from './i18n';

type Resident = { id: string; name: string; name_kana?: string; name_en?: string; room?: string; open_requests?: number; flags?: Array<{ rule: string; label: string; days?: string[]; event_ids: string[] }> };
type Staff = { id: string; name: string; name_en?: string; role: 'care_worker' | 'supervisor' | string };
type CareEvent = DraftEvent & { id?: string; temp_id?: string; occurred_at?: string | null; recorded_at?: string; status?: string; reporting_basis?: string; evidence_quote?: string; time_stated?: boolean | null; time_slot?: string | null };
type CareRequest = { id: string; text: string; category: string; status: string; created_at?: string; updated_at?: string; resident_name?: string; resident_id?: string };
type Timeline = { resident?: Resident; events: CareEvent[]; requests: CareRequest[] };
type ExtractResponse = { note_id: string; resident_id: string; text: string; normalized_text?: string | null; events: CareEvent[] };
type RequestResponse = CareRequest;
type SpeechRecognitionLike = { lang: string; continuous: boolean; interimResults: boolean; onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null; onerror: (() => void) | null; onend: (() => void) | null; start: () => void; stop: () => void };
type WindowWithSpeech = Window & { SpeechRecognition?: new () => SpeechRecognitionLike; webkitSpeechRecognition?: new () => SpeechRecognitionLike };
const QUESTION_KEYS = ['question.appetite', 'question.choking', 'question.medication', 'question.wandering', 'question.temperature', 'question.fluid', 'question.summary'] as const;
type Translate = ReturnType<typeof useI18n>['t'];

function errorText(error: unknown, t: Translate) { return error instanceof Error ? error.message : t('common.error'); }
function showValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'object') return readableEntry(value);
  return String(value);
}
function readableEntry(value: unknown): string {
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return String(value);
  if (Array.isArray(value)) return value.map(readableEntry).filter(Boolean).join(' · ');
  if (value && typeof value === 'object') return Object.entries(value as Record<string, unknown>).map(([key, item]) => `${key.replaceAll('_', ' ')}: ${readableEntry(item)}`).join(' · ');
  return '—';
}
function statusLabel(value: string | undefined, t: Translate) {
  const keyMap: Record<string, Parameters<Translate>[0]> = { submitted: 'status.submitted', acknowledged: 'status.acknowledged', in_progress: 'status.inProgress', completed: 'status.completed', cancelled: 'status.cancelled', unable: 'status.unable', confirmed: 'status.confirmed' };
  return keyMap[value || ''] ? t(keyMap[value!]) : value || '—';
}
function displayName(person: Resident | undefined, lang: Lang) {
  if (!person) return '';
  return lang === 'en' && person.name_en ? <>{person.name_en} <small className="resident-native-name">{person.name}</small></> : person.name;
}
function residentOptionName(person: Resident, lang: Lang) {
  return lang === 'en' && person.name_en ? `${person.name_en} (${person.name})` : person.name;
}

// Supervisor result table: internal ids hidden, times formatted, headers per language.
const RESULT_HEADERS: Record<string, { ja: string; en: string }> = {
  resident_name: { ja: '利用者', en: 'Resident' }, occurred_at: { ja: '日時', en: 'Time' }, created_at: { ja: '日時', en: 'Time' }, day: { ja: '日付', en: 'Date' },
  quote: { ja: '根拠となる記録', en: 'Recorded words' }, note_text: { ja: '元の記録', en: 'Original note' }, meal_slot: { ja: '食事', en: 'Meal' },
  staple_percent: { ja: '主食 %', en: 'Staple %' }, side_percent: { ja: '副食 %', en: 'Side %' }, overall_percent: { ja: '全体 %', en: 'Overall %' },
  intake_level: { ja: '摂取の程度', en: 'Intake level' }, status: { ja: '状態', en: 'Status' }, category: { ja: '種類', en: 'Type' }, value: { ja: '値', en: 'Value' },
  unit: { ja: '単位', en: 'Unit' }, vital_type: { ja: '項目', en: 'Measure' }, condition_code: { ja: '様子', en: 'Condition' }, issue_code: { ja: '内容', en: 'Issue' },
  outcome: { ja: '結果', en: 'Outcome' }, amount_ml: { ja: '量 (ml)', en: 'Amount (ml)' }, total_ml: { ja: '合計 (ml)', en: 'Total (ml)' }, text: { ja: '依頼内容', en: 'Request' },
};
function resultColumns(rows: Record<string, unknown>[]) {
  return Object.keys(rows[0]).filter((key) => key !== 'id' && !key.endsWith('_id') && !key.endsWith('_ids') && rows.some((row) => row[key] !== null && row[key] !== undefined && row[key] !== ''));
}
function resultHeader(key: string, lang: Lang) { return RESULT_HEADERS[key]?.[lang] ?? fieldLabel(key, lang); }
function resultCell(key: string, value: unknown, lang: Lang, t: Translate, residents: Resident[], schemas: CategorySchema[]) {
  if (key === 'resident_name' && typeof value === 'string') return requestResidentName(residents, undefined, value, lang);
  if (key === 'status' && typeof value === 'string') return statusLabel(value, t);
  const enumField = schemas.flatMap((schema) => schema.fields).find((field) => field.name === key && field.type === 'enum');
  if (enumField && value !== null && value !== undefined) return optionLabel(value, enumField, lang);
  const category = schemas.find((schema) => schema.category === value);
  if (key === 'category' && category) return lang === 'ja' ? category.label_ja : category.label_en;
  if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(value)) return displayTime(value, lang, t);
  return showValue(value);
}
function requestResidentName(residents: Resident[], residentId: string | undefined, residentName: string | undefined, lang: Lang) {
  const person = residents.find((item) => item.id === residentId || item.name === residentName || item.name_en === residentName);
  return person ? displayName(person, lang) : residentName || '';
}
function displayTime(value: string | null | undefined, lang: Lang, t: Translate) {
  return value ? formatDateTime(value, lang) : t('timeline.noTime');
}
function categoryName(category: string, t: Translate) {
  const key = `category.${category}` as Parameters<Translate>[0];
  return ['help', 'food_drink', 'toilet', 'comfort', 'activity', 'feeling_unwell', 'other'].includes(category) ? t(key) : category;
}
function summarizeEvent(event: CareEvent, schema: CategorySchema | undefined, lang: Lang) {
  const fields = schema?.fields || [];
  const value = (key: string) => event[key] === null || event[key] === undefined || event[key] === '' ? '' : String(event[key]);
  if (event.category === 'meal') {
    const slot = value('meal_slot') ? optionLabel(event.meal_slot, fields.find((field) => field.name === 'meal_slot'), lang) : '';
    const percentField = ['overall_percent', 'staple_percent', 'side_percent'].find((key) => value(key) !== '');
    const percentLabel = percentField ? fieldLabel(percentField, lang) : '';
    const percent = percentField ? `${percentLabel} ${value(percentField)}%` : value('intake_level') ? fieldText(event.intake_level, fields.find((field) => field.name === 'intake_level'), lang) : '';
    return [slot, percent].filter(Boolean).join(lang === 'ja' ? '・' : ' · ') || '—';
  }
  if (event.category === 'vital') {
    const type = fields.find((field) => field.name === 'vital_type');
    const vitalName = value('vital_type') ? optionLabel(event.vital_type, type, lang) : '';
    const unit = value('unit') || (event.vital_type === 'temperature' ? '°C' : event.vital_type === 'blood_pressure' ? 'mmHg' : '');
    return `${vitalName} ${value('value')}${event.vital_type === 'blood_pressure' && value('value2') ? ` / ${value('value2')}` : ''}${unit ? ` ${unit}` : ''}`.trim() || '—';
  }
  if (event.category === 'choking') {
    const trigger = value('trigger') ? optionLabel(event.trigger, fields.find((field) => field.name === 'trigger'), lang) : '';
    return [trigger, value('item_text') ? `(${value('item_text')})` : ''].filter(Boolean).join(' ') || '—';
  }
  const pieces = fields.filter((field) => !['note', 'assistance_level'].includes(field.name) && value(field.name) !== '').map((field) => {
    const label = fieldLabel(field.name, lang);
    const fieldValue = fieldText(event[field.name], field, lang);
    return `${label} ${fieldValue}`;
  });
  return pieces.join(lang === 'ja' ? ' · ' : ' · ') || (typeof event.note === 'string' ? event.note : '—');
}
function handoverEntry(value: unknown, lang: Lang, t: Translate, residents: Resident[]): string {
  if (Array.isArray(value)) return value.map((entry) => handoverEntry(entry, lang, t, residents)).filter(Boolean).join(' · ');
  if (!value || typeof value !== 'object') return readableEntry(value);
  const entry = value as Record<string, unknown>;
  const statement = entry.description || entry.text || entry.summary;
  const statementText = statement ? readableEntry(statement) : '';
  const matchingResident = residents.find((person) => person.id === entry.resident_id || person.name === entry.resident_name || person.name_en === entry.resident_name);
  const residentName = matchingResident ? residentOptionName(matchingResident, lang) : entry.resident_name ? readableEntry(entry.resident_name) : '';
  const summary = statementText.startsWith(`${residentName}:`) ? statementText : [residentName, statementText].filter(Boolean).join(' · ');
  const details = entry.details && typeof entry.details === 'object' && !Array.isArray(entry.details) ? entry.details as Record<string, unknown> : null;
  const formatField = (key: string, item: unknown) => {
    const labels: Record<string, string> = { incident_type: t('detail.incident_type'), injury_observed: t('detail.injury_observed'), location: t('detail.location'), condition: t('detail.condition'), vital_type: t('detail.vital_type'), value: t('detail.value'), status: t('detail.status') };
    const text = typeof item === 'boolean' ? (lang === 'ja' ? (item ? 'はい' : 'いいえ') : (item ? 'Yes' : 'No')) : typeof item === 'string' ? statusLabel(item, t) : readableEntry(item);
    return `${labels[key] || key.replaceAll('_', ' ')}: ${text}`;
  };
  const detailText = details ? Object.entries(details).filter(([key]) => !['id', 'event_ids', 'resident_id'].includes(key)).map(([key, item]) => formatField(key, item)).join(' · ') : '';
  const extraText = Object.entries(entry).filter(([key]) => !['id', 'event_ids', 'resident_id', 'request_id', 'created_at', 'resident_name', 'type', 'description', 'text', 'summary', 'details'].includes(key)).map(([key, item]) => formatField(key, item)).join(' · ');
  return [summary, detailText, extraText].filter(Boolean).join(' — ') || readableEntry(value);
}
function Status({ value }: { value?: string }) {
  const { t } = useI18n();
  return <span className={`badge status-${value || 'unknown'}`}>{statusLabel(value, t)}</span>;
}
function ErrorBox({ message }: { message: string }) { return <div className="error-box" role="alert">{message}</div>; }
function Loading({ label }: { label?: string }) { const { t } = useI18n(); return <div className="loading" role="status">{label || t('common.loading')}</div>; }
function PanelTitle({ eyebrow, children, aside }: { eyebrow?: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return <div className="panel-title">{eyebrow && <span className="eyebrow">{eyebrow}</span>}<div className="title-row"><h2>{children}</h2>{aside}</div></div>;
}
function useSpeech(onText: (text: string) => void, lang: string) {
  return useMemo(() => {
    const speechWindow = window as WindowWithSpeech;
    const Constructor = speechWindow.SpeechRecognition || speechWindow.webkitSpeechRecognition;
    if (!Constructor) return null;
    const instance = new Constructor(); instance.lang = lang; instance.continuous = true; instance.interimResults = true;
    instance.onresult = (event) => onText(Array.from(event.results).map((result) => result[0].transcript).join(''));
    return instance;
  }, [lang, onText]);
}
function LanguageToggle() {
  const { lang, setLang, t } = useI18n();
  return <div className="language-toggle" role="group" aria-label={t('language.label')}>
    <button type="button" className={lang === 'ja' ? 'active' : ''} aria-pressed={lang === 'ja'} onClick={() => setLang('ja')}>日本語</button>
    <span aria-hidden="true">|</span>
    <button type="button" className={lang === 'en' ? 'active' : ''} aria-pressed={lang === 'en'} onClick={() => setLang('en')}>English</button>
  </div>;
}

export default function App() {
  const { t } = useI18n();
  const translatorRef = useRef(t);
  translatorRef.current = t;
  const [role, setRole] = useState<'worker' | 'resident' | 'supervisor'>('worker');
  const [residents, setResidents] = useState<Resident[]>([]);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [schemas, setSchemas] = useState<CategorySchema[]>([]);
  const [schemaLoading, setSchemaLoading] = useState(true); const [schemaError, setSchemaError] = useState('');
  const [initialLoading, setInitialLoading] = useState(true); const [initialError, setInitialError] = useState('');
  const [residentId, setResidentId] = useState('');
  useEffect(() => { if (residents.length && !residentId) setResidentId(residents[0].id); }, [residents, residentId]);
  const loadLists = useCallback(async () => {
    setInitialLoading(true); setInitialError('');
    try { const [residentList, staffList] = await Promise.all([api<Resident[]>('/residents'), api<Staff[]>('/staff')]); setResidents(residentList); setStaff(staffList); }
    catch (error) { setInitialError(errorText(error, translatorRef.current)); }
    finally { setInitialLoading(false); }
  }, []);
  useEffect(() => { void loadLists(); }, [loadLists]);
  const loadSchemas = useCallback(async () => {
    setSchemaLoading(true); setSchemaError('');
    try { setSchemas(await api<CategorySchema[]>('/schema/categories')); }
    catch (error) { setSchemaError(errorText(error, translatorRef.current)); }
    finally { setSchemaLoading(false); }
  }, []);
  useEffect(() => { void loadSchemas(); }, [loadSchemas]);
  return <div className={`app-shell ${role === 'resident' ? 'resident-mode' : ''}`}>
    <header className="topbar">
      <a className="brand" href="#top" aria-label={t('brand.home')}><span className="brand-mark">お</span><span><strong>Okuri</strong><small>{t('brand.subtitle')}</small></span></a>
      <div className="topbar-controls"><nav className="role-switch" aria-label={t('role.select')}>
        <button className={role === 'worker' ? 'active' : ''} onClick={() => setRole('worker')}>{t('role.worker')}</button>
        <button className={role === 'resident' ? 'active' : ''} onClick={() => setRole('resident')}>{t('role.resident')}</button>
        <button className={role === 'supervisor' ? 'active' : ''} onClick={() => setRole('supervisor')}>{t('role.supervisor')}</button>
      </nav><LanguageToggle /></div>
    </header>
    <main id="top" className="main-content">
      {initialLoading && <Loading label={t('directory.loading')} />}
      {initialError && <div className="page-error"><ErrorBox message={t('directory.error', { error: initialError })} /><button className="button secondary" onClick={() => void loadLists()}>{t('common.retry')}</button></div>}
      {!initialLoading && !initialError && role === 'worker' && <WorkerView residents={residents} staff={staff} residentId={residentId} setResidentId={setResidentId} schemas={schemas} schemaLoading={schemaLoading} schemaError={schemaError} retrySchemas={() => void loadSchemas()} />}
      {!initialLoading && !initialError && role === 'resident' && <ResidentView residents={residents} residentId={residentId} setResidentId={setResidentId} />}
      {!initialLoading && !initialError && role === 'supervisor' && <SupervisorView residents={residents} residentId={residentId} setResidentId={setResidentId} schemas={schemas} />}
    </main>
    <footer>{t('footer')}</footer>
  </div>;
}

function WorkerView({ residents, staff, residentId, setResidentId, schemas, schemaLoading, schemaError, retrySchemas }: { residents: Resident[]; staff: Staff[]; residentId: string; setResidentId: (id: string) => void; schemas: CategorySchema[]; schemaLoading: boolean; schemaError: string; retrySchemas: () => void }) {
  const { lang, t } = useI18n();
  const workers = staff.filter((person) => person.role === 'care_worker');
  const [staffId, setStaffId] = useState(''); const [text, setText] = useState('');
  const [language, setLanguage] = useState<'ja-JP' | 'en-US'>(() => lang === 'ja' ? 'ja-JP' : 'en-US');
  useEffect(() => { setLanguage(lang === 'ja' ? 'ja-JP' : 'en-US'); }, [lang]);
  const [recording, setRecording] = useState(false); const [draft, setDraft] = useState<ExtractResponse | null>(null);
  const [extracting, setExtracting] = useState(false); const [saving, setSaving] = useState(false);
  const [extractError, setExtractError] = useState(''); const [saveError, setSaveError] = useState(''); const [savedMessage, setSavedMessage] = useState('');
  const [timeline, setTimeline] = useState<Timeline | null>(null); const [timelineLoading, setTimelineLoading] = useState(false); const [timelineError, setTimelineError] = useState('');
  const [requests, setRequests] = useState<CareRequest[]>([]); const [requestsLoading, setRequestsLoading] = useState(true); const [requestsError, setRequestsError] = useState(''); const [requestBusy, setRequestBusy] = useState('');
  const [handover, setHandover] = useState<Record<string, unknown> | null>(null); const [handoverLang, setHandoverLang] = useState<Lang | null>(null); const [handoverLoading, setHandoverLoading] = useState(false); const [handoverError, setHandoverError] = useState('');
  const speechBase = useRef('');
  const onSpeechText = useCallback((spoken: string) => setText(`${speechBase.current}${speechBase.current && spoken ? ' ' : ''}${spoken}`), []);
  const recognition = useSpeech(onSpeechText, language);
  const selectedResident = residents.find((person) => person.id === residentId);
  useEffect(() => { if (workers.length && !staffId) setStaffId(workers[0].id); }, [workers, staffId]);
  const loadTimeline = useCallback(async () => {
    if (!residentId) { setTimeline(null); return; }
    setTimelineLoading(true); setTimelineError(''); setTimeline(null);
    try { const data = await api<Timeline>(`/residents/${encodeURIComponent(residentId)}/timeline?days=7`); if (!data.resident || data.resident.id === residentId) setTimeline(data); }
    catch (error) { setTimelineError(errorText(error, t)); }
    finally { setTimelineLoading(false); }
  }, [residentId, t]);
  const loadRequests = useCallback(async () => {
    setRequestsLoading(true); setRequestsError('');
    try { setRequests(await api<CareRequest[]>('/requests?status=open')); }
    catch (error) { setRequestsError(errorText(error, t)); }
    finally { setRequestsLoading(false); }
  }, [t]);
  useEffect(() => { void loadTimeline(); }, [loadTimeline]); useEffect(() => { void loadRequests(); }, [loadRequests]);
  const toggleRecording = () => {
    if (!recognition) return;
    if (recording) { recognition.stop(); setRecording(false); }
    else { speechBase.current = text.trimEnd(); recognition.onend = () => setRecording(false); recognition.onerror = () => setRecording(false); recognition.start(); setRecording(true); }
  };
  const extract = async () => {
    setExtractError(''); setSavedMessage('');
    if (!residentId || !staffId || !text.trim()) { setExtractError(t('worker.requiredInput')); return; }
    setExtracting(true);
    try { setDraft(await api<ExtractResponse>('/notes/extract', json({ resident_id: residentId, staff_id: staffId, text: text.trim() }))); }
    catch (error) { setExtractError(errorText(error, t)); }
    finally { setExtracting(false); }
  };
  const confirm = async () => {
    if (!draft) return;
    setSaving(true); setSaveError(''); setSavedMessage('');
    try { await api<{ note_id: string; saved_event_ids: string[] }>(`/notes/${encodeURIComponent(draft.note_id)}/confirm`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ events: draft.events }) });
      setSavedMessage(t('worker.saved', { n: draft.events.length })); setDraft(null); setText(''); await loadTimeline();
    } catch (error) { setSaveError(errorText(error, t)); }
    finally { setSaving(false); }
  };
  const updateRequest = async (request: CareRequest, status: string) => {
    setRequestBusy(request.id); setRequestsError('');
    try { await api<CareRequest>(`/requests/${encodeURIComponent(request.id)}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status, staff_id: staffId }) }); await loadRequests(); }
    catch (error) { setRequestsError(errorText(error, t)); }
    finally { setRequestBusy(''); }
  };
  const generateHandover = async () => {
    if (!staffId) { setHandoverError(t('worker.selectStaff')); return; }
    setHandoverLoading(true); setHandoverError('');
    try { setHandover(await api<Record<string, unknown>>('/handovers/generate', json({ period_hours: 12, staff_id: staffId, lang }))); setHandoverLang(lang); }
    catch (error) { setHandoverError(errorText(error, t)); }
    finally { setHandoverLoading(false); }
  };
  return <>
    <section className="welcome-row"><div><p className="eyebrow">{lang === 'ja' ? 'さくら苑' : 'Sakura-en'}</p><h1>{t('worker.welcome')}</h1><p className="intro">{t('worker.intro')}</p></div><div className="welcome-stamp"><span>{t('worker.factsMarker')}</span><small>{t('worker.recordFacts')}</small></div></section>
    <div className="worker-grid"><section className="panel note-panel">
      <PanelTitle eyebrow={`01 · ${t('worker.recordMarker')}`} aside={<span className="quiet-label">{t('worker.draftNotice')}</span>}>{t('worker.careNote')}</PanelTitle>
      <div className="form-row"><label>{t('worker.resident')}<select value={residentId} onChange={(event) => { setResidentId(event.target.value); setDraft(null); }}><option value="">{t('worker.selectResident')}</option>{residents.map((person) => <option key={person.id} value={person.id}>{residentOptionName(person, lang)}{person.room ? ` · ${person.room}` : ''}</option>)}</select></label>
        <label>{t('worker.staff')}<select value={staffId} onChange={(event) => setStaffId(event.target.value)}><option value="">{t('common.select')}</option>{workers.map((person) => <option key={person.id} value={person.id}>{lang === 'en' && person.name_en ? `${person.name_en} (${person.name})` : person.name}</option>)}</select></label></div>
      <div className="record-controls"><div><span className="field-caption">{t('worker.voice')}</span><button className={`record-button ${recording ? 'recording' : ''}`} onClick={toggleRecording} disabled={!recognition} aria-pressed={recording}><span className="record-dot" />{recording ? t('worker.stop') : t('worker.record')}</button></div>
        <label className="language-select">{t('worker.speechLanguage')}<select value={language} onChange={(event) => setLanguage(event.target.value as 'ja-JP' | 'en-US')}><option value="ja-JP">日本語</option><option value="en-US">English</option></select></label></div>
      {!recognition && <p className="notice">{t('worker.speechUnsupported')}</p>}{recognition && <p className="microcopy">{t('worker.speechHelp')}</p>}
      <label className="textarea-label">{t('worker.noteText')}<textarea value={text} onChange={(event) => setText(event.target.value)} rows={5} placeholder={t('worker.notePlaceholder')} /></label>
      {extractError && <ErrorBox message={extractError} />}{savedMessage && <div className="success-box" role="status">{savedMessage}</div>}
      <button className="button primary extract-button" onClick={() => void extract()} disabled={extracting}>{extracting ? t('worker.extracting') : t('worker.extract')}</button>
      {schemaLoading && <Loading label={t('worker.schemaLoading')} />}{schemaError && <div className="error-box" role="alert">{t('worker.schemaError', { error: schemaError })}<button className="text-button" onClick={retrySchemas}>{t('common.retry')}</button></div>}
      {draft?.normalized_text && draft.normalized_text !== draft.text && <p className="microcopy">{t('worker.normalized')}: {draft.normalized_text}</p>}
      {draft && !schemaLoading && schemas.length > 0 && <EventEditor events={draft.events} schemas={schemas} onChange={(events) => setDraft((current) => current ? { ...current, events } : current)} onConfirm={() => void confirm()} saving={saving} saveError={saveError} onClose={() => { setDraft(null); setSaveError(''); }} />}
      {draft && !schemaLoading && schemas.length === 0 && !schemaError && <div className="error-box">{t('worker.schemaEmpty')}</div>}
    </section>
    <aside className="side-column"><div className="record-panels"><section className="panel timeline-panel"><PanelTitle eyebrow={t('timeline.heading')}>{selectedResident ? displayName(selectedResident, lang) : t('worker.resident')} <span className="english-title">{t('timeline.title')}</span></PanelTitle>
      {timelineLoading ? <Loading /> : timelineError ? <><ErrorBox message={timelineError} /><button className="button small secondary" onClick={() => void loadTimeline()}>{t('common.retry')}</button></> : <div className="timeline-list">{timeline?.events?.length ? timeline.events.map((event, index) => { const schema = schemas.find((item) => item.category === event.category); return <article className="timeline-item" key={event.id || index}><span className="timeline-dot" /><div><div className="timeline-meta"><span className="category-badge">{categoryBadge(schema, event.category, lang)}</span><time>{displayTime(event.occurred_at || event.recorded_at, lang, t)}{event.time_stated === false && <small className="estimated-label">{t('timeline.estimated')}</small>}</time></div><strong>{summarizeEvent(event, schema, lang)}</strong>{event.evidence_quote && <p className="timeline-quote">{event.evidence_quote}</p>}<span className="timeline-status">{statusLabel(event.status || 'confirmed', t)}</span></div></article>; }) : <p className="empty-state">{t('timeline.noEvents')}</p>}</div>}
      <button className="text-button refresh-link" onClick={() => void loadTimeline()}>{t('timeline.refresh')}</button></section><ProfilePanel residentId={residentId} compact /></div>
      <section className="panel requests-panel"><PanelTitle eyebrow={t('requests.team')}>{t('requests.title')}</PanelTitle>
        {requestsError && <ErrorBox message={requestsError} />}{requestsLoading ? <Loading /> : requests.length === 0 ? <p className="empty-state">{t('requests.none')}</p> : <div className="request-list">{requests.map((request) => { const next: [string, 'requests.acknowledge' | 'requests.start' | 'requests.complete'] = request.status === 'submitted' ? ['acknowledged', 'requests.acknowledge'] : request.status === 'acknowledged' ? ['in_progress', 'requests.start'] : ['completed', 'requests.complete']; return <article className="request-row" key={request.id}><div className="request-top"><strong>{requestResidentName(residents, request.resident_id, request.resident_name, lang) || (selectedResident ? displayName(selectedResident, lang) : t('worker.resident'))}</strong><Status value={request.status} /></div><p>{request.text}</p><div className="request-bottom"><span>{categoryName(request.category, t)}</span><button className="button small secondary" disabled={requestBusy === request.id} onClick={() => void updateRequest(request, next[0])}>{requestBusy === request.id ? t('requests.updating') : t(next[1])}</button></div></article>; })}</div>}
        <button className="text-button refresh-link" onClick={() => void loadRequests()}>{t('requests.refresh')}</button></section>
      <section className="panel handover-panel"><PanelTitle eyebrow={t('handover.title')}>{t('handover.title')}</PanelTitle><p className="subdued">{t('handover.description')}</p>
        {handoverError && <ErrorBox message={handoverError} />}<button className="button secondary" onClick={() => void generateHandover()} disabled={handoverLoading}>{handoverLoading ? t('handover.generating') : t('handover.generate')}</button>
        {handover && <div className="handover-result">{handoverLang !== lang && <p className="microcopy language-result-hint">{t(handoverLang === 'ja' ? 'handover.languageHintJa' : 'handover.languageHintEn')}</p>}<h3>{String(handover.summary_text || t('handover.defaultTitle'))}</h3>{typeof handover.sections === 'object' && handover.sections !== null && ['observations', 'care_done', 'open_requests', 'follow_up'].map((section) => { const entries = (handover.sections as Record<string, unknown>)[section]; const title = t(`handover.section.${section}` as Parameters<Translate>[0]); return <section key={section}><h4>{title}</h4>{Array.isArray(entries) ? entries.length ? entries.map((entry, index) => <p key={index}>{handoverEntry(entry, lang, t, residents)}</p>) : <p className="empty-state">{t('common.none')}</p> : entries ? <p>{handoverEntry(entries, lang, t, residents)}</p> : <p className="empty-state">{t('common.none')}</p>}</section>; })}{Array.isArray(handover.cited_event_ids) && <details className="citations"><summary>{t('handover.sourceEvents', { n: (handover.cited_event_ids as unknown[]).length })}</summary><span>{(handover.cited_event_ids as unknown[]).map(showValue).join(', ') || '—'}</span></details>}</div>}
      </section>
    </aside></div>
  </>;
}

function ResidentView({ residents, residentId, setResidentId }: { residents: Resident[]; residentId: string; setResidentId: (id: string) => void }) {
  const { lang, t } = useI18n();
  const [category, setCategory] = useState(''); const [text, setText] = useState('');
  const [language, setLanguage] = useState<'ja-JP' | 'en-US'>(() => lang === 'ja' ? 'ja-JP' : 'en-US');
  useEffect(() => { setLanguage(lang === 'ja' ? 'ja-JP' : 'en-US'); }, [lang]);
  const [recording, setRecording] = useState(false); const [submitting, setSubmitting] = useState(false); const [submitError, setSubmitError] = useState(''); const [success, setSuccess] = useState('');
  const [requests, setRequests] = useState<CareRequest[]>([]); const [requestError, setRequestError] = useState(''); const [requestLoading, setRequestLoading] = useState(false);
  const speechBase = useRef(''); const onSpeechText = useCallback((spoken: string) => setText(`${speechBase.current}${speechBase.current && spoken ? ' ' : ''}${spoken}`), []);
  const recognition = useSpeech(onSpeechText, language); const selectedResident = residents.find((person) => person.id === residentId);
  const refreshMyRequests = useCallback(async (quiet = false) => {
    if (!residentId) return;
    if (!quiet) setRequestLoading(true); setRequestError('');
    try { const data = await api<CareRequest[]>(`/requests?status=all&resident_id=${encodeURIComponent(residentId)}`); setRequests(data.filter((request) => !request.resident_id || request.resident_id === residentId)); }
    catch (error) { setRequestError(errorText(error, t)); }
    finally { if (!quiet) setRequestLoading(false); }
  }, [residentId, t]);
  useEffect(() => { void refreshMyRequests(); const timer = window.setInterval(() => void refreshMyRequests(true), 5000); return () => window.clearInterval(timer); }, [refreshMyRequests]);
  const toggleRecording = () => {
    if (!recognition) return;
    if (recording) { recognition.stop(); setRecording(false); }
    else { speechBase.current = text.trimEnd(); recognition.onend = () => setRecording(false); recognition.onerror = () => setRecording(false); recognition.start(); setRecording(true); }
  };
  const submit = async () => {
    setSubmitError(''); setSuccess('');
    if (!residentId || (!category && !text.trim())) { setSubmitError(t('resident.submitError')); return; }
    setSubmitting(true);
    try { const result = await api<RequestResponse>('/requests', json({ resident_id: residentId, text: text.trim() || categoryName(category, t), ...(category ? { category } : {}) })); setSuccess(`${t('resident.sent')} (${result.id})`); setCategory(''); setText(''); await refreshMyRequests(); }
    catch (error) { setSubmitError(errorText(error, t)); }
    finally { setSubmitting(false); }
  };
  const choices = [['help', 'resident.help', '＋'], ['food_drink', 'resident.foodDrink', '◒'], ['comfort', 'resident.comfort', '◇'], ['activity', 'resident.activity', '↗'], ['toilet', 'resident.toilet', '○']] as const;
  return <div className="resident-page"><div className="resident-heading"><p className="eyebrow">{lang === 'ja' ? 'さくら苑' : 'Sakura-en'}</p>{selectedResident && <p className="resident-greeting">{displayName(selectedResident, lang)}{selectedResident.room ? ` · ${t('resident.room', { room: selectedResident.room })}` : ''}</p>}<h1>{t('resident.tagline')}</h1><p>{t('resident.instructions')}</p></div>
    <section className="panel demo-selector"><label>{t('resident.demoSelector')}<select value={residentId} onChange={(event) => { if (event.target.value !== residentId) { setRequests([]); setSuccess(''); } setResidentId(event.target.value); }}><option value="">{t('resident.chooseResident')}</option>{residents.map((person) => <option key={person.id} value={person.id}>{residentOptionName(person, lang)}{person.room ? ` · ${person.room}` : ''}</option>)}</select></label><span>{t('resident.demoMode')}</span></section>
    <div className="need-grid" aria-label={t('resident.requestType')}>{choices.map(([value, label, icon]) => <button key={value} className={`need-button ${category === value ? 'selected' : ''}`} onClick={() => setCategory(category === value ? '' : value)} aria-pressed={category === value}><span className="need-icon" aria-hidden="true">{icon}</span><strong>{t(label)}</strong></button>)}</div>
    <button className={`feeling-unwell-button ${category === 'feeling_unwell' ? 'selected' : ''}`} onClick={() => setCategory(category === 'feeling_unwell' ? '' : 'feeling_unwell')} aria-pressed={category === 'feeling_unwell'}>{t('resident.feelingUnwell')}</button>
    <section className="panel resident-message"><div className="message-heading"><div><h2>{t('resident.tellUs')}</h2><p>{t('resident.addMessage')}</p></div><div className="speech-actions"><select aria-label={t('worker.speechLanguage')} value={language} onChange={(event) => setLanguage(event.target.value as 'ja-JP' | 'en-US')}><option value="ja-JP">日本語</option><option value="en-US">English</option></select><button className={`record-button resident-record ${recording ? 'recording' : ''}`} disabled={!recognition} onClick={toggleRecording}><span className="record-dot" />{recording ? t('worker.stop') : t('worker.record')}</button></div></div>
      {!recognition && <p className="notice">{t('resident.speechUnavailable')}</p>}<textarea aria-label={t('resident.requestMessage')} value={text} onChange={(event) => setText(event.target.value)} rows={3} placeholder={t('resident.typeHere')} />
      {submitError && <ErrorBox message={submitError} />}{success && <div className="success-box" role="status">{success}</div>}<button className="button primary submit-request" disabled={submitting} onClick={() => void submit()}>{submitting ? t('resident.sending') : t('resident.send')}</button>
      <p className="safety-note">{t('resident.safety')}</p>
    </section>
    <section className="panel my-requests"><PanelTitle eyebrow={t('resident.myRequests')}>{selectedResident ? <>{displayName(selectedResident, lang)}{lang === 'ja' ? 'さん' : ''} · {t('resident.myRequests')}</> : t('resident.myRequests')}</PanelTitle><p className="subdued">{t('resident.refreshStatus')}</p>
      {requestError && <ErrorBox message={requestError} />}{requestLoading ? <Loading /> : requests.length === 0 ? <p className="empty-state">{t('resident.noRequests')}</p> : <div className="my-request-list">{requests.map((request) => <article className="my-request-row" key={request.id}><div><strong>{request.text}</strong><small>{categoryName(request.category, t)} · {request.created_at ? displayTime(request.created_at, lang, t) : ''}</small></div><Status value={request.status} /></article>)}</div>}
    </section>
  </div>;
}

function formatFlagDays(days: string[] | undefined, lang: Lang) {
  if (!days?.length) return '';
  return days.map((day) => {
    const date = new Date(`${day}T00:00:00+09:00`);
    return Number.isNaN(date.getTime()) ? day : formatDateTime(date, lang, { dateStyle: 'short' });
  }).join(lang === 'ja' ? '、' : ', ');
}
function ResidentName({ person, lang }: { person: Resident; lang: Lang }) {
  return <>{displayName(person, lang)}</>;
}
function SupervisorView({ residents, residentId, setResidentId, schemas }: { residents: Resident[]; residentId: string; setResidentId: (id: string) => void; schemas: CategorySchema[] }) {
  const { lang, t } = useI18n();
  const [question, setQuestion] = useState(''); const [asking, setAsking] = useState(false); const [error, setError] = useState('');
  const [formOpen, setFormOpen] = useState(false);
  const [answer, setAnswer] = useState<Record<string, unknown> | null>(null); const [answerLang, setAnswerLang] = useState<Lang | null>(null);
  const ask = async (prompt = question) => {
    if (!prompt.trim()) { setError(t('supervisor.askError')); return; }
    setQuestion(prompt); setAsking(true); setError(''); setAnswer(null);
    try { setAnswer(await api<Record<string, unknown>>('/supervisor/ask', json({ question: prompt.trim(), lang }))); setAnswerLang(lang); }
    catch (problem) { setError(errorText(problem, t)); }
    finally { setAsking(false); }
  };
  const rows = Array.isArray(answer?.rows) ? answer.rows as Record<string, unknown>[] : [];
  const sources = Array.isArray(answer?.sources) ? answer.sources as Record<string, unknown>[] : [];
  return <>
    <section className="welcome-row supervisor-welcome"><div><p className="eyebrow">{t('supervisor.welcome')}</p><h1>{lang === 'ja' ? <>必要な情報を、<br />すばやく、根拠とともに。</> : <>Find the information you need,<br />with supporting evidence.</>}</h1><p className="intro">{t('supervisor.sourceHint')}</p></div><div className="welcome-stamp"><span>{t('supervisor.reviewMarker')}</span><small>{t('supervisor.reviewFacts')}</small></div></section>
    <section className="panel overview-panel"><PanelTitle eyebrow={t('supervisor.title')}>{t('supervisor.title')}</PanelTitle><div className="table-wrap"><table><thead><tr><th>{t('worker.resident')}</th><th>{t('supervisor.roomColumn')}</th><th>{t('supervisor.openRequestsColumn')}</th><th>{t('supervisor.flags')}</th></tr></thead><tbody>{residents.map((person) => <tr key={person.id} className={residentId === person.id ? 'selected-resident-row' : ''}><th scope="row"><button className="resident-table-link" onClick={() => setResidentId(person.id)}><ResidentName person={person} lang={lang} /></button>{lang === 'ja' && person.name_kana ? <small>{person.name_kana}</small> : null}</th><td>{person.room || '—'}</td><td><span className={`count-pill ${(person.open_requests || 0) > 0 ? 'has-count' : ''}`}>{person.open_requests ?? 0}</span></td><td>{person.flags?.length ? <div className="flag-list">{person.flags.map((flag, index) => { const knownRules = ['reduced_meal_intake', 'high_temperature', 'low_spo2', 'low_daily_fluid'].includes(flag.rule); const ruleLabel = knownRules ? t(`flag.${flag.rule}` as Parameters<Translate>[0]) : flag.label; const days = formatFlagDays(flag.days, lang); const chip = days ? t('flag.days', { rule: ruleLabel, days }) : ruleLabel; return <span className="flag" key={`${flag.rule}-${index}`} title={flag.event_ids?.join(', ') || undefined}>{chip}</span>; })}</div> : <span className="muted">—</span>}</td></tr>)}</tbody></table></div></section>
    {residentId && <div className="form-print-action"><button className="button primary" onClick={() => setFormOpen(true)}>{t('form.open')}</button></div>}
    {residentId && <div className="supervisor-profile-grid"><ProfilePanel residentId={residentId} /><LifePreview residentId={residentId} /></div>}
    {formOpen && residentId && <FormPrint residentId={residentId} onClose={() => setFormOpen(false)} />}
    <section className="panel supervisor-query"><PanelTitle eyebrow={t('supervisor.askEyebrow')}>{t('supervisor.askTitle')}</PanelTitle><p className="subdued">{t('supervisor.askHelp')}</p><div className="question-chips">{QUESTION_KEYS.map((key) => <button className="chip" key={key} onClick={() => void ask(t(key))} disabled={asking}>{t(key)}</button>)}</div>
      <label className="question-input-label">{t('supervisor.question')}<textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={3} placeholder={t('supervisor.questionPlaceholder')} /></label>
      {error && <ErrorBox message={error} />}<button className="button primary ask-button" disabled={asking} onClick={() => void ask()}>{asking ? t('supervisor.asking') : t('supervisor.ask')}</button>
      {answer && <div className="answer-area">{answerLang !== lang && <p className="microcopy language-result-hint">{t(answerLang === 'ja' ? 'handover.languageHintJa' : 'handover.languageHintEn')}</p>}<div className="answer-title"><div><span className="eyebrow">{answer.intent === 'unsupported' ? t('supervisor.supportedQuestions') : answer.mode === 'generated' || answer.mode === 'template' ? t(answer.mode === 'generated' ? 'supervisor.mode.generated' : 'supervisor.mode.template') : `${t('supervisor.intent')} · ${showValue(answer.intent)}`}</span><h3>{t('supervisor.answer')}</h3></div><span className="answer-marker">{t('supervisor.recordBased')}</span></div><p className="answer-text">{showValue(answer.answer_text)}</p>{typeof answer.rewritten_question === 'string' && answer.rewritten_question && <details className="cypher-details"><summary>{t('supervisor.interpreted')}</summary><p>{answer.rewritten_question}</p></details>}
        {rows.length > 0 && <div className="table-wrap result-table"><h4>{t('supervisor.results')}</h4><table><thead><tr>{resultColumns(rows).map((key) => <th key={key}>{resultHeader(key, lang)}</th>)}</tr></thead><tbody>{rows.map((row, index) => <tr key={index}>{resultColumns(rows).map((key) => <td key={key}>{resultCell(key, row[key], lang, t, residents, schemas)}</td>)}</tr>)}</tbody></table></div>}
        {sources.length > 0 && <details className="source-details"><summary>{t('supervisor.sources', { n: sources.length })}</summary><div className="source-list">{sources.map((source, index) => <article className="source-card" key={String(source.event_id || source.request_id || index)}><div className="source-meta"><strong>{residents.find((person) => person.id === source.resident_id || person.name === source.resident_name || person.name_en === source.resident_name) ? displayName(residents.find((person) => person.id === source.resident_id || person.name === source.resident_name || person.name_en === source.resident_name), lang) : showValue(source.resident_name)}</strong><time>{displayTime(typeof source.occurred_at === 'string' ? source.occurred_at : undefined, lang, t)}</time></div><blockquote>{showValue(source.quote)}</blockquote><details><summary>{t('supervisor.originalNote')}</summary><p>{showValue(source.note_text)}</p></details></article>)}</div></details>}
        {typeof answer.cypher_template === 'string' && <details className="cypher-details"><summary>{t('supervisor.cypher')}</summary><pre>{answer.cypher_template}</pre></details>}
      </div>}
    </section>
  </>;
}

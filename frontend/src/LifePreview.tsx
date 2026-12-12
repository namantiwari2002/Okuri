import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import { formatDateTime, useI18n } from './i18n';

type LifeField = { form_field_id: string; label_ja?: string; label_en?: string; summary?: string; event_count?: number; event_ids?: string[]; latest_at?: string | null };
type Preview = { fields: LifeField[]; note?: string };
export function LifePreview({ residentId }: { residentId: string }) {
  const { lang, t } = useI18n();
  const [preview, setPreview] = useState<Preview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    if (!residentId) return;
    setLoading(true); setError(''); setPreview(null);
    try { setPreview(await api<Preview>(`/residents/${encodeURIComponent(residentId)}/life-preview?days=30&lang=${lang}`)); }
    catch (problem) { setError(problem instanceof Error ? problem.message : t('common.error')); }
    finally { setLoading(false); }
  }, [residentId, lang, t]);
  useEffect(() => { void load(); }, [load]);
  return <section className="panel life-preview-panel">
    <div className="panel-title"><span className="eyebrow">{t('life.evidenceOnly')}</span><div className="title-row"><h2>{t('life.title')}</h2><button className="text-button" onClick={() => void load()}>{t('common.refresh')}</button></div></div>
    <p className="staff-score-note">{t('life.staffScore')}</p>
    {loading ? <div className="loading" role="status">{t('life.loading')}</div> : error ? <><div className="error-box" role="alert">{t('life.error', { error })}</div><button className="button small secondary" onClick={() => void load()}>{t('common.retry')}</button></> : !preview ? <div className="empty-state">{t('common.noSelection')}</div> : preview.fields?.length ? <div className="life-field-list">{preview.fields.map((field) => <article className="life-field-card" key={field.form_field_id}><div className="life-field-heading"><strong>{lang === 'ja' ? field.label_ja || field.form_field_id : field.label_en || field.form_field_id}</strong></div><p>{field.summary || t('life.noEvidence')}</p><div className="life-field-meta"><span>{t('life.count', { n: field.event_count ?? 0 })}</span><time>{t('life.latest')} · {formatDateTime(field.latest_at, lang)}</time></div></article>)}</div> : <div className="empty-state">{t('life.noFields')}</div>}
    {preview?.note && <p className="microcopy">{preview.note}</p>}
  </section>;
}

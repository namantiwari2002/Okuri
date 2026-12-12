import { useEffect, useState } from 'react';
import { api } from './api';
import { useI18n, type Lang } from './i18n';

type Profile = {
  resident?: Record<string, unknown>; care_level?: Record<string, unknown> | null; latest_assessment?: Record<string, unknown> | null;
  care_plan?: Record<string, unknown> | null; diagnoses?: Array<Record<string, unknown>>; prescriptions?: Array<Record<string, unknown>>;
  allergies?: Array<Record<string, unknown>>; doctor?: Record<string, unknown> | null; care_manager?: Record<string, unknown> | null;
  contacts?: Array<Record<string, unknown>>; procedures?: Array<Record<string, unknown>>;
};
type EnumLabels = Record<string, [string, string]>;
const ENUM_LABELS: EnumLabels = {
  jigyo_taisho: ['事業対象者', 'Service eligible'], support_1: ['要支援1', 'Support level 1'], support_2: ['要支援2', 'Support level 2'],
  care_1: ['要介護1', 'Care level 1'], care_2: ['要介護2', 'Care level 2'], care_3: ['要介護3', 'Care level 3'], care_4: ['要介護4', 'Care level 4'], care_5: ['要介護5', 'Care level 5'], applying: ['申請中', 'Application pending'], change_pending: ['変更申請中', 'Change pending'],
  rice: ['ご飯', 'Rice'], full_porridge: ['全粥', 'Full porridge'], blended: ['ミキサー食', 'Blended'], regular: ['普通', 'Regular'], bite_size: ['一口大', 'Bite-size'], chopped: ['刻み', 'Chopped'], minced: ['ミキサー・刻み', 'Minced'], '2-2': ['嚥下調整食2-2', 'Swallowing-adjusted diet 2-2'], '2-1': ['嚥下調整食2-1', 'Swallowing-adjusted diet 2-1'], '1j': ['嚥下調整食1j', 'Swallowing-adjusted diet 1j'], '0t': ['嚥下調整食0t', 'Swallowing-adjusted diet 0t'], '0j': ['嚥下調整食0j', 'Swallowing-adjusted diet 0j'], none: ['なし', 'None'], thin: ['薄い', 'Thin'], medium: ['中間', 'Medium'], thick: ['濃い', 'Thick'],
  independent_walk: ['自立歩行', 'Independent walking'], cane: ['杖', 'Cane'], walker: ['歩行器', 'Walker'], wheelchair: ['車いす', 'Wheelchair'], bedridden: ['寝たきり', 'Bedridden'], toilet: ['トイレ', 'Toilet'], portable_toilet: ['ポータブルトイレ', 'Portable toilet'], urinal: ['尿器', 'Urinal'], diaper: ['おむつ', 'Diaper'], rehab_pants: ['リハビリパンツ', 'Rehabilitation pants'], night_only: ['夜間のみ', 'At night only'], always: ['常時', 'At all times'],
};
function text(value: unknown, lang: Lang): string {
  if (value === null || value === undefined || value === '') return '—';
  if (Array.isArray(value)) return value.map((item) => text(item, lang)).join(', ');
  if (typeof value === 'object') return Object.entries(value as Record<string, unknown>).map(([key, item]) => `${key.replaceAll('_', ' ')}: ${text(item, lang)}`).join(' · ');
  if (typeof value === 'boolean') return lang === 'ja' ? (value ? 'はい' : 'いいえ') : (value ? 'Yes' : 'No');
  return String(value);
}
function enumText(value: unknown, lang: Lang): string {
  if (typeof value !== 'string') return text(value, lang);
  const labels = ENUM_LABELS[value];
  return labels ? labels[lang === 'ja' ? 0 : 1] : value.replaceAll('_', ' ');
}
function personName(record: Record<string, unknown>, lang: Lang) {
  const native = record.name_ja || record.name || '';
  const english = record.name_en;
  if (lang === 'en' && english) return `${String(english)}${native && native !== english ? ` (${String(native)})` : ''}`;
  return text(native || english, lang);
}
function personLine(record: Record<string, unknown> | null | undefined, lang: Lang, fields: Array<[string, string]>) {
  if (!record) return '—';
  return [[personName(record, lang)], ...fields.map(([key, label]) => {
    const value = record[key];
    return value === null || value === undefined || value === '' ? '' : label ? `${label}: ${enumText(value, lang)}` : enumText(value, lang);
  })].flat().filter(Boolean).join(' · ') || '—';
}
function showEntries(record: Record<string, unknown> | null | undefined, fields: Array<[string, string]>, lang: Lang) {
  if (!record) return '—';
  return fields.flatMap(([key, label]) => {
    const value = record[key];
    if (value === null || value === undefined || value === '') return [];
    return [label ? `${label}: ${enumText(value, lang)}` : enumText(value, lang)];
  }).join(' · ') || '—';
}
function prescriptionLine(item: Record<string, unknown>, lang: Lang) {
  const drug = item.drug;
  const drugName = typeof drug === 'object' && drug !== null ? (drug as Record<string, unknown>).name : drug;
  return `${text(drugName, lang)}${Array.isArray(item.times) && item.times.length ? ` · ${item.times.map((time) => text(time, lang)).join(' / ')}` : ''}`;
}
function contactLine(item: Record<string, unknown>, lang: Lang) {
  const nested = typeof item.contact === 'object' && item.contact !== null ? item.contact as Record<string, unknown> : {};
  const contact = { ...nested, ...item };
  const name = personName(contact, lang);
  return [name, contact.relationship, contact.phone, contact.priority ? `${lang === 'ja' ? '優先' : 'Priority'} ${contact.priority}` : null].filter(Boolean).map((value) => text(value, lang)).join(' · ');
}

export function ProfilePanel({ residentId, compact = false }: { residentId: string; compact?: boolean }) {
  const { lang, t } = useI18n();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const load = async () => {
    if (!residentId) return;
    setLoading(true); setError(''); setProfile(null);
    try { setProfile(await api<Profile>(`/residents/${encodeURIComponent(residentId)}/profile`)); }
    catch (problem) { setError(problem instanceof Error ? problem.message : t('common.error')); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, [residentId]);
  const plan = profile?.care_plan;
  const assessment = profile?.latest_assessment;
  const careLevel = profile?.care_level;
  return <section className={`panel profile-panel ${compact ? 'profile-compact' : ''}`}>
    <div className="panel-title"><span className="eyebrow">{compact ? t('profile.floor') : t('profile.full')}</span><div className="title-row"><h2>{t('profile.title')}</h2>{!compact && <button className="text-button" onClick={() => void load()}>{t('common.refresh')}</button>}</div></div>
    {loading ? <div className="loading" role="status">{t('profile.loading')}</div> : error ? <><div className="error-box" role="alert">{t('profile.error', { error })}</div><button className="button small secondary" onClick={() => void load()}>{t('common.retry')}</button></> : !profile ? <div className="empty-state">{t('common.noSelection')}</div> : <>
      <div className="profile-grid">
        <ProfileItem label={t('profile.careLevel')} value={careLevel ? `${enumText(careLevel.level, lang)}${careLevel.valid_from || careLevel.valid_to ? ` · ${text(careLevel.valid_from, lang)}–${text(careLevel.valid_to, lang)}` : ''}` : '—'} />
        <ProfileItem label={t('profile.mobility')} value={plan ? enumText(plan.mobility_method, lang) : '—'} />
        <ProfileItem label={t('profile.toileting')} value={plan ? `${enumText(plan.toileting_method, lang)}${plan.toileting_method_scope ? ` · ${enumText(plan.toileting_method_scope, lang)}` : ''}` : '—'} />
        <ProfileItem label={t('profile.diet')} value={plan ? `${enumText(plan.staple_form, lang)} / ${enumText(plan.side_dish_form, lang)}` : '—'} />
        <ProfileItem label={t('profile.dysphagia')} value={plan ? enumText(plan.dysphagia_code, lang) : '—'} />
        <ProfileItem label={t('profile.thickener')} value={plan ? enumText(plan.thickener, lang) : '—'} />
      </div>
      <div className="profile-list-block allergy-block"><strong>{t('profile.allergies')}</strong>{profile.allergies?.length ? profile.allergies.map((item, i) => <span className="allergy-chip" key={String(item.id || i)}>{text(item.name, lang)}{item.kind ? ` · ${text(item.kind, lang)}` : ''}{item.reaction ? ` — ${text(item.reaction, lang)}` : ''}</span>) : <span className="muted">{t('profile.noAllergies')}</span>}</div>
      <div className="profile-list-block"><strong>{t('profile.prescriptions')}</strong>{profile.prescriptions?.length ? profile.prescriptions.map((item, i) => <span key={String(item.id || i)}>{prescriptionLine(item, lang)}</span>) : <span className="muted">—</span>}</div>
      {!compact && <>
        <div className="profile-subsection"><h3>{t('profile.latestAssessment')} <span>{t('profile.staffEntered')}</span></h3>{assessment ? <>
          <p className="profile-detail-line">{showEntries(assessment, [['assessed_on', t('profile.assessedOn')], ['timing', t('profile.timing')], ['physical_independence', t('profile.physicalIndependence')], ['dementia_independence', t('profile.dementiaIndependence')], ['height_cm', t('profile.height')], ['weight_kg', t('profile.weight')], ['malnutrition_risk', t('profile.malnutrition')]], lang)}</p>
          <div className="barthel-list"><strong>{t('profile.barthel')}</strong>{Object.entries(assessment).filter(([key, value]) => key.startsWith('barthel_') && value !== null && value !== undefined).map(([key, value]) => <span key={key}>{key.replace('barthel_', '').replaceAll('_', ' ')}: {text(value, lang)}</span>)}</div>
          <p className="profile-detail-line">{Object.entries(assessment).filter(([key, value]) => !key.startsWith('barthel_') && value !== null && value !== undefined && !['id', 'assessed_on', 'timing', 'physical_independence', 'dementia_independence', 'height_cm', 'weight_kg', 'malnutrition_risk'].includes(key)).map(([key, value]) => `${key.replaceAll('_', ' ')}: ${text(value, lang)}`).join(' · ')}</p>
        </> : <p className="empty-state">{t('profile.noAssessment')}</p>}</div>
        <ProfileList title={t('profile.diagnoses')} items={profile.diagnoses} render={(item) => `${personName(item, lang)}${item.kind ? ` · ${text(item.kind, lang)}` : ''}`} />
        <ProfileItem label={t('profile.doctor')} value={personLine(profile.doctor, lang, [['clinic', ''], ['tel', 'TEL'], ['visit_type', '']])} />
        <ProfileItem label={t('profile.careManager')} value={personLine(profile.care_manager, lang, [['office', ''], ['tel', 'TEL']])} />
        <ProfileList title={t('profile.contacts')} items={profile.contacts} render={(item) => contactLine(item, lang)} />
        <ProfileList title={t('profile.procedures')} items={profile.procedures} render={(item) => text(item.label_ja || item.label || item.code, lang)} />
      </>}
    </>}
  </section>;
}
function ProfileItem({ label, value }: { label: string; value: string }) { return <div className="profile-item"><small>{label}</small><span>{value}</span></div>; }
function ProfileList({ title, items, render }: { title: string; items?: Array<Record<string, unknown>>; render: (item: Record<string, unknown>) => string }) { return <div className="profile-list-block"><strong>{title}</strong>{items?.length ? items.map((item, i) => <span key={String(item.id || i)}>{render(item)}</span>) : <span className="muted">—</span>}</div>; }

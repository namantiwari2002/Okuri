import { useState } from 'react';
import { useI18n, type Lang } from './i18n';

export type FieldOption = { value: string | number | boolean; label_ja: string; label_en: string };
export type SchemaField = {
  name: string;
  type: 'int' | 'float' | 'bool' | 'enum' | 'text' | 'time';
  required: boolean;
  options?: FieldOption[];
  unit?: string;
  min?: number;
  max?: number;
};
export type CategorySchema = {
  category: string;
  label: string;
  label_ja: string;
  label_en: string;
  fields: SchemaField[];
  maps_to?: string[];
};
export type DraftEvent = Record<string, unknown> & { category: string };

const FIELD_LABELS: Record<string, [string, string]> = {
  meal_slot: ['食事区分', 'Meal'], overall_percent: ['全体摂取率', 'Overall intake'], staple_percent: ['主食摂取率', 'Staple intake'], side_percent: ['副食摂取率', 'Side dish intake'], intake_level: ['摂取量', 'Intake level'],
  amount_ml: ['水分量', 'Amount'], drink: ['飲み物', 'Drink'], thickener: ['とろみ', 'Thickener'], trigger: ['きっかけ', 'Trigger'], item_text: ['品目', 'Item'], vital_type: ['測定項目', 'Vital type'], value: ['値', 'Value'], value2: ['拡張期', 'Diastolic'], unit: ['単位', 'Unit'],
  excretion_type: ['排泄の種類', 'Excretion'], method: ['方法', 'Method'], incontinence: ['失禁', 'Incontinence'], amount: ['量', 'Amount'], stool_form: ['便の形状', 'Stool form'], movement: ['動作', 'Movement'], destination: ['行き先', 'Destination'], bath_type: ['入浴方法', 'Bath type'], outcome: ['結果', 'Outcome'], task: ['ケア内容', 'Task'], scheduled_time: ['予定時刻', 'Scheduled time'], drug_text: ['薬剤名', 'Medication'], sleep_type: ['睡眠区分', 'Sleep type'], quality: ['睡眠の様子', 'Quality'], wake_count: ['覚醒回数', 'Wake count'], hours: ['時間', 'Hours'], issue_code: ['様子', 'Issue'], condition_code: ['症状', 'Condition'], body_site: ['部位', 'Body site'], severity_words: ['程度（本人の言葉）', 'Severity words'], incident_type: ['事故の種類', 'Incident'], location: ['場所', 'Location'], injury_observed: ['外傷を確認', 'Injury observed'], activity_type: ['活動', 'Activity'], note: ['メモ', 'Note'], assistance_level: ['介助レベル', 'Assistance level'],
};
const OPTION_LABELS: Record<string, [string, string]> = {
  breakfast: ['朝食', 'Breakfast'], lunch: ['昼食', 'Lunch'], dinner: ['夕食', 'Dinner'], snack: ['間食', 'Snack'], all: ['全部', 'All'], most: ['ほとんど', 'Most'], half: ['半分', 'Half'], little: ['少し', 'Little'], none: ['なし', 'None'],
  water: ['水', 'Water'], tea: ['お茶', 'Tea'], juice: ['ジュース', 'Juice'], milk: ['牛乳', 'Milk'], soup: ['汁物', 'Soup'], supplement: ['栄養補助飲料', 'Supplement'], other: ['その他', 'Other'], none_thick: ['なし', 'None'], thin: ['薄い', 'Thin'], medium: ['中間', 'Medium'], thick: ['濃い', 'Thick'],
  liquid: ['液体', 'Liquid'], solid: ['固形物', 'Solid'], saliva: ['唾液', 'Saliva'], unknown: ['不明', 'Unknown'], temperature: ['体温', 'Temperature'], blood_pressure: ['血圧', 'Blood pressure'], pulse: ['脈拍', 'Pulse'], spo2: ['血中酸素', 'SpO₂'], respiration: ['呼吸数', 'Respiration'], body_weight: ['体重', 'Body weight'], urine: ['尿', 'Urine'], stool: ['便', 'Stool'], toilet: ['トイレ', 'Toilet'], portable_toilet: ['ポータブルトイレ', 'Portable toilet'], urinal: ['尿器', 'Urinal'], diaper: ['おむつ', 'Diaper'], rehab_pants: ['リハビリパンツ', 'Rehab pants'], small: ['少量', 'Small'], normal: ['普通', 'Normal'], large: ['多量', 'Large'], hard: ['硬い', 'Hard'], soft: ['柔らかい', 'Soft'], watery: ['水様', 'Watery'], walking: ['歩行', 'Walking'], transfer: ['移乗', 'Transfer'], stairs: ['階段', 'Stairs'], independent_walk: ['自立歩行', 'Independent'], cane: ['杖', 'Cane'], walker: ['歩行器', 'Walker'], wheelchair: ['車いす', 'Wheelchair'], bedridden: ['寝たきり', 'Bedridden'], general_bath: ['一般浴', 'General bath'], machine_bath: ['機械浴', 'Machine bath'], shower: ['シャワー', 'Shower'], bed_bath: ['清拭', 'Bed bath'], done: ['実施', 'Done'], partial: ['一部実施', 'Partial'], declined: ['拒否', 'Declined'], cancelled: ['中止', 'Cancelled'], oral_care: ['口腔ケア', 'Oral care'], denture_care: ['義歯ケア', 'Denture care'], face_wash: ['洗顔', 'Face wash'], hair: ['整髪', 'Hair'], shaving: ['髭剃り', 'Shaving'], nail_care: ['爪の手入れ', 'Nail care'], taken: ['服用', 'Taken'], refused: ['拒否', 'Refused'], missed: ['未服用', 'Missed'], night: ['夜間', 'Night'], nap: ['昼寝', 'Nap'], slept_well: ['よく眠れた', 'Slept well'], woke_during: ['途中で目覚めた', 'Woke during'], could_not_sleep: ['眠れなかった', 'Could not sleep'],
  hallucination: ['幻覚', 'Hallucination'], agitation: ['興奮', 'Agitation'], restlessness: ['落ち着かない', 'Restlessness'], delusion: ['妄想', 'Delusion'], violence: ['暴力', 'Violence'], care_resistance: ['介護への抵抗', 'Care resistance'], wandering: ['徘徊', 'Wandering'], dangerous_behavior: ['危険行動', 'Dangerous behavior'], unhygienic_behavior: ['不衛生な行動', 'Unhygienic behavior'], communication_difficulty: ['意思疎通困難', 'Communication difficulty'], cough: ['咳', 'Cough'], phlegm: ['痰', 'Phlegm'], runny_nose: ['鼻水', 'Runny nose'], nausea: ['吐き気', 'Nausea'], vomiting: ['嘔吐', 'Vomiting'], pain_reported: ['痛みの訴え', 'Pain reported'], fever_reported: ['発熱の訴え', 'Fever reported'], itching: ['かゆみ', 'Itching'], rash: ['発疹', 'Rash'], pressure_sore: ['褥瘡', 'Pressure sore'], bruise_or_skin_tear: ['あざ・皮膚損傷', 'Bruise / skin tear'], swelling: ['腫れ', 'Swelling'], dizziness: ['めまい', 'Dizziness'], shortness_of_breath: ['息切れ', 'Shortness of breath'], dirty_teeth: ['歯の汚れ', 'Dirty teeth'], gum_swelling_bleeding: ['歯肉の腫れ・出血', 'Gum swelling / bleeding'], fall: ['転倒', 'Fall'], near_fall: ['転倒しかけ', 'Near fall'], found_on_floor: ['床で発見', 'Found on floor'], rehab: ['リハビリ', 'Rehab'], recreation: ['レクリエーション', 'Recreation'], walk_exercise: ['歩行運動', 'Walking exercise'], outing: ['外出', 'Outing'], family_visit: ['家族の面会', 'Family visit'],
  staff_observed: ['職員が観察', 'Staff observed'], resident_reported: ['本人からの申告', 'Resident reported'], independent: ['自立', 'Independent'], supervised: ['見守り', 'Supervised'], partial_assist: ['一部介助', 'Partial assist'], full_assist: ['全介助', 'Full assist'], early_morning: ['早朝', 'Early morning'], morning: ['朝', 'Morning'], noon: ['昼', 'Noon'], afternoon: ['午後', 'Afternoon'], evening: ['夕方', 'Evening'],
};

export function eventLabel(schema: CategorySchema | undefined, category: string) {
  if (!schema) return { ja: category, en: category };
  return { ja: schema.label_ja || schema.label || category, en: schema.label_en || schema.label || category };
}
export function optionLabel(value: unknown, field?: SchemaField, lang: Lang = 'ja') {
  const option = field?.options?.find((item) => String(item.value) === String(value));
  if (option) return lang === 'ja' ? option.label_ja : option.label_en;
  const labels = OPTION_LABELS[String(value)] || [String(value), String(value)];
  return labels[lang === 'ja' ? 0 : 1];
}
export function fieldLabel(name: string, lang: Lang = 'ja'): string {
  const labels = FIELD_LABELS[name] || [name.replaceAll('_', ' '), name.replaceAll('_', ' ')];
  return labels[lang === 'ja' ? 0 : 1];
}
export function categoryBadge(schema: CategorySchema | undefined, category: string, lang: Lang = 'ja') {
  const label = eventLabel(schema, category);
  return lang === 'ja' ? label.ja : label.en;
}
export function fieldText(value: unknown, field?: SchemaField, lang: Lang = 'ja') {
  if (value === null || value === undefined || value === '') return '';
  if (field?.type === 'enum') return optionLabel(value, field, lang);
  if (field?.type === 'bool') return value ? (lang === 'ja' ? 'はい' : 'Yes') : (lang === 'ja' ? 'いいえ' : 'No');
  return `${String(value)}${field?.unit ? ` ${field.unit}` : ''}`;
}
export function createEmptyEvent(schema: CategorySchema, now = new Date()): DraftEvent {
  const event: DraftEvent = { category: schema.category, occurred_at: now.toISOString(), time_stated: false, time_slot: null, reporting_basis: 'staff_observed', evidence_quote: '', note: null };
  schema.fields.forEach((field) => { event[field.name] = null; });
  return event;
}
function localDateTime(value: unknown) {
  if (typeof value !== 'string' || !value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 16);
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}
function requiredMissing(event: DraftEvent, schema: CategorySchema) {
  return schema.fields.filter((field) => field.required && (event[field.name] === null || event[field.name] === undefined || event[field.name] === '')).map((field) => field.name);
}

export function EventEditor({ events, schemas, onChange, onConfirm, saving, saveError, onClose }: {
  events: DraftEvent[]; schemas: CategorySchema[]; onChange: (events: DraftEvent[]) => void; onConfirm: () => void; saving: boolean; saveError: string; onClose: () => void;
}) {
  const [validationMessage, setValidationMessage] = useState('');
  const { lang, t } = useI18n();
  const schemaFor = (category: string) => schemas.find((item) => item.category === category);
  const update = (index: number, key: string, value: unknown) => onChange(events.map((event, i) => i === index ? { ...event, [key]: value } : event));
  const changeCategory = (index: number, category: string) => {
    const nextSchema = schemaFor(category);
    if (!nextSchema) return;
    const old = events[index];
    const replacement = createEmptyEvent(nextSchema);
    ['id', 'temp_id', 'occurred_at', 'time_stated', 'time_slot', 'reporting_basis', 'evidence_quote', 'note', 'recorded_at', 'status'].forEach((key) => {
      if (old[key] !== undefined) replacement[key] = old[key];
    });
    onChange(events.map((event, i) => i === index ? replacement : event));
  };
  const addEvent = () => {
    if (schemas.length) onChange([...events, createEmptyEvent(schemas[0])]);
  };
  const confirm = () => {
    const missing = events.flatMap((event, index) => {
      const schema = schemaFor(event.category);
      return schema ? requiredMissing(event, schema).map((field) => `${index + 1}. ${fieldLabel(field, lang)}`) : [`${index + 1}. ${t('event.category')}`];
    });
    if (missing.length) {
      setValidationMessage(t('event.validRequired', { fields: missing.join(lang === 'ja' ? '、 ' : ', ') }));
      return;
    }
    setValidationMessage('');
    onConfirm();
  };
  return <div className="draft-area">
    <div className="draft-heading"><div><span className="eyebrow">{t('event.reviewRequired')}</span><h3>{t('event.draft')}</h3></div><span className="draft-count">{t('event.count', { n: events.length })}</span></div>
    {events.length === 0 && <p className="empty-state">{t('event.none')}</p>}
    {events.map((event, index) => {
      const schema = schemaFor(event.category);
      const schemaFields = schema?.fields || [];
      return <article className="draft-card schema-draft-card" key={String(event.temp_id || event.id || index)}>
        <div className="draft-card-head"><span className="category-badge">{categoryBadge(schema, event.category, lang)}</span><button className="text-button danger-text" onClick={() => onChange(events.filter((_, i) => i !== index))}>{t('event.remove')}</button></div>
        <label className="value-field">{t('event.category')}<select value={event.category} onChange={(e) => changeCategory(index, e.target.value)}>{schemas.map((item) => <option key={item.category} value={item.category}>{categoryBadge(item, item.category, lang)}</option>)}</select></label>
        <div className="form-row draft-main-fields">
          <label>{t('event.occurredAt')}<input type="datetime-local" value={localDateTime(event.occurred_at)} onChange={(e) => update(index, 'occurred_at', e.target.value ? new Date(e.target.value).toISOString() : null)} /></label>
          <label>{t('event.timeSaid')}<select value={event.time_stated === true ? 'true' : event.time_stated === false ? 'false' : ''} onChange={(e) => update(index, 'time_stated', e.target.value === '' ? null : e.target.value === 'true')}><option value="">—</option><option value="true">{t('event.stated')}</option><option value="false">{t('event.estimated')}</option></select></label>
          <label>{t('event.timeSlot')}<select value={typeof event.time_slot === 'string' ? event.time_slot : ''} onChange={(e) => update(index, 'time_slot', e.target.value || null)}><option value="">—</option>{['early_morning', 'morning', 'noon', 'afternoon', 'evening', 'night'].map((slot) => <option key={slot} value={slot}>{optionLabel(slot, undefined, lang)}</option>)}</select></label>
          <label>{t('event.reportingBasis')}<select value={typeof event.reporting_basis === 'string' ? event.reporting_basis : ''} onChange={(e) => update(index, 'reporting_basis', e.target.value || null)}><option value="">—</option><option value="staff_observed">{optionLabel('staff_observed', undefined, lang)}</option><option value="resident_reported">{optionLabel('resident_reported', undefined, lang)}</option></select></label>
        </div>
        {schemaFields.map((field) => {
          const value = event[field.name];
          const commonLabel = fieldLabel(field.name, lang);
          return <label className="value-field" key={field.name}>{commonLabel}{field.required && <span className="required-mark"> {t('event.required')}</span>}{field.unit && <span className="field-unit">({field.unit}{field.min !== undefined || field.max !== undefined ? ` · ${field.min ?? '−∞'}–${field.max ?? '∞'}` : ''})</span>}
            {field.type === 'enum' ? <select value={value === null || value === undefined ? '' : String(value)} onChange={(e) => update(index, field.name, e.target.value === '' ? null : field.options?.find((item) => String(item.value) === e.target.value)?.value ?? e.target.value)}><option value="">—</option>{(field.options || []).map((option) => <option key={String(option.value)} value={String(option.value)}>{lang === 'ja' ? option.label_ja : option.label_en}</option>)}</select>
              : field.type === 'bool' ? <select value={value === true ? 'true' : value === false ? 'false' : ''} onChange={(e) => update(index, field.name, e.target.value === '' ? null : e.target.value === 'true')}><option value="">{t('event.boolUnknown')}</option><option value="true">{t('common.yes')}</option><option value="false">{t('common.no')}</option></select>
              : <input type={field.type === 'int' || field.type === 'float' ? 'number' : field.type === 'time' ? 'time' : 'text'} step={field.type === 'int' ? 1 : field.type === 'float' ? 'any' : undefined} min={field.min} max={field.max} value={value === null || value === undefined ? '' : String(value)} onChange={(e) => { const raw = e.target.value; update(index, field.name, raw === '' ? null : field.type === 'int' || field.type === 'float' ? Number(raw) : raw); }} />}
          </label>;
        })}
        {!schemaFields.some((field) => field.name === 'assistance_level') && event.assistance_level !== undefined && <label className="value-field">{fieldLabel('assistance_level', lang)}<select value={typeof event.assistance_level === 'string' ? event.assistance_level : ''} onChange={(e) => update(index, 'assistance_level', e.target.value || null)}><option value="">—</option>{['independent', 'supervised', 'partial_assist', 'full_assist'].map((level) => <option key={level} value={level}>{optionLabel(level, undefined, lang)}</option>)}</select></label>}
        <label className="quote-field">{t('event.evidence')}<textarea rows={2} value={typeof event.evidence_quote === 'string' ? event.evidence_quote : ''} onChange={(e) => update(index, 'evidence_quote', e.target.value)} placeholder={t('event.evidencePlaceholder')} /></label>
        <label className="value-field">{t('event.note')}<textarea rows={2} value={typeof event.note === 'string' ? event.note : ''} onChange={(e) => update(index, 'note', e.target.value || null)} placeholder={t('event.notePlaceholder')} /></label>
      </article>;
    })}
    <button className="button secondary add-event-button" onClick={addEvent}>＋ {t('event.add')}</button>
    {validationMessage && <div className="error-box" role="alert">{validationMessage}</div>}{saveError && <div className="error-box" role="alert">{saveError}</div>}
    <button className="button primary confirm-button" onClick={confirm} disabled={saving || events.length === 0}>{saving ? t('event.saving') : t('event.confirmSave')}</button>
    <button className="text-button" onClick={onClose}>{t('event.close')}</button>
  </div>;
}

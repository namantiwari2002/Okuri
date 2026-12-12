import { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from './api';
import { formatDateTime, useI18n, type TranslationKey } from './i18n';

type FormField = {
  id: string; label_ja: string; label_en: string; value: string | number | null; unit?: string | null;
  source: 'profile' | 'assessment' | 'logs' | 'staff' | 'form'; note?: string | null; previous?: string | null; options?: string[] | null; event_count?: number | null;
};
type FormSection = { id: string; title_ja: string; title_en: string; fields: FormField[] };
type LifeForm = {
  form_ref: string; title_ja: string; title_en: string; resident_name: string; resident_name_en?: string; room?: string;
  assessed_on: string; period: { start: string; end: string; days: number }; generated_at: string; event_count: number; cited_event_ids: string[]; sections: FormSection[];
};

const SOURCE_KEYS: Record<FormField['source'], TranslationKey> = {
  profile: 'form.source.profile', assessment: 'form.source.assessment', logs: 'form.source.logs', staff: 'form.source.staff', form: 'form.source.form',
};

/** Printable LIFE 別紙様式2 draft: values from profile/logs, staff-judgment fields left for staff to fill in before printing. */
export function FormPrint({ residentId, onClose }: { residentId: string; onClose: () => void }) {
  const { lang, t } = useI18n();
  const today = new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Tokyo' });
  const [assessedOn, setAssessedOn] = useState(today);
  const [days, setDays] = useState(30);
  const [form, setForm] = useState<LifeForm | null>(null);
  const [jaForm, setJaForm] = useState<LifeForm | null>(null); // the printout is always the Japanese official form
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [entries, setEntries] = useState<Record<string, string>>({});
  const [recorder, setRecorder] = useState('');

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const url = (l: string) => `/residents/${encodeURIComponent(residentId)}/forms/life?assessed_on=${assessedOn}&days=${days}&lang=${l}`;
      const [screen, japanese] = await Promise.all([api<LifeForm>(url(lang)), lang === 'ja' ? null : api<LifeForm>(url('ja'))]);
      setForm(screen); setJaForm(japanese ?? screen);
    }
    catch (problem) { setError(problem instanceof Error ? problem.message : t('common.error')); }
    finally { setLoading(false); }
  }, [residentId, assessedOn, days, lang, t]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => { setEntries({}); }, [residentId]);
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const label = (item: { label_ja?: string; label_en?: string; title_ja?: string; title_en?: string }) =>
    lang === 'ja' ? item.label_ja ?? item.title_ja : item.label_en ?? item.title_en;
  const filled = form ? form.sections.flatMap((s) => s.fields).filter((f) => f.source === 'staff') : [];
  const missing = filled.filter((f) => !entries[f.id]).length;

  return <div className="form-print-overlay" role="dialog" aria-modal="true" aria-label={t('form.title')}>
    <div className="form-toolbar no-print">
      <strong>{t('form.title')}</strong>
      <label>{t('form.assessedOn')}<input type="date" value={assessedOn} max={today} onChange={(e) => setAssessedOn(e.target.value || today)} /></label>
      <label>{t('form.period')}<select value={days} onChange={(e) => setDays(Number(e.target.value))}>{[30, 60, 90].map((n) => <option key={n} value={n}>{t('form.days', { n })}</option>)}</select></label>
      {form && <span className={`form-missing ${missing ? 'has-missing' : ''}`}>{missing ? t('form.staffMissing', { n: missing }) : t('form.staffDone')}</span>}
      <span className="form-toolbar-spacer" />
      <button className="button primary" onClick={() => window.print()} disabled={!form}>{t('form.print')}</button>
      <button className="button secondary" onClick={onClose}>{t('form.close')}</button>
    </div>
    {loading && <div className="loading no-print" role="status">{t('form.loading')}</div>}
    {error && <div className="error-box no-print" role="alert">{t('form.error', { error })}<button className="text-button" onClick={() => void load()}>{t('common.retry')}</button></div>}
    {form && <article className="form-document screen-only">
      <header className="form-header">
        <div><small>{form.form_ref}</small><h1>{lang === 'ja' ? form.title_ja : form.title_en}</h1></div>
        <div className="form-draft-stamp">{t('form.draft')}</div>
      </header>
      <dl className="form-meta">
        <div><dt>{t('worker.resident')}</dt><dd>{lang === 'en' && form.resident_name_en ? `${form.resident_name_en} (${form.resident_name})` : form.resident_name}{form.room ? ` · ${form.room}` : ''}</dd></div>
        <div><dt>{t('form.assessedOn')}</dt><dd>{form.assessed_on}</dd></div>
        <div><dt>{t('form.period')}</dt><dd>{form.period.start} – {form.period.end} ({t('form.days', { n: form.period.days })})</dd></div>
        <div><dt>{t('form.basedOn')}</dt><dd>{t('form.eventCount', { n: form.event_count })}</dd></div>
      </dl>
      <p className="form-legend">{(['logs', 'profile', 'assessment', 'staff'] as const).map((s) => <span key={s} className={`form-source source-${s}`}>{t(SOURCE_KEYS[s])}</span>)}<span>{t('form.legend')}</span></p>
      {form.sections.map((section) => <section className="form-section" key={section.id}>
        <h2>{label(section)}</h2>
        <table><thead><tr><th className="col-item">{t('form.item')}</th><th className="col-value">{t('form.value')}</th><th className="col-source">{t('form.evidence')}</th></tr></thead>
          <tbody>{section.fields.map((f) => {
            const entered = entries[f.id] ?? '';
            const setEntry = (value: string) => setEntries((current) => ({ ...current, [f.id]: value }));
            return <tr key={f.id} className={`source-row-${f.source}`}>
              <th scope="row">{label(f)}</th>
              <td className="form-value">{f.source === 'staff'
                ? <>
                  {f.options?.length
                    ? <select value={entered} onChange={(e) => setEntry(e.target.value)} aria-label={label(f)}><option value="">—</option>{f.options.map((o) => <option key={o} value={o}>{o}</option>)}</select>
                    : <input value={entered} onChange={(e) => setEntry(e.target.value)} aria-label={label(f)} placeholder={t('form.staffEnter')} />}
                </>
                : <span>{f.value === null || f.value === undefined || f.value === '' ? '—' : `${f.value}${f.unit ? ` ${f.unit}` : ''}`}</span>}
              </td>
              <td className="form-source-cell"><span className={`form-source source-${f.source}`}>{t(SOURCE_KEYS[f.source])}</span>
                {f.note && <span className="form-note">{f.note}</span>}
                {f.previous && <span className="form-previous">{f.previous}</span>}</td>
            </tr>;
          })}</tbody></table>
      </section>)}
      <footer className="form-footer">
        <div className="form-sign"><span>{t('form.recorder')}</span><input value={recorder} onChange={(e) => setRecorder(e.target.value)} aria-label={t('form.recorder')} /></div>
        <div className="form-sign"><span>{t('form.confirmedOn')}</span><span className="form-sign-line">　</span></div>
        <p>{t('form.disclaimer')}</p>
        <p className="form-generated">{t('form.generated', { at: formatDateTime(form.generated_at, lang), n: form.cited_event_ids.length })}</p>
      </footer>
    </article>}
    {form && jaForm && createPortal(<OfficialForm form={form} jaForm={jaForm} entries={entries} />, document.body)}
  </div>;
}

/** What gets printed: a reproduction of 別紙様式2 (docs/Form.pdf). Always Japanese, no Okuri annotations.
 *  Boxes are ticked by position in the field's option list, so the screen language does not matter. */
function OfficialForm({ form, jaForm, entries }: { form: LifeForm; jaForm: LifeForm; entries: Record<string, string> }) {
  const byId = (f: LifeForm) => Object.fromEntries(f.sections.flatMap((section) => section.fields).map((field) => [field.id, field]));
  const screen = byId(form), ja = byId(jaForm);
  const chosen = (id: string) => {
    const field = screen[id];
    if (!field?.options) return -1;
    const value = field.source === 'staff' ? entries[id] ?? '' : field.value === null || field.value === undefined ? '' : String(field.value);
    return field.options.indexOf(value);
  };
  const text = (id: string) => {
    const field = screen[id];
    if (!field) return '';
    if (field.source === 'staff') return entries[id] ?? '';
    const value = ja[id]?.value;
    return value === null || value === undefined ? '' : String(value);
  };
  const box = (id: string, index: number, label: string) => <span className="of-ck" key={`${id}-${index}`}>{chosen(id) === index ? '☑' : '□'}{label}</span>;
  const boxes = (id: string, labels: string[], offset = 0) => labels.map((label, i) => box(id, i + offset, label));
  const ymd = (iso?: string) => {
    if (!iso) return <span className="of-date">年　　　月　　　日</span>;
    const [y, m, d] = iso.split('-');
    return <span className="of-date">{y} 年 {Number(m)} 月 {Number(d)} 日</span>;
  };
  const blank = (value: string, width = '22mm') => <span className="of-fill" style={{ minWidth: width }}>{value}</span>;
  const list = (id: string) => text(id).split('、').filter(Boolean);
  const diagnoses = list('diagnoses'), drugs = list('medications');
  const adl = (id: string, label: string, kind: 'std' | 'two0' | 'transfer' | 'walk') => {
    if (kind === 'transfer' || kind === 'walk') {
      const [mid, low] = kind === 'transfer' ? ['監視下', '座れるが移れない'] : ['歩行器等', '車椅子操作が可能'];
      return [<tr key={`${id}-a`}><td>・{label}</td><td>{box(id, 0, '15')}</td><td>{box(id, 1, '10')}←（{mid}）</td><td /></tr>,
        <tr key={`${id}-b`}><td colSpan={2} className="of-right of-nowrap">（{low}）→</td><td>{box(id, 2, '５')}</td><td>{box(id, 3, '０')}</td></tr>];
    }
    const values = kind === 'two0' ? ['５', '０', '０'] : ['10', '５', '０'];
    return [<tr key={id}><td>・{label}</td>{values.map((value, i) => <td key={i}>{box(id, i, value)}</td>)}</tr>];
  };
  const pair = (leftId: string, leftLabel: string, rightId?: string, rightLabel?: string) => <tr>
    <th className="of-c">{leftLabel}</th><td>{boxes(leftId, ['なし', 'あり'])}</td>
    <th className="of-c">{rightLabel ?? ''}</th><td>{rightId ? boxes(rightId, ['なし', 'あり']) : null}</td></tr>;

  return <article className="official-form print-only-block" aria-hidden="true">
    <div className="of-ref">別紙様式２</div>
    <h1>科学的介護推進に関する評価（施設サービス）</h1>
    <div className="of-optional">（※）：任意項目</div>

    <h2>【利用者情報】</h2>
    <table className="of-table"><colgroup><col style={{ width: '24%' }} /><col style={{ width: '26%' }} /><col style={{ width: '14%' }} /><col /></colgroup><tbody>
      <tr><th>氏名</th><td colSpan={3}>{jaForm.resident_name}</td></tr>
      <tr><th>生年月日</th><td className="of-c">{ymd(text('birth_date'))}</td><th>保険者番号</th><td>{text('insurer_number')}</td></tr>
      <tr><th>性別</th><td>{boxes('sex', ['男', '女'])}</td><th>被保険者番号</th><td>{text('insured_number')}</td></tr>
    </tbody></table>

    <h2>【基本情報】</h2>
    <table className="of-table of-nowrap-th"><colgroup><col style={{ width: '26%' }} /><col /></colgroup><tbody>
      <tr><th>要介護度</th><td>{boxes('care_level', ['要支援１', '要支援２', '要介護１', '要介護２', '要介護３', '要介護４', '要介護５'])}</td></tr>
      <tr><th>障害高齢者の日常生活自立度</th><td>{boxes('physical_independence', ['自立', 'J1', 'J2', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'])}</td></tr>
      <tr><th>認知症高齢者の日常生活自立度</th><td>{boxes('dementia_independence', ['自立', 'Ⅰ', 'Ⅱa', 'Ⅱb', 'Ⅲa', 'Ⅲb', 'Ⅳ', 'Ｍ'])}</td></tr>
      <tr><th>評価日</th><td>{ymd(text('assessed_on'))}</td></tr>
      <tr><th>評価時点</th><td>{boxes('timing', ['サービス利用開始時', 'サービス利用中', 'サービス利用終了時'])}</td></tr>
    </tbody></table>

    <h2>【総論】</h2>
    <table className="of-table"><colgroup><col style={{ width: '19%' }} /><col /></colgroup><tbody>
      <tr><td colSpan={2}>診断名（特定疾病または生活機能低下の直接の原因となっている傷病名については１.に記入）（※）</td></tr>
      <tr><td colSpan={2} className="of-lines">{[0, 1, 2].map((i) => <div key={i}>{i + 1}．{diagnoses[i] ?? ''}</div>)}</td></tr>
      <tr><th className="of-c">緊急入院の状況<br />（※）</th><td className="of-lines of-nowrap">{[0, 1, 2].map((i) => <div key={i}>入院日：{ymd()}　受療時の主訴：{['発熱', '転倒'].map((label, j) => <span className="of-ck" key={j}>{i === 0 && chosen('emergency_admission') === j ? '☑' : '□'}{label}</span>)}<span className="of-ck">{i === 0 && chosen('emergency_admission') === 2 ? '☑' : '□'}その他（<span className="of-paren" />）</span></div>)}</td></tr>
      <tr><th className="of-c">服薬情報（※）</th><td className="of-lines">{[0, 1, 2].map((i) => <div key={i}>{i + 1}．薬剤名（{blank(drugs[i] ?? '', '45mm')}）</div>)}</td></tr>
      <tr><th className="of-c">家族の状況（※）</th><td>{boxes('family_situation', ['同居', '独居'])}</td></tr>
      <tr><th className="of-c">ADL</th><td className="of-adl"><table><colgroup><col style={{ width: '38%' }} /><col style={{ width: '20%' }} /><col style={{ width: '24%' }} /><col /></colgroup><tbody>
        <tr><td /><td>自立</td><td>一部介助</td><td>全介助</td></tr>
        {adl('barthel_eating', '食事', 'std')}{adl('barthel_transfer', '椅子とベッド間の移乗', 'transfer')}{adl('barthel_grooming', '整容', 'two0')}
        {adl('barthel_toileting', 'トイレ動作', 'std')}{adl('barthel_bathing', '入浴', 'two0')}{adl('barthel_walking', '平地歩行', 'walk')}
        {adl('barthel_stairs', '階段昇降', 'std')}{adl('barthel_dressing', '更衣', 'std')}{adl('barthel_bowel', '排便コントロール', 'std')}{adl('barthel_bladder', '排尿コントロール', 'std')}
      </tbody></table></td></tr>
      <tr><th className="of-c of-small">サービス利用終了理由<br />（※）<br />（サービス終了時のみ）</th><td className="of-lines"><div>サービス利用終了日：{ymd()}</div>
        <div>{['居宅サービスの利用', '介護老人福祉施設入所', '介護老人保健施設入所', '介護医療院入所'].map((label) => <span className="of-ck" key={label}>□{label}</span>)}</div>
        <div>{['医療機関入院', '死亡', '介護サービスを利用しなくなった', 'その他'].map((label) => <span className="of-ck" key={label}>□{label}</span>)}</div></td></tr>
    </tbody></table>

    <h2>【口腔・栄養】</h2>
    <table className="of-table"><colgroup><col style={{ width: '19%' }} /><col style={{ width: '31%' }} /><col style={{ width: '18%' }} /><col /></colgroup><tbody>
      <tr><th className="of-c">身長</th><td className="of-right">{text('height')} cm</td><th className="of-c" rowSpan={2}>低栄養状態の<br />リスクレベル</th><td rowSpan={2}>{boxes('malnutrition_risk', ['低', '中', '高'])}</td></tr>
      <tr><th className="of-c">体重</th><td className="of-right">{text('weight')} kg</td></tr>
      <tr><th className="of-c">栄養補給法</th><td colSpan={3}>{boxes('nutrition_route', ['経口のみ', '一部経口', '経腸栄養', '静脈栄養'])}</td></tr>
      <tr><th className="of-c">食事形態</th><td colSpan={3}>{box('diet_form', 0, '常食')}<span className="of-ck">□嚥下調整食（コード{boxes('diet_form', ['４', '３', '2-2', '2-1', '1j', '0t', '0j'], 1)}）</span></td></tr>
      <tr><th className="of-c">とろみ</th><td colSpan={3}>{boxes('thickener', ['薄い', '中間', '濃い'], 1)}</td></tr>
      <tr><th className="of-c">食事摂取量</th><td colSpan={3}>全体（{blank(text('intake_overall'), '14mm')}）％　　主食（{blank(text('intake_staple'), '14mm')}）％　　副食（{blank(text('intake_side'), '14mm')}）％</td></tr>
      <tr><th className="of-c">必要栄養量</th><td className="of-lines"><div>エネルギー（{blank(text('required_kcal'), '18mm')} kcal）</div><div>たんぱく質（{blank(text('required_protein'), '18mm')} g）</div></td>
        <th className="of-c">提供栄養量</th><td className="of-lines"><div>エネルギー（{blank(text('served_kcal'), '18mm')} kcal）</div><div>たんぱく質（{blank(text('served_protein'), '18mm')} g）</div></td></tr>
      {pair('pressure_sore', '褥瘡')}{pair('denture_use', '義歯の使用', 'choking', 'むせ')}{pair('dirty_teeth', '歯の汚れ', 'gum', '歯肉の腫れ・出血')}
    </tbody></table>

    <div className="of-page2">
      <h2>【認知症】</h2>
      <table className="of-table"><colgroup><col style={{ width: '15%' }} /><col /></colgroup><tbody>
        <tr><th>認知症の診断</th><td>{boxes('dementia_diagnosis', ['ｱﾙﾂﾊｲﾏｰ病', '血管性認知症', 'ﾚﾋﾞ-小体病'])}<span className="of-ck">{chosen('dementia_diagnosis') === 3 ? '☑' : '□'}その他（<span className="of-paren" />）</span></td></tr>
      </tbody></table>
      <p className="of-note">○生活・認知機能尺度　【別紙様式３】を活用した評価を実施すること</p>
      <p className="of-note">○Vitality index</p>
      <table className="of-table"><colgroup><col style={{ width: '14%' }} /><col /></colgroup><tbody>
        {([['vitality_communication', '意思疎通', ['自分から挨拶する、話し掛ける', '挨拶、呼びかけに対して返答や笑顔が見られる', '反応がない']],
          ['vitality_waking', '起床（※）', ['いつも定時に起床している', '起こさないと起床しないことがある', '自分から起床することはない']],
          ['vitality_eating', '食事（※）', ['自分から進んで食べようとする', '促されると食べようとする', '食事に関心がない、全く食べようとしない']],
          ['vitality_toileting', '排せつ（※）', ['いつも自ら便意尿意を伝える、あるいは自分で排尿、排便を行う', '時々、尿意便意を伝える', '排せつに全く関心がない']],
          ['vitality_activity', 'リハビリ・活動（※）', ['自らリハビリに向かう、活動を求める', '促されて向かう', '拒否、無関心']]] as const).map(([id, label, options]) =>
          <tr key={id}><th>{label}</th><td>{boxes(id, [...options])}</td></tr>)}
      </tbody></table>
      <p className="of-note">○DBD13（※）　【別紙様式４】を活用すること</p>
      <h2>【その他】</h2>
      <p className="of-note">○ICF ステージング（※）　【別紙様式５】を活用すること</p>
    </div>
  </article>;
}

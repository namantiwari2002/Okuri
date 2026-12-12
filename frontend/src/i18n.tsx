import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

export type Lang = 'ja' | 'en';

const en = {
  'brand.home': 'Okuri home', 'brand.subtitle': 'Care records', 'language.label': 'Language',
  'role.select': 'Select role', 'role.worker': 'Care worker', 'role.resident': 'Resident', 'role.supervisor': 'Supervisor',
  'footer': 'Okuri records facts only — no medical judgments.',
  'common.loading': 'Loading…', 'common.retry': 'Retry', 'common.refresh': 'Refresh', 'common.none': 'None', 'common.unknown': 'Unknown', 'common.yes': 'Yes', 'common.no': 'No', 'common.required': 'Required', 'common.select': 'Select', 'common.noSelection': 'Select a resident.', 'common.error': 'Something went wrong. Please try again.',
  'directory.loading': 'Loading directory…', 'directory.error': 'Could not load directory: {error}',
  'worker.factsMarker': 'FACTS', 'worker.recordMarker': 'RECORD', 'worker.welcome': 'Turn care into clear records.', 'worker.intro': 'Capture what you observed, in your own words.', 'worker.recordFacts': 'Record facts', 'worker.draftNotice': 'Draft until confirmed', 'worker.careNote': 'Care note', 'worker.resident': 'Resident', 'worker.staff': 'Staff member', 'worker.selectResident': 'Select a resident', 'worker.voice': 'Voice input', 'worker.record': 'Record', 'worker.stop': 'Stop recording', 'worker.speechLanguage': 'Speech language', 'worker.speechUnsupported': 'Speech recognition is not supported in this browser. Typed notes always work.', 'worker.speechHelp': 'Transcription is editable; microphone permission is required.', 'speech.error.notAllowed': 'Microphone access is blocked for this site. Allow it in the browser site settings, then try again.', 'speech.error.audioCapture': 'No microphone was found.', 'speech.error.noSpeech': 'No speech was heard. Tap Record, speak, then tap Stop.', 'speech.error.other': 'Voice input stopped ({error}). Typed notes always work.', 'speech.transcribing': 'Finishing…', 'speech.listening': 'Listening. Text appears after each pause.', 'speech.hearing': 'Hearing you…', 'worker.noteText': 'Note text', 'worker.notePlaceholder': 'Example: half her lunch, all side dishes, choked on tea, temp 37.4', 'worker.extracting': 'Extracting…', 'worker.extract': 'Extract events', 'worker.normalized': 'AI reading of the note', 'worker.schemaLoading': 'Loading event schema…', 'worker.schemaError': 'Could not load categories: {error}', 'worker.schemaEmpty': 'The event schema is empty.', 'worker.requiredInput': 'Select a resident and staff member, then enter note text.', 'worker.saved': 'Saved {n} event(s).', 'worker.selectStaff': 'Select a staff member.',
  'timeline.title': 'Timeline · 7 days', 'timeline.heading': 'Resident record', 'timeline.noTime': 'Time not recorded', 'timeline.noEvents': 'No events in this period.', 'timeline.estimated': 'estimated', 'timeline.refresh': 'Refresh timeline', 'timeline.confirmed': 'Confirmed',
  'requests.team': 'Care team', 'requests.title': 'Open requests', 'requests.none': 'No open requests.', 'requests.refresh': 'Refresh requests', 'requests.count': '{n} open request(s)', 'requests.acknowledge': 'Acknowledge', 'requests.start': 'Start', 'requests.complete': 'Complete', 'requests.updating': 'Updating…',
  'handover.title': 'Handover', 'handover.description': 'Facts from the last 12 hours, with event references.', 'handover.generate': 'Generate handover', 'handover.generating': 'Generating…', 'handover.defaultTitle': 'Handover', 'handover.observations': 'Observations', 'handover.careDone': 'Care completed', 'handover.openRequests': 'Open requests', 'handover.followUp': 'Follow-up', 'handover.sourceEvents': 'Source events: {n}', 'handover.languageHintJa': 'Generated in Japanese — regenerate to switch languages.', 'handover.languageHintEn': 'Generated in English — regenerate to switch languages.',
  'resident.tagline': 'How can we help you?', 'resident.instructions': 'Tap a button or tell us what you need.', 'resident.demoSelector': 'Demo resident selector', 'resident.demoMode': 'Demo mode', 'resident.requestType': 'Request type', 'resident.help': 'I need help', 'resident.foodDrink': 'Food or drink', 'resident.comfort': 'Comfort', 'resident.activity': 'Activity', 'resident.toilet': 'Toilet', 'resident.feelingUnwell': 'I feel unwell', 'resident.tellUs': 'Tell us', 'resident.addMessage': 'Add a message if you would like.', 'resident.speechUnavailable': 'Speech input is unavailable; please type your request.', 'resident.requestMessage': 'Request message', 'resident.typeHere': 'Type here', 'resident.send': 'Send to staff', 'resident.sending': 'Sending…', 'resident.submitError': 'Choose a request or enter a message.', 'resident.sent': 'Request sent.', 'resident.safety': 'This is not an emergency call button.', 'resident.myRequests': 'My requests', 'resident.refreshStatus': 'Status refreshes every 5 seconds.', 'resident.noRequests': 'No requests yet.', 'resident.chooseResident': 'Choose resident', 'resident.room': 'Room {room}',
  'supervisor.reviewMarker': 'REVIEW', 'supervisor.cypher': 'Cypher template', 'supervisor.welcome': 'Team overview', 'supervisor.title': 'Resident overview', 'supervisor.askEyebrow': 'Ask from records', 'supervisor.askTitle': 'Ask about recorded facts', 'supervisor.askHelp': 'Choose an example or write your own question.', 'supervisor.question': 'Question', 'supervisor.questionPlaceholder': 'Example: Who coughed this week?', 'supervisor.ask': 'Ask', 'supervisor.asking': 'Checking…', 'supervisor.askError': 'Enter a question.', 'supervisor.answer': 'Answer', 'supervisor.recordBased': 'Record-based', 'supervisor.results': 'Results', 'supervisor.sources': 'Sources ({n})', 'supervisor.originalNote': 'Show original note', 'supervisor.supportedQuestions': 'Supported questions', 'supervisor.intent': 'Intent', 'supervisor.interpreted': 'Interpreted as', 'supervisor.mode.generated': 'Generated query', 'supervisor.mode.template': 'Standard query', 'supervisor.citations': 'Sources', 'supervisor.roomColumn': 'Room', 'supervisor.openRequestsColumn': 'Open requests', 'supervisor.flags': 'Flags', 'supervisor.sourceHint': 'Ask about recorded facts; answers include their sources.', 'supervisor.reviewFacts': 'Review facts', 'supervisor.askPrompt': 'Ask a question',
  'profile.title': 'Care profile', 'profile.floor': 'On the floor', 'profile.full': 'Full resident profile', 'profile.loading': 'Loading profile…', 'profile.error': 'Could not load profile: {error}', 'profile.careLevel': 'Care level', 'profile.mobility': 'Mobility', 'profile.toileting': 'Toileting', 'profile.diet': 'Diet', 'profile.dysphagia': 'Dysphagia', 'profile.thickener': 'Thickener', 'profile.allergies': 'Allergies', 'profile.noAllergies': 'None recorded', 'profile.prescriptions': 'Prescriptions', 'profile.latestAssessment': 'Latest assessment', 'profile.staffEntered': 'Staff-entered', 'profile.assessedOn': 'Assessment date', 'profile.timing': 'Timing', 'profile.physicalIndependence': 'Physical independence', 'profile.dementiaIndependence': 'Dementia independence', 'profile.height': 'Height (cm)', 'profile.weight': 'Weight (kg)', 'profile.malnutrition': 'Malnutrition risk', 'profile.barthel': 'Barthel items · Staff-entered', 'profile.noAssessment': 'No assessment recorded.', 'profile.diagnoses': 'Diagnoses', 'profile.doctor': 'Primary doctor', 'profile.careManager': 'Care manager', 'profile.contacts': 'Emergency contacts', 'profile.procedures': 'Medical procedures',
  'life.title': 'LIFE form preview · 30 days', 'life.evidenceOnly': 'Evidence only', 'life.loading': 'Loading preview…', 'life.error': 'Could not load LIFE preview: {error}', 'life.staffScore': 'Scores are assigned by staff; Okuri shows recorded evidence only.', 'life.noEvidence': 'No recorded evidence.', 'life.count': '{n} events', 'life.latest': 'Latest', 'life.noFields': 'No LIFE fields to show.',
  'event.reviewRequired': 'Human review required', 'event.draft': 'Draft events', 'event.count': '{n} event(s)', 'event.none': 'No events yet. Add one to continue.', 'event.remove': 'Remove', 'event.category': 'Category', 'event.occurredAt': 'Occurred at', 'event.timeSaid': 'Time reported', 'event.stated': 'Stated', 'event.estimated': 'Estimated', 'event.timeSlot': 'Time of day', 'event.reportingBasis': 'Reporting basis', 'event.required': 'Required', 'event.evidence': 'Evidence quote', 'event.evidencePlaceholder': 'Verbatim words from the note', 'event.note': 'Additional note', 'event.notePlaceholder': 'Add details not covered by the fields', 'event.add': 'Add event', 'event.validRequired': 'Complete required fields: {fields}', 'event.confirmSave': 'Review and save', 'event.saving': 'Saving…', 'event.close': 'Close draft', 'event.boolUnknown': 'Unknown',
  'status.submitted': 'Submitted', 'status.acknowledged': 'Acknowledged', 'status.inProgress': 'In progress', 'status.completed': 'Completed', 'status.cancelled': 'Cancelled', 'status.unable': 'Unable', 'status.confirmed': 'Confirmed',
  'category.help': 'Help', 'category.food_drink': 'Food / drink', 'category.toilet': 'Toilet', 'category.comfort': 'Comfort', 'category.activity': 'Activity', 'category.feeling_unwell': 'Feeling unwell', 'category.other': 'Other',
  'flag.reduced_meal_intake': 'Reduced appetite', 'flag.high_temperature': 'High temperature', 'flag.low_spo2': 'Low blood oxygen', 'flag.low_daily_fluid': 'Low fluid intake',
  'flag.days': '{rule} · {days}',
  'question.appetite': 'Who has had reduced appetite 3 days running?', 'question.choking': 'Who has choked recently?', 'question.medication': 'Who refused medication this week?', 'question.wandering': 'Who wandered at night?', 'question.temperature': 'Who had a temperature of 37.5 or higher recently?', 'question.fluid': 'Who drank less than 1000 ml yesterday?', 'question.summary': "Summarise Sato Taro's last 3 days",
  'handover.section.observations': 'Observations', 'handover.section.care_done': 'Care completed', 'handover.section.open_requests': 'Open requests', 'handover.section.follow_up': 'Follow-up',
  'detail.incident_type': 'Incident', 'detail.injury_observed': 'Injury observed', 'detail.location': 'Location', 'detail.condition': 'Condition', 'detail.vital_type': 'Vital type', 'detail.value': 'Value', 'detail.status': 'Status',
  'option.independent': 'Independent', 'option.supervised': 'Supervised', 'option.partial_assist': 'Partial assistance', 'option.full_assist': 'Full assistance',
  'form.open': 'Print LIFE form (別紙様式2)',
  'form.title': 'LIFE form 別紙様式2 — pre-filled draft',
  'form.assessedOn': 'Assessment date',
  'form.period': 'Evidence period',
  'form.days': '{n} days',
  'form.print': 'Print / save as PDF',
  'form.close': 'Close',
  'form.loading': 'Preparing the form…',
  'form.error': 'Could not prepare the form: {error}',
  'form.draft': 'DRAFT — staff to complete and confirm',
  'form.basedOn': 'Based on',
  'form.eventCount': '{n} confirmed daily records',
  'form.legend': 'Each value shows where it came from. Okuri never fills in scores or judgments.',
  'form.item': 'Item',
  'form.value': 'Entry',
  'form.evidence': 'Source and evidence',
  'form.source.profile': 'Profile',
  'form.source.assessment': 'Previous assessment',
  'form.source.logs': 'From daily records',
  'form.source.staff': 'Staff to enter',
  'form.source.form': 'Form',
  'form.staffEnter': 'Staff entry',
  'form.staffMissing': '{n} staff fields still blank',
  'form.staffDone': 'All staff fields entered',
  'form.recorder': 'Completed by',
  'form.confirmedOn': 'Confirmed on',
  'form.disclaimer': 'Values marked "From daily records" are computed from confirmed care records using the rule shown. Scores, independence levels and risk are assessed by staff. Submit to LIFE through your usual system.',
  'form.generated': 'Generated by Okuri {at} · cites {n} records',
} as const;

const ja: Record<keyof typeof en, string> = {
  'brand.home': 'Okuri ホーム', 'brand.subtitle': 'ケアの記録', 'language.label': '言語',
  'role.select': '役割を選択', 'role.worker': '介護職員', 'role.resident': '利用者', 'role.supervisor': '管理者',
  'footer': 'Okuriは事実のみを記録します。医療判断は行いません。',
  'common.loading': '読み込み中…', 'common.retry': '再試行', 'common.refresh': '更新', 'common.none': 'なし', 'common.unknown': '不明', 'common.yes': 'はい', 'common.no': 'いいえ', 'common.required': '必須', 'common.select': '選択', 'common.noSelection': '利用者を選択してください。', 'common.error': '問題が発生しました。もう一度お試しください。',
  'directory.loading': '名簿を読み込み中…', 'directory.error': '名簿を読み込めませんでした：{error}',
  'worker.factsMarker': '事実', 'worker.recordMarker': '記録', 'worker.welcome': '日々のケアを、確かな記録に。', 'worker.intro': '見聞きした事実を、そのまま記録します。', 'worker.recordFacts': '事実を記録', 'worker.draftNotice': '確認後に保存します', 'worker.careNote': 'ケア記録', 'worker.resident': '利用者', 'worker.staff': '記録者', 'worker.selectResident': '利用者を選択', 'worker.voice': '音声入力', 'worker.record': '録音する', 'worker.stop': '録音を停止', 'worker.speechLanguage': '音声入力の言語', 'worker.speechUnsupported': 'このブラウザーは音声入力に対応していません。文字で入力できます。', 'worker.speechHelp': '文字起こしは編集できます。マイクの使用を許可してください。', 'speech.error.notAllowed': 'このサイトのマイクがブロックされています。ブラウザーのサイト設定で許可してから、もう一度お試しください。', 'speech.error.audioCapture': 'マイクが見つかりません。', 'speech.error.noSpeech': '音声が聞き取れませんでした。「録音する」を押して話し、「録音を停止」を押してください。', 'speech.error.other': '音声入力が停止しました（{error}）。文字での入力はいつでもできます。', 'speech.transcribing': '仕上げ中…', 'speech.listening': '聞いています。区切るごとに文字が入ります。', 'speech.hearing': '聞き取り中…', 'worker.noteText': '記録内容', 'worker.notePlaceholder': '例：昼食は半分、おかずは完食。お茶でむせた。体温37.4度', 'worker.extracting': '整理中…', 'worker.extract': '記録を整理', 'worker.normalized': 'AIによる読み取り', 'worker.schemaLoading': '記録項目を読み込み中…', 'worker.schemaError': '記録項目を読み込めませんでした：{error}', 'worker.schemaEmpty': '記録項目がありません。', 'worker.requiredInput': '利用者・記録者を選び、記録内容を入力してください。', 'worker.saved': '{n}件の記録を保存しました。', 'worker.selectStaff': '記録者を選択してください。',
  'timeline.title': '7日間の記録', 'timeline.heading': '利用者の記録', 'timeline.noTime': '時刻未記録', 'timeline.noEvents': 'この期間の記録はありません。', 'timeline.estimated': '推定', 'timeline.refresh': '記録を更新', 'timeline.confirmed': '確認済み',
  'requests.team': 'ケアチーム', 'requests.title': '未対応の依頼', 'requests.none': '未対応の依頼はありません。', 'requests.refresh': '依頼を更新', 'requests.count': '未対応 {n}件', 'requests.acknowledge': '確認', 'requests.start': '対応開始', 'requests.complete': '完了', 'requests.updating': '更新中…',
  'handover.title': '申し送り', 'handover.description': '直近12時間の事実を、記録への参照付きでまとめます。', 'handover.generate': '申し送りを作成', 'handover.generating': '作成中…', 'handover.defaultTitle': '申し送り', 'handover.observations': '観察', 'handover.careDone': '実施したケア', 'handover.openRequests': '未対応の依頼', 'handover.followUp': '申し送り事項', 'handover.sourceEvents': '根拠となる記録：{n}件', 'handover.languageHintJa': '日本語で作成済みです。言語を変えるには再作成してください。', 'handover.languageHintEn': '英語で作成済みです。言語を変えるには再作成してください。',
  'resident.tagline': '何かお手伝いしましょうか？', 'resident.instructions': 'ボタンを押すか、言葉でお伝えください。', 'resident.demoSelector': 'デモ利用者の選択', 'resident.demoMode': 'デモモード', 'resident.requestType': '依頼の種類', 'resident.help': '手伝ってほしい', 'resident.foodDrink': '食事・飲み物', 'resident.comfort': '快適に過ごしたい', 'resident.activity': '活動したい', 'resident.toilet': 'トイレ', 'resident.feelingUnwell': '具合が悪い', 'resident.tellUs': '言葉で伝える', 'resident.addMessage': '必要なことを入力してください。', 'resident.speechUnavailable': '音声入力は使えません。文字で入力してください。', 'resident.requestMessage': '依頼内容', 'resident.typeHere': 'ここに入力', 'resident.send': '職員に伝える', 'resident.sending': '送信中…', 'resident.submitError': 'ボタンを選ぶか、メッセージを入力してください。', 'resident.sent': '依頼を送信しました。', 'resident.safety': '緊急通報ボタンではありません。', 'resident.myRequests': '自分の依頼', 'resident.refreshStatus': '状態は5秒ごとに更新されます。', 'resident.noRequests': '依頼はまだありません。', 'resident.chooseResident': '利用者を選択', 'resident.room': '{room}号室',
  'supervisor.reviewMarker': '確認', 'supervisor.cypher': 'Cypherクエリ', 'supervisor.welcome': 'チームの状況', 'supervisor.title': '利用者一覧', 'supervisor.askEyebrow': '記録から確認', 'supervisor.askTitle': '記録について質問する', 'supervisor.askHelp': '例を選ぶか、質問を入力してください。', 'supervisor.question': '質問', 'supervisor.questionPlaceholder': '例：今週、咳をした人は？', 'supervisor.ask': '質問する', 'supervisor.asking': '確認中…', 'supervisor.askError': '質問を入力してください。', 'supervisor.answer': '回答', 'supervisor.recordBased': '記録に基づく回答', 'supervisor.results': '結果', 'supervisor.sources': '根拠となる記録（{n}件）', 'supervisor.originalNote': '元の記録を表示', 'supervisor.supportedQuestions': '質問の種類', 'supervisor.intent': '質問の種類', 'supervisor.interpreted': '質問の解釈', 'supervisor.mode.generated': '生成したクエリ', 'supervisor.mode.template': '定型クエリ', 'supervisor.citations': '根拠となる記録', 'supervisor.roomColumn': '居室', 'supervisor.openRequestsColumn': '未対応の依頼', 'supervisor.flags': '注意項目', 'supervisor.sourceHint': '記録された事実について質問できます。回答には根拠を表示します。', 'supervisor.reviewFacts': '事実を確認', 'supervisor.askPrompt': '記録について質問',
  'profile.title': '利用者プロフィール', 'profile.floor': '現場向け', 'profile.full': '利用者プロフィール', 'profile.loading': 'プロフィールを読み込み中…', 'profile.error': 'プロフィールを読み込めませんでした：{error}', 'profile.careLevel': '介護度', 'profile.mobility': '移動方法', 'profile.toileting': '排泄方法', 'profile.diet': '食形態', 'profile.dysphagia': '嚥下コード', 'profile.thickener': 'とろみ', 'profile.allergies': 'アレルギー', 'profile.noAllergies': '登録なし', 'profile.prescriptions': '処方', 'profile.latestAssessment': '最新の評価', 'profile.staffEntered': '職員入力', 'profile.assessedOn': '評価日', 'profile.timing': '時期', 'profile.physicalIndependence': '身体自立度', 'profile.dementiaIndependence': '認知症自立度', 'profile.height': '身長（cm）', 'profile.weight': '体重（kg）', 'profile.malnutrition': '栄養リスク', 'profile.barthel': 'Barthel項目・職員入力', 'profile.noAssessment': '評価データはありません。', 'profile.diagnoses': '診断', 'profile.doctor': 'かかりつけ医', 'profile.careManager': 'ケアマネジャー', 'profile.contacts': '緊急連絡先', 'profile.procedures': '医療処置',
  'life.title': 'LIFEフォームのプレビュー（30日間）', 'life.evidenceOnly': '根拠のみ', 'life.loading': 'プレビューを読み込み中…', 'life.error': 'LIFEプレビューを読み込めませんでした：{error}', 'life.staffScore': '評価は職員が行います。Okuriは記録された根拠のみを表示します。', 'life.noEvidence': '記録された根拠はありません。', 'life.count': '{n}件', 'life.latest': '最新', 'life.noFields': '表示できるLIFE項目はありません。',
  'event.reviewRequired': '職員による確認が必要です', 'event.draft': '確認用の下書き', 'event.count': '{n}件', 'event.none': '記録はありません。追加して続けてください。', 'event.remove': '削除', 'event.category': 'カテゴリ', 'event.occurredAt': '発生日時', 'event.timeSaid': '時間の申告', 'event.stated': '申告あり', 'event.estimated': '推定', 'event.timeSlot': '時間帯', 'event.reportingBasis': '記録の根拠', 'event.required': '必須', 'event.evidence': '根拠となる原文', 'event.evidencePlaceholder': '記録からの原文を入力', 'event.note': '補足メモ', 'event.notePlaceholder': '項目にない内容があれば入力', 'event.add': 'イベントを追加', 'event.validRequired': '必須項目を入力してください：{fields}', 'event.confirmSave': '確認して保存', 'event.saving': '保存中…', 'event.close': '下書きを閉じる', 'event.boolUnknown': '不明',
  'status.submitted': '受付', 'status.acknowledged': '確認済み', 'status.inProgress': '対応中', 'status.completed': '完了', 'status.cancelled': '取消', 'status.unable': '対応不可', 'status.confirmed': '確認済み',
  'category.help': '手伝い', 'category.food_drink': '食事・飲み物', 'category.toilet': 'トイレ', 'category.comfort': '快適さ', 'category.activity': '活動', 'category.feeling_unwell': '体調不良', 'category.other': 'その他',
  'flag.reduced_meal_intake': '食欲低下', 'flag.high_temperature': '発熱', 'flag.low_spo2': '血中酸素低下', 'flag.low_daily_fluid': '水分摂取量低下',
  'flag.days': '{rule}・{days}',
  'question.appetite': '3日連続で食欲が落ちている人は？', 'question.choking': '最近むせた人は？', 'question.medication': '今週、薬を飲まなかった人は？', 'question.wandering': '夜間に歩き回った人は？', 'question.temperature': '最近、体温が37.5度以上だった人は？', 'question.fluid': '昨日の水分摂取が1000ml未満の人は？', 'question.summary': '佐藤太郎さんの直近3日間をまとめて',
  'handover.section.observations': '観察', 'handover.section.care_done': '実施したケア', 'handover.section.open_requests': '未対応の依頼', 'handover.section.follow_up': '申し送り事項',
  'detail.incident_type': '事故の種類', 'detail.injury_observed': 'けがの確認', 'detail.location': '場所', 'detail.condition': '様子', 'detail.vital_type': '測定項目', 'detail.value': '値', 'detail.status': '状態',
  'option.independent': '自立', 'option.supervised': '見守り', 'option.partial_assist': '一部介助', 'option.full_assist': '全介助',
  'form.open': 'LIFE様式を印刷（別紙様式2）',
  'form.title': 'LIFE 別紙様式2 — 記入済み下書き',
  'form.assessedOn': '評価日',
  'form.period': '根拠の期間',
  'form.days': '{n}日間',
  'form.print': '印刷 / PDF保存',
  'form.close': '閉じる',
  'form.loading': '様式を作成中…',
  'form.error': '様式を作成できませんでした: {error}',
  'form.draft': '下書き — 職員が記入・確認のうえ提出',
  'form.basedOn': '根拠',
  'form.eventCount': '確定済みの記録 {n}件',
  'form.legend': '各項目に出典を表示しています。スコアや判断は Okuri では記入しません。',
  'form.item': '項目',
  'form.value': '記入内容',
  'form.evidence': '出典・根拠',
  'form.source.profile': 'プロフィール',
  'form.source.assessment': '前回評価',
  'form.source.logs': '日々の記録から',
  'form.source.staff': '職員記入',
  'form.source.form': '様式',
  'form.staffEnter': '職員記入',
  'form.staffMissing': '職員記入欄 残り{n}項目',
  'form.staffDone': '職員記入欄はすべて入力済み',
  'form.recorder': '記入者',
  'form.confirmedOn': '確認日',
  'form.disclaimer': '「日々の記録から」の値は、確定済みの介護記録から記載のルールで算出しています。スコア・自立度・リスクは職員が評価します。LIFEへの提出は通常の方法で行ってください。',
  'form.generated': 'Okuri で作成 {at} ・ 根拠の記録 {n}件',
};

export type TranslationKey = keyof typeof en;
type LangContextValue = { lang: Lang; setLang: (lang: Lang) => void; t: (key: TranslationKey, params?: Record<string, string | number>) => string };
const LangContext = createContext<LangContextValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    try { return localStorage.getItem('okuri.lang') === 'en' ? 'en' : 'ja'; } catch { return 'ja'; }
  });
  const setLang = (next: Lang) => setLangState(next);
  useEffect(() => {
    document.documentElement.lang = lang;
    try { localStorage.setItem('okuri.lang', lang); } catch { /* Storage can be unavailable. */ }
  }, [lang]);
  const value = useMemo<LangContextValue>(() => ({
    lang, setLang,
    t: (key, params = {}) => {
      const template = lang === 'ja' ? ja[key] : en[key];
      return template.replace(/\{(\w+)\}/g, (_, name: string) => String(params[name] ?? `{${name}}`));
    },
  }), [lang]);
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export function useI18n() {
  const value = useContext(LangContext);
  if (!value) throw new Error('useI18n must be used inside I18nProvider');
  return value;
}

export function formatDateTime(value?: string | Date | null, lang: Lang = 'ja', options: Intl.DateTimeFormatOptions = { dateStyle: 'medium', timeStyle: 'short' }) {
  if (!value) return '—';
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return typeof value === 'string' ? value : '—';
  return new Intl.DateTimeFormat(lang === 'ja' ? 'ja-JP' : 'en-US', { ...options, timeZone: 'Asia/Tokyo' }).format(date);
}

from datetime import datetime,timedelta,time
from app.config import settings
from app.graph import driver,initialize_graph
from app.vocab import CATEGORY_INFO,form_fields_for_event,FORM_FIELD_LABELS,CONDITION_LABELS,CARE_ISSUE_LABELS

FACILITY={"id":"facility-sakura-en","name":"さくら苑","tz":"Asia/Tokyo"}
STAFF=[{"id":"staff-sato","name":"佐藤 美咲","role":"care_worker"},{"id":"staff-suzuki","name":"鈴木 健","role":"care_worker"},{"id":"staff-yamada","name":"山田 直子","role":"supervisor"},{"id":"staff-tanaka","name":"田中 直子","role":"office"}]
RESIDENTS=[
{"id":"resident-tanaka-hanako","name":"田中 花子","name_kana":"タナカ ハナコ","name_en":"Tanaka Hanako","sex":"female","room":"101","family_situation":"lives_with_family","home_doctor":"doctor-sakura","care_manager":"manager-shared","diet":"minced","thickener":"medium","meds":[("アムロジピン","08:00"),("酸化マグネシウム","08:00,20:00")]},
{"id":"resident-tanaka-ichiro","name":"田中 一郎","name_kana":"タナカ イチロウ","name_en":"Tanaka Ichiro","sex":"male","room":"102","family_situation":"lives_alone","home_doctor":"doctor-midori","care_manager":"manager-shared","diet":"regular","thickener":"none","meds":[("アセトアミノフェン","08:00,20:00")]},
{"id":"resident-suzuki-yuki","name":"鈴木 由紀","name_kana":"スズキ ユキ","name_en":"Suzuki Yuki","sex":"female","room":"103","family_situation":"lives_with_family","home_doctor":"doctor-sakura","care_manager":"manager-shared","diet":"chopped","thickener":"thin","meds":[("アムロジピン","08:00,14:00"),("ビタミンD","08:00")]},
{"id":"resident-sato-taro","name":"佐藤 太郎","name_kana":"サトウ タロウ","name_en":"Sato Taro","sex":"male","room":"201","family_situation":"lives_alone","home_doctor":"doctor-midori","care_manager":"manager-a","diet":"regular","thickener":"none","meds":[("センノシド","20:00")]},
{"id":"resident-kobayashi-emi","name":"小林 恵美","name_kana":"コバヤシ エミ","name_en":"Kobayashi Emi","sex":"female","room":"202","family_situation":"lives_with_family","home_doctor":"doctor-sakura","care_manager":"manager-a","diet":"regular","thickener":"none","meds":[("フロセミド","08:00")]},]


def stamp(day,hour=12,minute=0):return datetime.combine(day,time(hour,minute),settings.zone).isoformat()
def main(argv=None):
    import sys
    reset="--reset" in (sys.argv[1:] if argv is None else argv)
    initialize_graph(); today=datetime.now(settings.zone).date()
    with driver.session() as s:
        existing=s.run("MATCH (n) RETURN count(n) AS n").single()["n"]
        if existing and not reset:
            live=s.run("MATCH (n:SourceNote) WHERE NOT n.id STARTS WITH 'seed' RETURN count(n) AS n").single()["n"]
            print(f"Database already has {existing} nodes ({live} notes/requests recorded through the app). Nothing changed.\n"
                  "To wipe everything and reseed, run: uv run python -m app.seed --reset")
            return
        # Only reached on an empty database or with an explicit --reset.
        s.run("MATCH (n) DETACH DELETE n").consume()
        # Constraints must exist after the wipe.
        initialize_graph()
        s.run("CREATE (:Facility {id:$id,name:$name,tz:$tz})",**FACILITY).consume()
        for i,staff in enumerate(STAFF):
            s.run("MATCH (f:Facility {id:$fid}) CREATE (x:Staff {id:$id,name:$name,role:$role}) CREATE (x)-[:WORKS_AT]->(f)",fid=FACILITY["id"],**staff).consume()
        # Shared form vocab.
        for code,(ja,en) in CONDITION_LABELS.items():s.run("CREATE (:ConditionType {code:$code,label_ja:$ja,label_en:$en})",code=code,ja=ja,en=en).consume()
        for code,(ja,en) in CARE_ISSUE_LABELS.items():s.run("CREATE (:CareIssueType {code:$code,label_ja:$ja,label_en:$en})",code=code,ja=ja,en=en).consume()
        for fid,(form,section,ja,en) in FORM_FIELD_LABELS.items():s.run("CREATE (:FormField {id:$id,form:$form,section:$section,label_ja:$ja,label_en:$en})",id=fid,form=form,section=section,ja=ja,en=en).consume()
        procedures={"home_oxygen":"在宅酸素療法","suction":"吸引","tracheostomy":"気管切開","gastrostomy":"胃ろう","tube_feeding":"経管栄養","self_injection":"自己注射","urinary_catheter":"尿道カテーテル","stoma":"ストーマ","pressure_sore_care":"褥瘡処置"}
        for code,ja in procedures.items():s.run("CREATE (:MedicalProcedure {code:$code,label_ja:$ja})",code=code,ja=ja).consume()
        for doctor in [{"id":"doctor-sakura","name":"山本 誠","clinic":"さくら診療所","tel":"03-5555-0101","fax":"03-5555-0102","visit_type":"home_visit"},{"id":"doctor-midori","name":"井上 真理","clinic":"みどり医院","tel":"03-5555-0201","fax":"03-5555-0202","visit_type":"outpatient"}]:s.run("CREATE (:Doctor {id:$id,name:$name,clinic:$clinic,tel:$tel,fax:$fax,visit_type:$visit_type})",**doctor).consume()
        for m in [{"id":"manager-shared","name":"高橋 恵","office":"さくら居宅介護支援事業所","tel":"03-5555-0301","fax":"03-5555-0302"},{"id":"manager-a","name":"中村 葵","office":"あおいケアプラン","tel":"03-5555-0401","fax":"03-5555-0402"}]:s.run("CREATE (:CareManager {id:$id,name:$name,office:$office,tel:$tel,fax:$fax})",**m).consume()
        for resident in RESIDENTS:
            rid=resident["id"]
            props={k:v for k,v in resident.items() if k in {"id","name","name_kana","name_en","sex","room","family_situation"}}
            props.update({"active":True,"insurer_number":"131000000001","insured_number":rid[-6:],"birth_date":(today-timedelta(days=30000)).isoformat(),"admission_date":(today-timedelta(days=900)).isoformat()})
            s.run("MATCH (f:Facility {id:$fid}) CREATE (r:Resident $p) SET r.birth_date=date($birth),r.admission_date=date($admission) CREATE (r)-[:BELONGS_TO]->(f)",fid=FACILITY["id"],p=props,birth=props["birth_date"],admission=props["admission_date"]).consume()
            s.run("MATCH (w:Staff {id:'staff-sato'}),(r:Resident {id:$id}) CREATE (w)-[:ASSIGNED_TO]->(r)",id=rid).consume()
            care={"id":rid+":care-level","level":"care_2","valid_from":(today-timedelta(days=300)).isoformat(),"valid_to":(today+timedelta(days=65)).isoformat()}
            s.run("MATCH (r:Resident {id:$rid}) CREATE (c:CareLevelCert {id:$id,level:$level,valid_from:date($from),valid_to:date($to)}) CREATE (r)-[:HAS_CARE_LEVEL]->(c)",rid=rid,id=care["id"],level=care["level"],**{"from":care["valid_from"],"to":care["valid_to"]}).consume()
            assessment={"id":rid+":assessment","timing":"during","physical_independence":"A1","dementia_independence":"IIa","height_cm":154.0,"weight_kg":52.0,"malnutrition_risk":"low","pressure_sore":False,"denture_use":True,"choking":False,"dirty_teeth":False,"gum_swelling_bleeding":False,"required_kcal":1400,"required_protein_g":50,"served_kcal":1350,"served_protein_g":48,"barthel_eating":10,"barthel_transfer":10,"barthel_grooming":5,"barthel_toileting":10,"barthel_bathing":5,"barthel_walking":10,"barthel_stairs":5,"barthel_dressing":10,"barthel_bowel":10,"barthel_bladder":10,"assessed_on":(today-timedelta(days=30)).isoformat()}
            s.run("MATCH (r:Resident {id:$rid}),(w:Staff {id:'staff-yamada'}) CREATE (a:Assessment $p) SET a.assessed_on=date($assessed) CREATE (r)-[:HAS_ASSESSMENT]->(a) CREATE (a)-[:ASSESSED_BY]->(w)",rid=rid,p=assessment,assessed=assessment["assessed_on"]).consume()
            plan={"id":rid+":care-plan","valid_from":(today-timedelta(days=180)).isoformat(),"valid_to":None,"nutrition_route":"oral_only","diet_type":"regular","therapeutic_kcal":None,"staple_form":"rice","side_dish_form":resident["diet"],"dysphagia_code":"regular" if resident["diet"]=="regular" else "3","thickener":resident["thickener"],"mobility_method":"walker" if rid=="resident-sato-taro" else "cane","uses_braces":False,"toileting_method":"toilet","toileting_method_scope":"always","bathing_method":"general_bath","adl_mobility":"partial_assist","adl_eating":"independent","adl_oral_care":"partial_assist","adl_dressing":"partial_assist","adl_bathing":"partial_assist","adl_toileting":"partial_assist","adl_medication":"supervised"}
            s.run("MATCH (r:Resident {id:$rid}) CREATE (p:CarePlan $props) SET p.valid_from=date($from),p.valid_to=null CREATE (r)-[:HAS_CARE_PLAN]->(p)",rid=rid,props=plan,**{"from":plan["valid_from"]}).consume()
            diagnoses=[("hypertension","高血圧症","Hypertension","general")]
            if rid in {"resident-tanaka-hanako","resident-sato-taro"}:diagnoses.append(("alzheimer","アルツハイマー型認知症","Alzheimer disease","dementia"))
            for ix,(code,ja,en,kind) in enumerate(diagnoses,1):
                did="diagnosis:"+code;s.run("MERGE (d:Diagnosis {id:$id}) ON CREATE SET d.name_ja=$ja,d.name_en=$en,d.kind=$kind WITH d MATCH (r:Resident {id:$rid}) CREATE (r)-[:HAS_DIAGNOSIS {rank:$rank,since:date($since)}]->(d)",id=did,ja=ja,en=en,kind=kind,rid=rid,rank=ix,since=(today-timedelta(days=1000)).isoformat()).consume()
            for med_ix,(drug,time_list) in enumerate(resident["meds"]):
                did="drug:"+drug;s.run("MERGE (d:Drug {id:$id}) ON CREATE SET d.name=$name WITH d MATCH (r:Resident {id:$rid}) CREATE (r)-[:PRESCRIBED {since:date($since),until:null,times:$times}]->(d)",id=did,name=drug,rid=rid,since=(today-timedelta(days=100)).isoformat(),times=time_list.split(",")).consume()
            if rid=="resident-suzuki-yuki":s.run("MATCH (r:Resident {id:$rid}) MERGE (a:Allergen {id:'allergen-penicillin',name:'ペニシリン',kind:'drug'}) CREATE (r)-[:ALLERGIC_TO {reaction:'発疹'}]->(a)",rid=rid).consume()
            if rid=="resident-kobayashi-emi":s.run("MATCH (r:Resident {id:$rid}),(p:MedicalProcedure {code:'home_oxygen'}) CREATE (r)-[:RECEIVES_PROCEDURE {since:date($since)}]->(p)",rid=rid,since=(today-timedelta(days=90)).isoformat()).consume()
            contacts=[(f"contact:{rid}:1","長女","child",1),(f"contact:{rid}:2","長男","child",2)]
            for cid,n,rel,priority in contacts:s.run("MATCH (r:Resident {id:$rid}) CREATE (c:Contact {id:$cid,name:$name,relationship:$rel,phone:'03-5555-9999',address:'東京都内'}) CREATE (r)-[:HAS_EMERGENCY_CONTACT {priority:$priority,key_person:$key,main_carer:$main}]->(c)",rid=rid,cid=cid,name=n,rel=rel,priority=priority,key=priority==1,main=priority==1).consume()
            s.run("MATCH (r:Resident {id:$rid}),(d:Doctor {id:$did}),(m:CareManager {id:$mid}) CREATE (r)-[:HAS_PRIMARY_DOCTOR]->(d) CREATE (r)-[:HAS_CARE_MANAGER]->(m)",rid=rid,did=resident["home_doctor"],mid=resident["care_manager"]).consume()

        # Event and note helpers: deterministic ids and all B4 links.
        note_ids={}
        def note_for(rid,day):
            key=(rid,day.isoformat())
            if key not in note_ids:
                nid=f"seed-note:{rid}:{day.isoformat()}";note_ids[key]=nid
                s.run("MATCH (r:Resident {id:$rid}),(w:Staff {id:'staff-sato'}) CREATE (n:SourceNote {id:$id,text:$text,author_type:'staff',language:'ja',created_at:datetime($at),status:'confirmed'}) CREATE (n)-[:ABOUT]->(r) CREATE (n)-[:RECORDED_BY]->(w)",rid=rid,id=nid,text=f"{day.isoformat()}の介護記録",at=stamp(day,19)).consume()
            return note_ids[key]
        event_index=0; meal_ids_by_day={}
        def event(rid,day,category,quote,hour=12,slot=None,**fields):
            nonlocal event_index
            event_index+=1; nid=note_for(rid,day); eid=f"seed-event:{event_index:04d}:{rid}:{day.isoformat()}"
            when=datetime.combine(day,time(hour,0),settings.zone)
            if when>datetime.now(settings.zone):when=datetime.now(settings.zone)-timedelta(minutes=5)
            data={"id":eid,"category":category,"status":"confirmed","occurred_at":when.isoformat(),"recorded_at":stamp(day,19),"time_stated":False,"time_slot":slot,"reporting_basis":"staff_observed","evidence_quote":quote,**fields}
            label=CATEGORY_INFO[category][0]
            s.run(f"MATCH (r:Resident {{id:$rid}}),(n:SourceNote {{id:$nid}}) CREATE (e:Event:{label} $props) SET e.occurred_at=datetime($occurred),e.recorded_at=datetime($recorded) CREATE (r)-[:HAS_EVENT]->(e) CREATE (e)-[:DERIVED_FROM]->(n)",rid=rid,nid=nid,props=data,occurred=data["occurred_at"],recorded=data["recorded_at"]).consume()
            for fid in form_fields_for_event(category,fields):
                s.run("MATCH (e:Event {id:$eid}),(f:FormField {id:$fid}) MERGE (e)-[:MAPS_TO]->(f)",eid=eid,fid=fid).consume()
            if category in {"condition","behavior"}:
                code=fields.get("condition_code" if category=="condition" else "issue_code"); ja,en=(CONDITION_LABELS if category=="condition" else CARE_ISSUE_LABELS)[code]; lab="ConditionType" if category=="condition" else "CareIssueType"
                s.run(f"MATCH (e:Event {{id:$eid}}),(v:{lab} {{code:$code}}) MERGE (e)-[:OF_TYPE]->(v)",eid=eid,code=code).consume()
            if category in {"meal","fluid","choking","mobility","excretion","bathing"}:
                s.run("MATCH (r:Resident {id:$rid})-[:HAS_CARE_PLAN]->(p:CarePlan) WHERE p.valid_from<=date($day) AND (p.valid_to IS NULL OR p.valid_to>=date($day)) WITH p LIMIT 1 MATCH (e:Event {id:$eid}) MERGE (e)-[:UNDER_PLAN]->(p)",rid=rid,day=day.isoformat(),eid=eid).consume()
            if category=="medication" and fields.get("drug_text"):
                s.run("MATCH (r:Resident {id:$rid})-[p:PRESCRIBED]->(d:Drug) WHERE toLower(replace(d.name,' ',''))=toLower(replace($drug,' ','')) WITH d MATCH (e:Event {id:$eid}) MERGE (e)-[:OF_DRUG]->(d)",rid=rid,drug=fields["drug_text"],eid=eid).consume()
            if category=="meal":meal_ids_by_day[(rid,day)]=eid
            return eid
        # All residents have seven days of routine category data; vary times and realistic events.
        for offset in range(6,-1,-1):
            day=today-timedelta(days=offset)
            for r in RESIDENTS:
                rid=r["id"]
                if rid=="resident-kobayashi-emi" and offset==3: pass # a deliberate missing lunch record
                else:
                    if rid=="resident-tanaka-hanako" and offset<=2: event(rid,day,"meal",f"昼食は主食{[4,3,4][offset]}割、おかず8割召し上がりました。",12,meal_slot="lunch",overall_percent=None,staple_percent=[40,30,40][offset],side_percent=80, intake_level=None,assistance_level="supervised")
                    else:event(rid,day,"meal","昼食はほとんど召し上がりました。",12,meal_slot="lunch",overall_percent=None,staple_percent=None,side_percent=None,intake_level="most",assistance_level="independent")
                routine_fluid=200 if rid=="resident-kobayashi-emi" and day==today-timedelta(days=1) else 1200
                event(rid,day,"fluid","水分を摂取しました。",10,amount_ml=routine_fluid,drink="water")
                event(rid,day,"excretion","トイレで排尿しました。",9,excretion_type="urine",method="toilet",incontinence=False,amount="normal",assistance_level="partial_assist")
                event(rid,day,"sleep","夜間よく眠れました。",6,sleep_type="night",quality="slept_well",hours=7.0)
                event(rid,day,"hygiene","口腔ケアを行いました。",8,task="oral_care",outcome="done",assistance_level="partial_assist")
                event(rid,day,"activity","午後にレクリエーションへ参加しました。",15,activity_type="recreation",outcome="done")
        # Scenario-specific facts; references to same note make paired events traceable.
        yesterday=today-timedelta(days=1); two_days=today-timedelta(days=2)
        event("resident-tanaka-hanako",today,"condition","本日、咳がありました。",10,condition_code="cough",severity_words=None)
        ch=event("resident-tanaka-hanako",yesterday,"choking","お茶でむせました。",12,trigger="liquid",item_text="お茶")
        # Pair choking to yesterday's meal.
        mid=meal_ids_by_day.get(("resident-tanaka-hanako",yesterday))
        if mid:s.run("MATCH (c:Event {id:$c}),(m:Event {id:$m}) MERGE (c)-[:DURING]->(m)",c=ch,m=mid).consume()
        event("resident-suzuki-yuki",two_days,"vital","体温は37.8℃でした。",9,vital_type="temperature",value=37.8,unit="C")
        event("resident-suzuki-yuki",yesterday,"medication","14時の薬を拒否しました。",14,outcome="refused",scheduled_time="14:00",drug_text="アムロジピン")
        event("resident-sato-taro",two_days,"behavior","夜中に徘徊がありました。",2,slot="night",issue_code="wandering")
        event("resident-sato-taro",today,"mobility","トイレまで歩行器で歩きました。",11,movement="walking",method="walker",destination="トイレ",assistance_level="supervised")
        event("resident-sato-taro",today,"excretion","トイレまで歩行器で移動して排尿しました。",11,excretion_type="urine",method="toilet",incontinence=False,assistance_level="supervised")
        # Yesterday 800 ml total for Kobayashi; replace routine event's 200 ml with additional records summing 800.
        event("resident-kobayashi-emi",yesterday,"fluid","水分摂取量は600mlでした。",16,amount_ml=600,drink="tea")
        # Vital and other categories provide the complete closed taxonomy with recent confirmed examples.
        event("resident-tanaka-ichiro",today,"vital","脈拍72回でした。",9,vital_type="pulse",value=72,unit="bpm")
        event("resident-suzuki-yuki",today,"bathing","一般浴を行いました。",13,bath_type="general_bath",outcome="done",assistance_level="partial_assist")
        event("resident-sato-taro",today,"dressing","更衣を行いました。",8,outcome="done",assistance_level="partial_assist")
        event("resident-kobayashi-emi",today,"incident","居室で転倒しかけました。",17,incident_type="near_fall",location="居室",injury_observed=False)
        event("resident-tanaka-ichiro",today,"condition","少し鼻水がありました。",10,condition_code="runny_nose",severity_words="少し")
        event("resident-suzuki-yuki",today,"other","職員に声をかけて笑顔が見られました。",16,note="職員に声をかけて笑顔が見られました。")
        # Other 2: family visit activity and body weight vital.
        event("resident-kobayashi-emi",today,"activity","ご家族が面会しました。",14,activity_type="family_visit",outcome="done")
        event("resident-kobayashi-emi",today,"vital","体重は48.2kgでした。",9,vital_type="body_weight",value=48.2,unit="kg")
        # Requests: three open, two completed; one request reflects feeling_unwell.
        requests=[("seed-request-1","resident-tanaka-hanako","お水をお願いします","food_drink","submitted"),("seed-request-2","resident-tanaka-ichiro","気分が悪いです","feeling_unwell","acknowledged"),("seed-request-3","resident-suzuki-yuki","散歩に行きたいです","activity","in_progress"),("seed-request-4","resident-sato-taro","トイレを手伝ってください","toilet","completed"),("seed-request-5","resident-kobayashi-emi","毛布をください","comfort","completed")]
        for ix,(qid,rid,text,cat,status) in enumerate(requests):
            d=today-timedelta(days=1 if ix<3 else 3);nid="seed-request-note:"+qid;at=stamp(d,9)
            s.run("MATCH (r:Resident {id:$rid}) CREATE (n:SourceNote {id:$nid,text:$text,author_type:'resident',language:'ja',created_at:datetime($at),status:'confirmed'}) CREATE (n)-[:ABOUT]->(r) CREATE (q:Request {id:$qid,text:$text,category:$cat,status:'submitted',created_at:datetime($at),updated_at:datetime($at)}) CREATE (r)-[:HAS_REQUEST]->(q) CREATE (q)-[:DERIVED_FROM]->(n)",rid=rid,nid=nid,text=text,at=at,qid=qid,cat=cat).consume()
            transitions={"acknowledged":["acknowledged"],"in_progress":["acknowledged","in_progress"],"completed":["acknowledged","in_progress","completed"],"submitted":[]}[status]
            prior="submitted"
            for step,new in enumerate(transitions):
                uid=f"seed-update:{qid}:{step}"; when=stamp(d,10+step)
                s.run("MATCH (q:Request {id:$qid}),(w:Staff {id:'staff-sato'}) CREATE (u:RequestUpdate {id:$uid,from_status:$old,to_status:$new,at:datetime($at),note:$note}) CREATE (q)-[:HAS_UPDATE]->(u) CREATE (u)-[:PERFORMED_BY]->(w) SET q.status=$new,q.updated_at=datetime($at)",qid=qid,uid=uid,old=prior,new=new,at=when,note="対応を完了しました。" if new=="completed" else None).consume();prior=new
        # Each staff note's text is the spoken note itself: its events' evidence quotes in time order.
        s.run("""MATCH (n:SourceNote {author_type:'staff'})<-[:DERIVED_FROM]-(e:Event)
                 WITH n, e ORDER BY e.occurred_at
                 WITH n, collect(e.evidence_quote) AS quotes
                 SET n.text = reduce(t = '', q IN quotes | t + q)""").consume()
    print(f"Seeded fictional profiles, vocabulary, 7 days of events and 5 requests through {today} ({settings.facility_tz}).")

if __name__=="__main__":main()

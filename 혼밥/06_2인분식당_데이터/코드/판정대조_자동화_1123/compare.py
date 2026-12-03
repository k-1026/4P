import csv, hashlib, importlib.util, json, re, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path
import openpyxl

ROOT = Path.cwd()
WORK = ROOT / '.work-honbap'
OUT = ROOT / 'outputs/대구혼밥_대조_20261123'
BASE = ROOT / '혼밥_대구_네이버카카오_종합.xlsx'
def rd(p):
    with open(p, encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def wr(p, rows):
    with open(p, 'w', encoding='utf-8-sig', newline='') as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def col(r, prefix): return next((v or '' for k,v in r.items() if k and k.startswith(prefix)), '')
def tab(wb, name):
    vals=list(wb[name].values); keys=vals[0]
    return [{str(k): ('' if v is None else v) for k,v in zip(keys,row) if k is not None} for row in vals[1:] if any(v is not None for v in row)]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
files=[BASE,*ROOT.glob('*맵_혼밥_대구_구군별.xlsx'),*ROOT.joinpath('원본자료').glob('2인분식당_*.csv'),ROOT/'원본자료/다른세션_대구2인분이상_20261123/대구_2인분이상_식당_네이버카카오_구군별.csv']
hashes={str(p.relative_to(ROOT)):sha(p) for p in files}
(WORK/'input_hashes.json').write_text(json.dumps(hashes, ensure_ascii=False, indent=2),encoding='utf-8')
wb=openpyxl.load_workbook(BASE,read_only=True,data_only=True)
original=tab(wb,'종합'); orig_headers=list(original[0]); newev=tab(wb,'혼밥_1인분_근거')
# Read every sheet, including all matching notes, not just the preview rows.
all_sheets={s.title:list(s.values) for s in wb};wb.close()
form=rd(ROOT/'원본자료/2인분식당_수집양식_달서구표본_사전입력.csv')
forms={r['수집ID']:r for r in form}
final=rd(ROOT/'원본자료/2인분식당_최종판정_20261121.csv')
aside=rd(ROOT/'원본자료/2인분식당_신호원문_Aside_20261121.csv')
dining=rd(ROOT/'원본자료/2인분식당_수집양식_달서구표본_기본예비_채움_20261121.csv')
comparison=rd(ROOT/'원본자료/2인분식당_판정대조_Aside_다이닝코드_20261121.csv')
manual=rd(ROOT/'원본자료/2인분식당_미상64_손확인_20261121.csv')
external_path=ROOT/'원본자료/다른세션_대구2인분이상_20261123/대구_2인분이상_식당_네이버카카오_구군별.csv'
external=rd(external_path)
old=[]
for r in final:
    f=forms[r['수집ID']]
    old.append(dict(r, 구군=f['구군'],도로명주소=f['도로명주소'],관리번호=f['관리번호(인허가)']))
base_rows=[{'행ID':f'HB-{i:04d}','원본행':i+1,'상호':r['상호명'],'도로명주소':r['도로명주소'],'구군':r['구군'],'관리번호':r['인허가_관리번호']} for i,r in enumerate(original,1)]
wr(WORK/'base.csv',base_rows);wr(WORK/'old114.csv',old)
# The documented matcher is used directly. Do not rerun final_merge: its manual corrections would be lost.
for label,path in [('달서구114',WORK/'old114.csv'),('대구844',external_path)]:
    cmd=[sys.executable,'-I',str(ROOT/'매칭도구/store_match.py'),str(WORK/'base.csv'),str(path),str(WORK/f'match_{label}.csv'),'--r-name','상호','--r-addr','도로명주소','--r-gu','구군','--r-id','수집ID']
    subprocess.run(cmd,check=True,capture_output=True)
matches={k:rd(WORK/f'match_{k}.csv') for k in ['달서구114','대구844']}
spec=importlib.util.spec_from_file_location('matcher',ROOT/'매칭도구/store_match.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
spec=importlib.util.spec_from_file_location('judge',ROOT/'매칭도구/judge_signals.py');J=importlib.util.module_from_spec(spec);spec.loader.exec_module(J)
by_license=defaultdict(list)
for r in old:
    if r['관리번호']:by_license[r['관리번호']].append(r)
sources={'달서구114':{r['수집ID']:r for r in old},'대구844':{r['수집ID']:r for r in external}}
ev_old=defaultdict(list)
for r in aside:
    ev_old[r['수집ID']].append({'종류':r['근거_종류'],'원문':r['근거_원문'],'출처':r['근거_출처'],'URL':r['근거_URL'],'날짜':r['근거_작성일'],'제외':r['판정에서_뺌']})
for r in dining:
    for n in [1,2]:
        if r.get(f'근거{n}_원문'):
            ev_old[r['수집ID']].append({'종류':col(r,f'근거{n}_종류'),'원문':r[f'근거{n}_원문'],'출처':col(r,f'근거{n}_출처'),'URL':r.get(f'근거{n}_URL',''),'날짜':r.get(f'근거{n}_작성일',''),'제외':''})
ev_new=defaultdict(list)
for e in newev:ev_new[(e['구군'],M.norm_name(e['상호']))].append(e)
audit=[];review=[];records=[];details=[]
for idx,(b,r) in enumerate(zip(base_rows,original)):
    ident=b['행ID']; matched=[];notes=[];raw=[];links=[];minpos=False;entrypos=False;conditional=False;negative=[]
    ambiguous=False
    for label in sources:
        match=matches[label][idx]; sid=match['매칭_ID'];stage=match['매칭_단계']
        if label=='달서구114' and b['관리번호'] and len(by_license.get(b['관리번호'],[]))==1:
            rr=by_license[b['관리번호']][0];sid=rr['수집ID'];stage='ID_인허가관리번호'
        elif sid and stage.startswith(('A_','B_')):
            at=[x for x in sources[label].values() if x['구군']==b['구군'] and M.norm_addr(x['도로명주소'])==M.norm_addr(b['도로명주소']) and (M.norm_name(x['상호'])==M.norm_name(b['상호']) if stage.startswith('A_') else len(M.norm_name(x['상호']))>=2 and len(M.norm_name(b['상호']))>=2 and (M.norm_name(x['상호']) in M.norm_name(b['상호']) or M.norm_name(b['상호']) in M.norm_name(x['상호'])))]
            if len(at)>1: sid='';stage='검토_복수후보';ambiguous=True
        if not sid:
            if match['매칭_같은주소_다른상호'] or match['매칭_같은상호_다른주소'] or ambiguous:
                review.append([ident,b['구군'],b['상호'],b['도로명주소'],label,stage,match['매칭_같은주소_다른상호'],match['매칭_같은상호_다른주소'],'자동 연결하지 않음; 같은 가게인지 주소·지점 확인'])
            continue
        rr=sources[label][sid];matched.append((label,sid,stage,rr))
        if label=='달서구114':
            mo,en,sc,tm=rr['최종_최소주문'],rr['최종_1인입장'],rr['최종_범위'],rr['최종_시간대제한']
            memo=rr['최종_메모'];ev=ev_old[sid]
            # Preserve final manual decisions; unresolved source notes block a positive recommendation.
            weak=any(t in memo for t in ['검토필요','확정이 아님','엇갈림'])
            if mo.startswith('1인분') and not weak:minpos=True
            if en=='가능' and not weak:entrypos=True
            if mo.startswith('2인분') or en=='불가':negative.append((mo,en,sc,tm))
            if sc=='일부 메뉴' and en=='가능' and ('1인 뚝배기' in memo or '1인분' in memo):conditional=True
            if weak:notes.append('기존 최종 메모에 미해결 검토사항: '+memo)
            if rr['블로그_근거']:raw.append(rr['블로그_근거'])
            if memo:notes.append('달서구 최종 메모: '+memo)
        else:
            mo,en,sc,tm=col(rr,'최소주문_판정'),col(rr,'1인입장_판정'),col(rr,'조건_적용범위'),col(rr,'시간대제한')
            ev=[]
            for n in [1,2]:
                if rr.get(f'근거{n}_원문'):
                    ev.append({'종류':col(rr,f'근거{n}_종류'),'원문':rr[f'근거{n}_원문'],'출처':col(rr,f'근거{n}_출처'),'URL':rr.get(f'근거{n}_URL',''),'날짜':rr.get(f'근거{n}_작성일',''),'제외':''})
            official=[e for e in ev if e['종류'] in ['메뉴표기','사장답글','공공DB'] and J.COND2.search(e['원문']) and not J.DELIVERY.search(e['출처'])]
            if mo=='2인분이상_확정' and official:negative.append((mo,'미상',sc,tm))
            elif mo.startswith('2인分') or mo.startswith('2인분') or en=='불가':notes.append('844곳 자료의 리뷰·블로그/입장 판정은 단서로 보존; 기존 규칙 충족 여부 추가 확인')
            # Never import entry possibility derived from tags in the external search list.
        for e in ev:
            details.append([ident,b['구군'],b['상호'],label,sid,stage,rr['상호'],rr['도로명주소'],mo,en,sc,tm,e['종류'],e['원문'],e['출처'],e['날짜'],e['URL'],e['제외']])
            if not e['제외']:
                if e['원문']:raw.append(e['원문'])
                if e['URL']:links.append(e['URL'])
        if not ev:details.append([ident,b['구군'],b['상호'],label,sid,stage,rr['상호'],rr['도로명주소'],mo,en,sc,tm,'기존 최종판정',rr.get('블로그_근거',''),'', '', '',rr.get('최종_메모','')])
        audit.append([ident,label,sid,stage,mo,en])
    new=ev_new.get((b['구군'],M.norm_name(b['상호'])),[])
    for e in new:
        details.append([ident,b['구군'],b['상호'],'종합_근거시트','','구군+상호(종합파일 내부)',e['상호'],b['도로명주소'],r['1인분_최소주문판정'],r['1인입장판정'],'','',e['유형'],e['원문(발췌)'],e['출처'],e['날짜'],e['링크'],e['판정 반영']])
    # The integrated workbook's three positive labels have known rule shortfalls.
    if r['1인분_최소주문판정']=='1인분가능_확정' and '1인분' in str(r['판정근거_원문']):notes.append('종합파일의 1인분 표기는 양·가격 단위인지 확인 필요')
    if r['1인입장판정']=='가능':notes.append('종합파일의 입장 가능은 리뷰 1건 근거; 서로 다른 2건 또는 매장 안내 필요')
    original_positive=r['1인분_최소주문판정']=='1인분가능_확정' or r['1인입장판정']=='가능'
    conflict=bool(
        any(x[0].startswith('2인분') for x in negative) and (minpos or r['1인분_최소주문판정']=='1인분가능_확정')
        or any(x[1]=='불가' for x in negative) and (entrypos or r['1인입장판정']=='가능')
    )
    if conflict:notes.insert(0,'가능 단서와 제한 근거가 함께 있음; 메뉴·시간대·작성일 대조 필요')
    if r['참고시트']:
        state='참고 제외';priority='대상외';why='원본에서 비음식점·카페 참고 대상으로 분류';action='음식점 분석에서 제외; 원본 행은 보존'
    elif conflict:
        state='추가 확인';priority='1_우선';why='가능·제한 근거 병존';action='같은 메뉴·같은 시간대인지, 최신 매장 안내와 비교'
    elif minpos and entrypos and not negative:
        state='혼밥 가능';priority='확인됨';why='기존 최종판정에서 1인분 주문·혼자 입장 모두 충족, 미해결 메모 없음';action='방문 전 현재 영업·메뉴 확인'
    elif conditional and not any(x[1]=='불가' for x in negative):
        state='조건부 가능';priority='조건부_확인';why='1인 뚝배기 및 혼밥 후기 2건; 냄비탕만 2인분 제한';action='1인 뚝배기 메뉴·현재 가격·주문 시간 확인'
    else:
        state='추가 확인'
        strong=original_positive or minpos or entrypos or bool(new and any(e['유형'] not in ['상호에 혼밥 · 1인 포함'] for e in new))
        if negative:
            priority='1_제한확인';why='최소주문 또는 입장 제한 근거 있음';action='제한이 가게 전체인지 일부 메뉴인지, 현재도 적용되는지 확인'
        elif strong:
            priority='1_우선';why='혼밥·1인분 단서 있음, 확정 요건 부족';action='매장 1인분 주문과 혼자 입장 두 조건을 각각 보강'
        elif matched or ambiguous or r['상호에_혼밥'] or str(r['혼밥하기좋아요_태그수'] or '0') not in ['0','0.0']:
            priority='2_단서확인';why='기존 대조자료 또는 상호·태그 단서만 있음';action='매장 메뉴·사장님 안내 확인; 태그·상호만으로 확정 금지'
        else:
            priority='3_근거수집';why='혼자 입장·1인분 주문을 확인할 근거 부족';action='매장 메뉴 → 사장님 안내 → 서로 다른 후기 순으로 확인'
    if state=='조건부 가능':validated_min='1인 뚝배기 가능 / 냄비탕 2인분부터'
    elif minpos:validated_min='1인분가능_확정'
    elif negative:validated_min=' / '.join(dict.fromkeys(x[0] for x in negative if x[0]!='미상')) or '미상'
    else:validated_min='미상'
    validated_entry='불가' if any(x[1]=='불가' for x in negative) else ('가능' if entrypos else '미상')
    add={'대조_ID':ident,'종합_원본행':b['원본행'],'정리_결과':state,'확인_우선순위':priority,'판정_설명':why,'검증_최소주문':validated_min,'검증_1인입장':validated_entry,'제한_적용범위':' / '.join(dict.fromkeys(x[2] or '범위 미확인' for x in negative)),'제한_시간대':' / '.join(dict.fromkeys(x[3] for x in negative if x[3])),'추가_확인사항':action,'매칭_자료':' / '.join(x[0] for x in matched),'매칭_수집ID':' / '.join(x[1] for x in matched),'매칭_단계':' / '.join(x[2] for x in matched),'대조_근거원문':'\n'.join(dict.fromkeys(raw)),'대조_근거URL':'\n'.join(dict.fromkeys(links)),'대조_메모':'\n'.join(dict.fromkeys(notes)),'정리일':'2026-11-23'}
    records.append(dict(add,**r))

counts=Counter(r['정리_결과'] for r in records)
priority_counts=Counter(r['확인_우선순위'] for r in records)
assert len(records)==3482
assert counts['참고 제외']==21
assert sum(counts.values())==len(original)
assert len({r['대조_ID'] for r in records})==len(original)
assert all(all(o[k]==r[k] for k in orig_headers) for o,r in zip(original,records))
assert all(sha(ROOT/p)==h for p,h in hashes.items())
payload={'records':records,'original_headers':orig_headers,'details':details,'matching_review':review,'audit':audit,'counts':dict(counts),'priorities':dict(priority_counts),'sources':hashes,'original_sheets':{k:len(v) for k,v in all_sheets.items()}}
(WORK/'analysis.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'counts':dict(counts),'priorities':dict(priority_counts),'matched_base_rows':len({a[0] for a in audit}),'match_by_source':dict(Counter(a[1] for a in audit)),'matching_review':len(review),'evidence_rows':len(details),'possible':[r['상호명'] for r in records if r['정리_결과'] in ['혼밥 가능','조건부 가능']]},ensure_ascii=False))

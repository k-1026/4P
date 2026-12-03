import hashlib,json
from collections import Counter
from pathlib import Path
import openpyxl

root=Path.cwd(); work=root/'.work-honbap'
d=json.loads((work/'analysis.json').read_text(encoding='utf-8'))
p=root/'outputs/대구혼밥_대조_20261123/대구_혼밥가능여부_기존자료대조_20261123.xlsx'
source=openpyxl.load_workbook(root/'혼밥_대구_네이버카카오_종합.xlsx',read_only=True,data_only=True)
target=openpyxl.load_workbook(p,read_only=False,data_only=True)
orig=list(source['종합'].values)
rows=list(target['전체대조'].iter_rows(min_row=5,values_only=True)); headers=list(rows[0]); result=rows[1:]
assert len(result)==len(orig)-1==3482,(len(result),len(orig))
original_headers=list(orig[0]); original_indices=[headers.index(h) for h in original_headers]
for i,(a,b) in enumerate(zip(orig[1:],result),start=2):
    assert [None if v=='' else v for v in a]==[None if b[j]=='' else b[j] for j in original_indices],i
assert len({r[headers.index('대조_ID')] for r in result})==3482
counts=Counter(r[headers.index('정리_결과')] for r in result)
assert counts==Counter(d['counts']),(counts,d['counts'])
assert target['요약']['B7'].value==0
assert target['요약']['B8'].value==1
assert target['요약']['B9'].value==3460
assert target['요약']['B10'].value==21
assert target['요약']['B11'].value==3482
assert target['요약']['B22'].value==119,target['요약']['B22'].value
assert sum(target['요약'][f'B{i}'].value for i in range(17,21))==3460
assert target['혼밥가능'].max_row==6
possible=list(target['혼밥가능'].iter_rows(min_row=6,values_only=True))
assert len(possible)==1 and possible[0][2]=='송림동태찜탕' and possible[0][3]=='조건부 가능'
assert target['추가확인'].max_row==3465
assert target['매칭검토'].max_row==166
assert target['대조근거'].max_row==284
error_cells=[]
for s in target:
    for row in s:
        for c in row:
            if c.data_type=='e':error_cells.append((s.title,c.coordinate,c.value))
assert not error_cells,error_cells
formula_wb=openpyxl.load_workbook(p,read_only=False,data_only=False)
formula_count=sum(c.data_type=='f' for s in formula_wb for row in s for c in row)
assert formula_count>=10,formula_count
for s in ['추가확인','전체대조','대조근거','매칭검토']:
    assert formula_wb[s].tables and formula_wb[s].freeze_panes
unchanged=[]
for rel,h in d['sources'].items():
    assert hashlib.sha256((root/rel).read_bytes()).hexdigest()==h,rel
    unchanged.append(rel)
report={'status':'PASS','original_rows_preserved':3482,'original_columns_preserved':36,'counts':dict(counts),'matched_rows':119,'formula_count':formula_count,'error_cells':0,'source_files_unchanged':len(unchanged),'output':str(p),'bytes':p.stat().st_size}
(work/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True))

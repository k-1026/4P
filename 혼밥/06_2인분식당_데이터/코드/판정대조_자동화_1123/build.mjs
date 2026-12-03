import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';

const root=process.cwd();
const data=JSON.parse(await fs.readFile(path.join(root,'.work-honbap/analysis.json'),'utf8'));
const out=path.join(root,'outputs/대구혼밥_대조_20261123');
const wb=Workbook.create();
const navy='#173C50', teal='#DCEFEA', amber='#FFF0C7', ink='#243B48';
const letter=n=>{let v='';for(n++;n;n=Math.floor((n-1)/26))v=String.fromCharCode(65+(n-1)%26)+v;return v;};
const clean=v=>typeof v==='string'&&v.startsWith('=')?"'"+v:(v??'');
const sheets={};
function setup(name,headers,rows,note,widths={}){
  const sh=wb.worksheets.add(name);sheets[name]=sh;sh.showGridLines=false;
  const cols=headers.length,end=letter(cols-1),last=Math.max(6,rows.length+5);
  const used=sh.getRange(`A1:${end}${last}`);
  used.format.font={name:'Arial',size:10,color:ink};used.format.verticalAlignment='center';
  used.format.columnWidth=18;used.format.rowHeight=32;
  sh.getRange(`A1:${letter(Math.min(cols-1,7))}1`).merge();sh.getRange('A1').values=[[name]];
  sh.getRange(`A1:${end}1`).format={fill:navy,font:{name:'Arial',size:17,bold:true,color:'#FFFFFF'},rowHeight:38};
  sh.getRange(`A2:${letter(Math.min(cols-1,7))}3`).merge();sh.getRange('A2').values=[[note]];
  sh.getRange('A2:H3').format.wrapText=true;
  sh.getRange(`A5:${end}5`).values=[headers];sh.getRange(`A5:${end}5`).format={fill:navy,font:{bold:true,color:'#FFFFFF'},wrapText:true,rowHeight:40};
  if(rows.length){
    sh.getRange(`A6:${end}${rows.length+5}`).values=rows.map(row=>row.map(clean));
    sh.tables.add(`A5:${end}${rows.length+5}`,true,`Table${Object.keys(sheets).length}`);
    sh.getRange(`A6:${end}${rows.length+5}`).format.wrapText=true;
    sh.getRange(`A6:${end}${rows.length+5}`).format.rowHeight=82;
  } else {
    sh.getRange('A6:H7').merge();sh.getRange('A6').values=[['현재 자료와 기존 판정 기준으로 확정할 수 있는 가게가 없습니다. 추가확인 시트에서 우선순위별 확인 대상을 볼 수 있습니다.']];
    sh.getRange('A6:H7').format={fill:amber,wrapText:true};
  }
  for(const [col,width] of Object.entries(widths))sh.getRange(`${col}:${col}`).format.columnWidth=width;
  sh.freezePanes.freezeRows(5);sh.freezePanes.freezeColumns(3);
  return sh;
}

// Create the primary sheet first, with a compact result and an explicit limitation.
const summary=wb.worksheets.add('요약');sheets['요약']=summary;
summary.showGridLines=false;
summary.getRange('A1:H37').format={font:{name:'Arial',size:11,color:ink},rowHeight:26,columnWidth:16,verticalAlignment:'center'};
summary.getRange('A:A').format.columnWidth=31;summary.getRange('B:B').format.columnWidth=15;
summary.getRange('C:H').format.columnWidth=17;
summary.getRange('A1:H2').merge();summary.getRange('A1').values=[['대구 혼밥 자료 대조 결과']];summary.getRange('A1:H2').format={fill:navy,font:{size:22,bold:true,color:'#FFFFFF'}};
summary.getRange('A3:H4').merge();summary.getRange('A3').values=[['2026-11-23 정리 · 기존 파일만 대조했으며 새 온라인 수집은 하지 않았습니다.\n원본 3,482개 행을 보존했습니다. 음식점 3,461개 행은 검색 후보 목록이며, 혼밥 가능 확정 목록이 아닙니다.']];summary.getRange('A3:H4').format.wrapText=true;
const viewHeaders=['대조 ID','구·군','상호','결과','확인 순서','1인분 주문','혼자 입장','확인할 내용','판정 설명','제한 범위','시간 조건','도로명주소','네이버 지도','카카오 지도','대조자료','매칭 단계','근거 원문','근거 URL','검토 메모'];
const asView=r=>[r['대조_ID'],r['구군'],r['상호명'],r['정리_결과'],r['확인_우선순위'],r['검증_최소주문'],r['검증_1인입장'],r['추가_확인사항'],r['판정_설명'],r['제한_적용범위'],r['제한_시간대'],r['도로명주소'],r['네이버링크'],r['카카오링크'],r['매칭_자료'],r['매칭_단계'],r['대조_근거원문']||r['판정근거_원문'],r['대조_근거URL'],r['대조_메모']];
const order={'1_우선':0,'1_제한확인':1,'2_단서확인':2,'3_근거수집':3};
const pending=data.records.filter(r=>r['정리_결과']==='추가 확인').sort((a,b)=>(order[a['확인_우선순위']]-order[b['확인_우선순위']])||String(a['구군']).localeCompare(b['구군'],'ko')||String(a['상호명']).localeCompare(b['상호명'],'ko'));
setup('혼밥가능',viewHeaders,data.records.filter(r=>['혼밥 가능','조건부 가능'].includes(r['정리_결과'])).map(asView),'혼자 입장·1인분 주문이 모두 기존 기준을 충족해야 합니다. 검토 메모가 미해결이면 확정하지 않습니다.',{A:15,B:11,C:31,D:16,E:18,F:22,G:13,H:47,I:44,J:20,K:23,L:52,M:36,N:36,O:20,P:26,Q:70,R:50,S:75});
setup('추가확인',viewHeaders,pending.map(asView),'위에서부터 확인하세요: 가능 단서·상충 근거 → 제한 근거 → 상호·태그·기존자료 단서 → 근거 수집. 제한 근거가 있어도 가게 전체 혼밥 불가로 단정하지 않습니다.',{A:15,B:11,C:31,D:16,E:18,F:22,G:13,H:47,I:44,J:20,K:23,L:52,M:36,N:36,O:20,P:26,Q:70,R:50,S:75});
const allHeaders=Object.keys(data.records[0]);
setup('전체대조',allHeaders,data.records.map(r=>allHeaders.map(h=>r[h])),'원본 종합 시트의 행 순서와 36개 원본 열 값을 유지하고, 왼쪽에 17개 대조 열을 붙였습니다. 대조 ID와 종합_원본행으로 원본을 찾을 수 있습니다.',{A:15,B:16,C:17,D:21,E:52,F:24,G:17,H:25,I:28,J:53,K:23,L:29,M:35,N:85,O:60,P:85,Q:16,R:12,S:19,T:31});
setup('대조근거',['대조 ID','구·군','종합 상호','자료','기존 수집 ID','매칭 단계','기존 상호','기존 주소','기존 최소주문','기존 1인입장','적용 범위','시간 조건','근거 종류','원문','출처','작성일','URL','기존 제외·검토 표시'],data.details,'연결된 가게의 원문과 원래 판정을 보존했습니다. 제외된 근거와 기준 미달인 외부자료 판정도 표시하며, 원래 판정을 곧바로 새 확정 판정으로 쓰지 않습니다.',{A:15,B:11,C:30,D:21,E:22,F:29,G:30,H:53,I:26,J:18,K:19,L:25,M:24,N:92,O:36,P:25,Q:65,R:70});
setup('매칭검토',['대조 ID','구·군','종합 상호','종합 주소','대조자료','연결 상태','같은주소 후보','같은상호 다른주소 후보','확인할 내용'],data.matching_review,'상호만 같거나 주소만 같은 후보는 자동으로 붙이지 않았습니다. 지점·이전 여부를 확인한 뒤 연결해야 합니다. 아래 행은 같은 가게 확정 매칭에 포함하지 않습니다.',{A:15,B:11,C:33,D:54,E:21,F:27,G:80,H:90,I:68});
const rules=[
 ['목적','종합 목록에 기존 최소주문·혼자 입장 판정을 대조해 추가 확인할 대상을 찾음. 대구 전체 음식점 전수조사나 현행 영업 보증이 아님.'],
 ['기준문서','00_인수인계_2인분식당_20261123.md / 2인분식당_데이터체크_및_수집안내.md 3장 / 매칭도구/매칭규칙.md 7·8장'],
 ['병합 순서','기존 store_match.py 실행. 양쪽 인허가 관리번호가 있으면 ID 우선, 없으면 A(주소+상호) → B(주소+상호일부) → C(상호+같은 도로, 후보 1곳). D·없음·복수후보는 매칭검토에 남김.'],
 ['주소·상호 정규화','기존 store_match.py의 norm_addr·norm_name을 그대로 사용. 상호만 같다는 이유로 다른 지점에 기존 판정을 붙이지 않음.'],
 ['114곳 최종판정','손확인·블로그·수정 메모가 반영된 최종판정 파일을 사용. final_merge.py는 재실행하지 않아 2026-11-23의 수동 수정 8곳을 보존함.'],
 ['844곳 외부자료','검색으로 찾은 목록. 확정은 제시된 매장 메뉴·사장님 답글의 실제 N인분 제한 문구가 있을 때만 제한 근거로 반영. 리뷰·블로그 1건 및 혼자 태그는 단서로 보존하며 가능 확정에 쓰지 않음.'],
 ['혼밥 가능','1인분 주문 가능과 혼자 입장 가능을 따로 검증하고 둘 다 충족해야 함. 기존 최종 메모의 배달 여부·엇갈림 등 미해결 사항이 있으면 추가 확인.'],
 ['메뉴·입장 기준','혼밥·나홀로 메뉴/사장 안내는 근거. 값·양 단위 (1인분), 상호, 업종, 별점, 혼밥하기 좋아요 태그만으로 확정하지 않음. 리뷰로 입장을 판단하려면 서로 다른 2건 이상 필요.'],
 ['종합파일 3건 재검토','단스시·최고당돈가스 범어점은 리뷰 1건으로 입장 가능 처리됨. 와락김밥은 김밥(1인분) 표기만 있음. 원본 값은 유지하고 새 검증 칸에서는 추가 확인으로 구분.'],
 ['제한 범위','일부 메뉴의 2인분 조건을 가게 전체 혼밥 불가로 확대하지 않음. 시간 제한과 주문 인분 제한도 구분. 가능·제한 단서가 함께 있으면 작성일·메뉴·시간을 대조.'],
 ['확인 우선순위','1_우선: 가능 단서/기준 미달/상충. 1_제한확인: 제한 근거. 2_단서확인: 기존자료·상호·태그. 3_근거수집: 확인할 원문 부족. 우선순위는 조사 순서이며 가능성 점수 아님.'],
 ['수집 중인 자료','작업기록_20261123_대구전역/지도수집/out_*.csv는 로그·오류·부분 결과가 혼재하고 최종판정 전이므로 이번 확정 판정에 미반영. 완료 데이터 검증 후 별도 갱신 필요.'],
 ['다이닝코드 289곳','100곳·189곳 조사와 289곳 대응표는 부분주소·상호 중심으로 같은 가게 연결이 불완전함. 달서구 최종114에 통합된 판정을 우선 사용하며, 상호만으로 추가 확정하지 않음.'],
 ['수치 해석','개수는 이번 파일 내부 행 수. 다른 지점·이전·중복 후보가 남을 수 있어 대구 전체 혼밥 가능 비율이나 구군 비교 지표로 쓰지 않음.'],
 ['개인정보','리뷰 작성자·닉네임·프로필 정보는 새로 수집하지 않음. 외부 연락·웹 수집 없음.'],
 ['원본 보존','원본 파일을 저장하거나 수정하지 않음. 입력 파일 SHA-256을 생성 전후 확인. 전체대조의 원본 열·행수·값 일치 검증.'],
 ...Object.entries(data.sources).map(([file,hash])=>['입력 파일',`${file}\nSHA-256: ${hash}`])
];
setup('기준및출처',['항목','내용'],rules,'판정 방식·병합 순서·미반영 자료·입력 파일과 무결성 기록입니다.',{A:28,B:130});
sheets['기준및출처'].getRange(`B6:B${rules.length+5}`).format.wrapText=true;
sheets['기준및출처'].getRange(`A6:B${rules.length+5}`).format.rowHeight=64;

const end=data.records.length+5;
const resultCol=letter(allHeaders.indexOf('정리_결과')),priorityCol=letter(allHeaders.indexOf('확인_우선순위')),matchCol=letter(allHeaders.indexOf('매칭_자료'));
const range=h=>`'전체대조'!$${h}$6:$${h}$${end}`;
summary.getRange('A6:B6').values=[['정리 결과','행 수']];summary.getRange('A6:B6').format={fill:navy,font:{bold:true,color:'#FFFFFF'}};
const cats=['혼밥 가능','조건부 가능','추가 확인','참고 제외'];
for(let i=0;i<cats.length;i++){
 summary.getRange(`A${7+i}`).values=[[cats[i]]];summary.getRange(`B${7+i}`).formulas=[[`=COUNTIF(${range(resultCol)},A${7+i})`]];
}
summary.getRange('A11').values=[['전체 보존 행']];summary.getRange('B11').formulas=[['=SUM(B7:B10)']];
summary.getRange('A13:H14').merge();summary.getRange('A13').values=[['현재 기준으로 확정 가능한 혼밥 가게는 0개 행입니다.\n이는 혼밥 가능한 가게가 없다는 뜻이 아니라, 두 조건을 함께 입증할 자료가 부족하다는 뜻입니다.']];summary.getRange('A13:H14').format={fill:amber,wrapText:true,font:{bold:true}};
summary.getRange('A16:B16').values=[['추가 확인 순서','행 수']];summary.getRange('A16:B16').format={fill:navy,font:{bold:true,color:'#FFFFFF'}};
for(const [i,p] of ['1_우선','1_제한확인','2_단서확인','3_근거수집'].entries()){
 summary.getRange(`A${17+i}`).values=[[p]];summary.getRange(`B${17+i}`).formulas=[[`=COUNTIF(${range(priorityCol)},A${17+i})`]];
}
summary.getRange('A22').values=[['기존 자료와 연결된 행']];summary.getRange('B22').formulas=[[`=COUNTIF(${range(matchCol)},"달서구114")+COUNTIF(${range(matchCol)},"대구844")+COUNTIF(${range(matchCol)},"달서구114 / 대구844")`]];
summary.getRange('A24:H25').merge();summary.getRange('A24').values=[['읽는 순서: 추가확인에서 위쪽 행부터 검토 → 대조근거에서 원문 확인 → 매칭검토에서 같은 가게 여부 확인.\n전체대조에는 원본 종합 시트의 36개 열과 3,482개 행을 그대로 남겼습니다.']];summary.getRange('A24:H25').format={fill:teal,wrapText:true};
summary.getRange('A27:H28').merge();summary.getRange('A27').values=[['주의: 1인분 메뉴가 있어도 혼자 입장이 거절될 수 있고, 혼자 입장이 가능해도 2인분 이상을 주문해야 할 수 있습니다.\n일부 메뉴·시간대 제한은 가게 전체 불가로 판정하지 않았습니다.']];summary.getRange('A27:H28').format.wrapText=true;
summary.getRange('A30:H32').merge();summary.getRange('A30').values=[['자료 범위: 종합 파일 + 달서구 최종판정 114곳 + 대구 검색 기반 제한 목록 844곳 + 각 원문 근거.\n문서에 적힌 기존 매칭 규칙을 사용했습니다. 검증 전인 수집 로그를 새 확정 판정으로 쓰지 않았습니다.\n개수는 파일 내부 행 수이며, 대구 전체 혼밥 가능 비율로 해석할 수 없습니다.']];summary.getRange('A30:H32').format.wrapText=true;
summary.getRange('B7:B22').setNumberFormat('#,##0');
summary.freezePanes.freezeRows(4);
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'요약!A6:B22',tableMaxRows:17,tableMaxCols:2,maxChars:3500})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!|#SPILL!',options:{useRegex:true,maxResults:10},maxChars:1000})).ndjson);
await fs.mkdir(out,{recursive:true});
const output=await SpreadsheetFile.exportXlsx(wb);await output.save(path.join(out,'대구_혼밥가능여부_기존자료대조_20261123.xlsx'));
// Render each distinct view; tabular sheets show the visible leading columns.
for(const name of Object.keys(sheets)){
 const sheet=sheets[name];const range=name==='요약'?'A1:H32':name==='기준및출처'?'A1:B10':'A1:H9';
 const preview=await wb.render({sheetName:name,range,scale:1.4,format:'png'});
 await fs.writeFile(path.join(root,'.work-honbap',`preview_${name}.png`),new Uint8Array(await preview.arrayBuffer()));
}
console.log(JSON.stringify({output:path.join(out,'대구_혼밥가능여부_기존자료대조_20261123.xlsx'),counts:data.counts,priorities:data.priorities,priorityNames:data.records.filter(x=>x['확인_우선순위']==='1_우선').map(x=>x['상호명'])}));

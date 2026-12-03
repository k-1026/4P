// 사용: node check.js  → sprites_low.js, sprites_high.js 형식 검사
const fs=require('fs');global.window={};
let ok=true;
for(const f of ['sprites_low.js','sprites_high.js','sprites_lv12.js']){ if(fs.existsSync(f)) eval(fs.readFileSync(f,'utf8')); }
const S=window.SPRITES||{};
for(let lv=1;lv<=10;lv++){
  const s=S[lv]; if(!s){console.log(`Lv.${lv}: 없음`);continue}
  const err=[];
  if(!s.food)err.push('food 없음');
  if(!Array.isArray(s.rows)||s.rows.length!==48)err.push(`줄 수 ${s.rows&&s.rows.length} (48이어야 함)`);
  (s.rows||[]).forEach((r,i)=>{ if(r.length!==48)err.push(`${i}번 줄 길이 ${r.length}`);
    for(const ch of r){ if(ch!=='.'&&!(s.palette&&ch in s.palette)){err.push(`${i}번 줄에 팔레트 없는 글자 '${ch}'`);break} } });
  for(const i of [45,46,47]) if(s.rows&&s.rows[i]&&/[^.]/.test(s.rows[i])) err.push(`${i}번 줄은 비워야 함`);
  const filled=(s.rows||[]).join('').replace(/\./g,'').length;
  const colors=new Set((s.rows||[]).join('').replace(/\./g,'')).size;
  if(filled<500)err.push(`칠한 칸이 너무 적음 (${filled})`);
  console.log(`Lv.${lv} ${s.food}: ${err.length?'문제 '+err.length+'개':'통과'}  (칠한 칸 ${filled}, 색 ${colors}개)`);
  err.slice(0,8).forEach(e=>console.log('   - '+e)); if(err.length)ok=false;
}
process.exit(ok?0:1);

if(parent.CASE.noLib)throw Error('lib');
window.supabase={createClient(){const C=parent.CASE,L=C.log;
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 const tbl=t=>{let op='select',q={select:()=>q,eq:()=>q,in:()=>q,order:()=>q,insert:v=>(op='insert',q),delete:()=>(op='delete',q),
  upsert:v=>(op='upsert',L.push(['upsert',t,v]),q),maybeSingle:()=>q,single:()=>q,
  then:(ok,no)=>(async()=>{if(op!=='select'){L.push(['op',op,t]);await wait(C.slow||5);L.push(['done',op,t]);if(t==='consents'&&C.consentSaveErr)return{error:C.consentSaveErr};if(C.saveFail)return{error:{message:'x'}};return{data:null}}
   if(C.loadFail&&t==='diary')return{error:{message:'x'}};
   if(t==='profiles')return{data:{nick:'시험',joined_on:'2026-12-01'}};if(t==='user_prefs')return{data:{taste:[],notify:true}};
   if(t==='consents'){L.push(['consentsRead']);return{data:C.noRow?null:{policy_version:'2026-12-01'}}}return{data:t==='diary'?(C.rows||[]):[]}})().then(ok,no)};return q};
 return{auth:{getUser:async()=>C.gone?{data:{user:null},error:{code:'user_not_found',message:'User from sub claim in JWT does not exist'}}:C.netUser?{data:{user:null},error:{message:'Failed to fetch'}}:{data:{user:{id:'U1'}},error:null},getSession:async()=>({data:{session:!C.noSession&&localStorage.getItem('sb-fake-auth-token')?{user:{id:'U1',user_metadata:{}}}:null}}),
  signOut:async()=>{L.push(['signOut']);if(C.outFail)return{error:{message:'net'}};localStorage.removeItem('sb-fake-auth-token');return{}}},
  schema:()=>({from:tbl,rpc:async n=>{if(n==='diary_rank')return{data:[]};if(n==='admin_stats'){L.push(['rpc',n]);if(C.adminSlow)await wait(C.adminSlow);return C.admin?{data:{users:1}}:{error:{message:'관리자만 볼 수 있어요'}}}L.push(['rpc',n]);if(n==='consent_ok')return C.consentErr?{error:{message:'x'}}:{data:C.consent===undefined?true:C.consent};if(n==='policy_version')return C.polErr?{error:{message:'x'}}:{data:C.pol||'2026-12-03'};if(n==='cancel_signup')return{data:!!C.fresh};if(n!=='delete_my_account')L.push(['x',n]);await wait(C.rpcSlow||5);if(C.rpcThrow)throw Error('net');
   return C.rpcErr?{error:C.rpcErr}:{data:null}}})}}};

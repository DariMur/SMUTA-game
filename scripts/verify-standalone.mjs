import assert from 'node:assert/strict';
const base=process.argv[2]||'http://127.0.0.1:3218';
const cookie=new Map();
async function request(action,data={},jar=cookie,origin=base){
  const url=action==='bootstrap'?'/api/game?bootstrap=1':action==='state'?'/api/game?code='+data.code:'/api/game';
  const headers={cookie:[...jar].map(([k,v])=>k+'='+v).join(';'),origin};
  const options=action==='bootstrap'||action==='state'?{headers}:{method:'POST',headers:{...headers,'content-type':'application/json'},body:JSON.stringify({action,...data})};
  const response=await fetch(base+url,{...options,signal:AbortSignal.timeout(10000)});
  for(const entry of response.headers.getSetCookie()){const [k,v]=entry.split(';')[0].split('=');jar.set(k,v);}
  return {status:response.status,...await response.json()};
}
if(process.argv[3]){
  const state=await request('state',{code:process.argv[3]});
  assert.equal(state.status,200);assert.equal(state.participants,1);
  console.log('PASS: session and participant survived server restart');
}else{
  assert.equal((await request('bootstrap')).ready,true);
  const key=crypto.randomUUID();const created=await request('create',{key});assert.equal(created.status,200);
  assert.equal((await request('create',{key})).code,created.code);
  const code=created.code,player=new Map();
  assert.equal((await request('join',{code},player)).joined,true);
  assert.equal((await request('start',{code},player)).status,403);
  assert.equal((await request('start',{code})).phase,'reading');
  const state=await request('state',{code},player);assert.equal(state.participants,1);assert.equal(state.choices.length,4);
  assert.equal((await request('join',{code},player,'https://wrong.example')).status,403);
  console.log('PASS: standalone bootstrap, create, idempotency, join, owner authorization, start, state and CSRF');
  console.log('PERSISTENCE_CODE='+code);
}

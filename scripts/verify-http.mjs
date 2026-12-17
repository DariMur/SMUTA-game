import assert from 'node:assert/strict';
import {setTimeout as delay} from 'node:timers/promises';
const base=process.argv[2]||'http://127.0.0.1:5173';
const jar=()=>new Map();
async function req(c,action,data={}){
  const headers={cookie:[...c].map(([k,v])=>k+'='+v).join(';'),origin:base};
  if(process.env.SMUTA_TEST_SERVICE_TOKEN){assert.equal(new URL(base).origin,'https://smuta-voevoda-game.ovalcapybara6.chatgpt.site');headers['OAI-Sites-Authorization']='Bearer '+process.env.SMUTA_TEST_SERVICE_TOKEN;}
  const path=action==='bootstrap'?'/api/game?bootstrap=1':action==='state'?'/api/game?code='+data.code:'/api/game';
  const options=action==='bootstrap'||action==='state'?{headers}:{method:'POST',headers:{...headers,'content-type':'application/json'},body:JSON.stringify({action,...data})};
  const res=await fetch(base+path,{...options,signal:AbortSignal.timeout(60000)});
  for(const s of res.headers.getSetCookie()){const [k,v]=s.split(';')[0].split('=');c.set(k,v);}
  const body=await res.json();return {status:res.status,...body};
}
const owner=jar();assert.equal((await req(owner,'bootstrap')).status,200);
const key=crypto.randomUUID();const created=await req(owner,'create',{key});assert.equal(created.status,200,JSON.stringify(created));const {code}=created;
assert.equal((await req(owner,'create',{key})).code,code,'create must be idempotent');
assert.equal((await req(jar(),'start',{code})).status,403,'stranger cannot start');
const players=Array.from({length:100},jar);
const joins=await Promise.all(players.map(c=>req(c,'join',{code})));assert.equal(joins.filter(r=>r.status===200).length,100,JSON.stringify(joins.filter(r=>r.status!==200)));
assert.equal((await req(owner,'state',{code})).participants,100);
assert.equal((await req(jar(),'join',{code})).status,409);
assert.equal((await req(players[0],'join',{code})).participants,100);
let state=await req(owner,'start',{code});assert.equal(state.phase,'reading');
console.log('PASS: idempotent creation, owner authorization, 100 concurrent joins, capacity, repeated join');
let stopped=false,latencyFailure;const observations=[],acks=[],pollErrors=[];
async function poll(c,projector=false){while(!stopped){try{const s=await req(c,'state',{code});assert.equal(s.status,200);if(projector)observations.push({at:performance.now(),version:s.version});}catch(e){pollErrors.push(String(e));}await delay(1000);}}
const polling=[...players.map(c=>poll(c)),poll(owner,true)];
try{
await delay(Math.max(0,state.deadline-Date.now()+100));state=await req(owner,'state',{code});assert.equal(state.phase,'voting');
const started=performance.now();const votes=await Promise.all(players.map(async(c,i)=>{const s=await req(c,'vote',{code,round:0,choice:i%4,revision:1,scenario:state.scenario});acks.push({at:performance.now(),version:s.version});return s;}));
assert.equal(votes.filter(r=>r.status===200).length,100,JSON.stringify(votes.filter(r=>r.status!==200)));
const voteMilliseconds=Math.round(performance.now()-started),at=performance.now();state=await req(owner,'state',{code});assert.equal(state.answered,100);assert.ok(performance.now()-at<2000,'count read must finish within 2s');assert.equal(state.history.length,0);
assert.equal((await req(players[0],'vote',{code,round:1,choice:0,revision:2,scenario:state.scenario})).status,409);
assert.equal((await req(players[0],'vote',{code,round:0,choice:4,revision:2,scenario:state.scenario})).status,409);
await req(players[0],'vote',{code,round:0,choice:1,revision:3,scenario:state.scenario});
state=await req(players[0],'state',{code});assert.equal(state.mine.choice,1);assert.equal(state.answered,100);
console.log('PASS: 100 concurrent votes, hidden distribution, stale/invalid rejection, vote replacement; batch='+voteMilliseconds+'ms');
await delay(2200);
try{const latencies=acks.map(ack=>{const seen=observations.find(o=>o.version>=ack.version);assert.ok(seen,'projector must observe each acknowledged version: '+JSON.stringify({ack,observations:observations.slice(-5),pollErrors}));return Math.max(0,seen.at-ack.at);});
assert.ok(Math.max(...latencies)<=2000,'projector latency exceeded 2s: '+Math.round(Math.max(...latencies))+'ms');
console.log('PASS: 100 client polling loops plus projector; max ACK-to-projector read latency='+Math.round(Math.max(...latencies))+'ms');}catch(e){latencyFailure=e;console.log('FAIL: projector latency check (deadline tests will still run)');}
await delay(Math.max(0,state.deadline-Date.now()-15));
const racing=await Promise.all(players.map((c,i)=>req(c,'vote',{code,round:0,choice:(i+1)%4,revision:10,scenario:state.scenario})));
assert.ok(racing.every(s=>s.status===200||s.status===409),'race accepts or rejects atomically');
state=await req(owner,'state',{code});assert.equal(state.phase,'result');assert.equal(state.history[0].counts.reduce((a,b)=>a+b,0),100);
const expected=[0,0,0,0];racing.forEach((s,i)=>expected[s.status===200?(i+1)%4:i===0?1:i%4]++);
assert.deepEqual(state.history[0].counts,expected,'closed counts must match accepted deadline-race writes');
assert.equal((await req(players[0],'vote',{code,round:0,choice:0,revision:4,scenario:state.scenario})).status,409);
assert.deepEqual(pollErrors,[]);
console.log('PASS: 100 writes racing server close, immutable tally, late vote rejection');
console.log(JSON.stringify({code,players:100,voteMilliseconds,counts:state.history[0].counts}));
if(latencyFailure)throw latencyFailure;
}finally{stopped=true;await Promise.all(polling);}

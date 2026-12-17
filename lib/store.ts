import {rateWindow} from './rate-window.ts';
import {env} from 'cloudflare:workers';
import {createGame,touch,type Game} from './engine.ts';
export class ApiError extends Error{constructor(message:string,public status=400,public retryAfter?:number){super(message);}}
export const database=()=>env.DB as D1Database;
export const token=()=>crypto.randomUUID()+crypto.randomUUID();
export async function hash(s:string){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)))].map(x=>x.toString(16).padStart(2,'0')).join('');}
export async function rate(key:string,max:number,window:number){const db=database();await db.prepare('DELETE FROM limits WHERE key IN (SELECT key FROM limits WHERE expires<? LIMIT 20)').bind(Date.now()).run();const {bucket,retryAfter}=rateWindow(Date.now(),window);const r=await db.prepare('INSERT INTO limits(key,count,expires) VALUES (?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1 RETURNING count').bind(key+':'+bucket,Date.now()+window*2).first<{count:number}>();if(r&&r.count>max)throw new ApiError('Слишком много запросов. Повторите позже.',429,retryAfter);}

const DAY=86400000;
// Session activity lives in its own row: a poll must never rewrite the session
// document (it carries the whole 15-round script and history).
type Row={owner:string,version:number,data:string,expires:number,lastSeen:number|null};
type Stats={participants:number,joined:boolean,answered:number,mine:{choice:number,revision:number}|null};

export async function create(owner:string,key:string,now:number){const db=database();await db.prepare(`DELETE FROM sessions WHERE code IN (SELECT s.code FROM sessions s LEFT JOIN heartbeat h ON h.code=s.code WHERE MAX(s.expires,COALESCE(h.expires,0))<? LIMIT 20)`).bind(now).run();await db.prepare('DELETE FROM members WHERE code NOT IN (SELECT code FROM sessions)').run();await db.prepare('DELETE FROM votes WHERE code NOT IN (SELECT code FROM sessions)').run();await db.prepare('DELETE FROM heartbeat WHERE code NOT IN (SELECT code FROM sessions)').run();const creation=await hash(owner+key),ownerHash=await hash(owner);let old=await db.prepare('SELECT code FROM sessions WHERE creation=?').bind(creation).first<{code:string}>();if(old)return old.code;await rate('create:'+ownerHash,5,3600000);for(let i=0;i<8;i++){const code=crypto.randomUUID().replaceAll('-','').slice(0,6).toUpperCase();try {await db.prepare('INSERT INTO sessions VALUES (?,?,?,0,?,?)').bind(code,ownerHash,creation,JSON.stringify(createGame(now)),now+DAY).run();await db.prepare('INSERT OR IGNORE INTO heartbeat(code,last_seen,expires) VALUES (?,?,?)').bind(code,now,now+DAY).run();return code;}catch{old=await db.prepare('SELECT code FROM sessions WHERE creation=?').bind(creation).first<{code:string}>();if(old)return old.code;}}throw new ApiError('Не удалось создать код',503);}

const ROUND="json_extract(s.data,'$.round')";
export async function load(code:string,player:string){
  const db=database();
  const row=await db.prepare(`SELECT s.owner AS owner,s.version AS version,s.data AS data,MAX(s.expires,COALESCE(h.expires,0)) AS expires,h.last_seen AS lastSeen,(SELECT COUNT(*) FROM members m WHERE m.code=s.code) AS participants,(SELECT 1 FROM members m WHERE m.code=s.code AND m.player=?2) AS joined,(SELECT COUNT(*) FROM votes v WHERE v.code=s.code AND v.round=${ROUND}) AS answered,(SELECT v.choice FROM votes v WHERE v.code=s.code AND v.round=${ROUND} AND v.player=?2) AS mine,(SELECT v.revision FROM votes v WHERE v.code=s.code AND v.round=${ROUND} AND v.player=?2) AS mineRevision FROM sessions s LEFT JOIN heartbeat h ON h.code=s.code WHERE s.code=?1`).bind(code,player).first<Row&{participants:number,joined:number|null,answered:number,mine:number|null,mineRevision:number|null}>();
  if(!row)throw new ApiError('Неизвестный код игры',404);
  const now=Date.now();
  if(row.expires<now){await db.prepare('DELETE FROM sessions WHERE code=?').bind(code).run();throw new ApiError('Срок хранения игры истёк',410);}
  const stats:Stats={participants:row.participants??0,joined:!!row.joined,answered:row.answered??0,mine:row.mine==null?null:{choice:row.mine,revision:row.mineRevision??0}};
  const g=JSON.parse(row.data) as Game;
  // Sessions written before the script moved out of the document still carry a
  // 39 KB copy; drop it so the next persist shrinks the row.
  if('script' in g)delete (g as unknown as {script?:unknown}).script;
  return {row,g,now,stats};
}

// Activity is written at most once every few seconds per session; the 60s
// pause threshold does not need per-request precision.
export async function beat(code:string,lastSeen:number|null,now:number){
  if(lastSeen!==null&&now-lastSeen<10000)return;
  await database().prepare('INSERT INTO heartbeat(code,last_seen,expires) VALUES (?,?,?) ON CONFLICT(code) DO UPDATE SET last_seen=excluded.last_seen,expires=MAX(heartbeat.expires,excluded.expires)').bind(code,now,now+DAY).run();
}

export async function stats(code:string,player:string,round:number):Promise<Stats>{
  const r=await database().prepare('SELECT (SELECT COUNT(*) FROM members WHERE code=?1) AS participants,(SELECT 1 FROM members WHERE code=?1 AND player=?2) AS joined,(SELECT COUNT(*) FROM votes WHERE code=?1 AND round=?3) AS answered,(SELECT choice FROM votes WHERE code=?1 AND round=?3 AND player=?2) AS mine,(SELECT revision FROM votes WHERE code=?1 AND round=?3 AND player=?2) AS mineRevision').bind(code,player,round).first<{participants:number,joined:number|null,answered:number,mine:number|null,mineRevision:number|null}>();
  return {participants:r?.participants??0,joined:!!r?.joined,answered:r?.answered??0,mine:r?.mine==null?null:{choice:r.mine,revision:r.mineRevision??0}};
}

export async function isMember(code:string,player:string){
  const r=await database().prepare('SELECT 1 AS ok FROM members WHERE code=? AND player=?').bind(code,player).first<{ok:number}>();
  return !!r;
}

export async function addMember(code:string,player:string,now:number):Promise<'added'|'exists'|'full'>{
  const db=database();
  const r=await db.prepare('INSERT INTO members(code,player,joined_at) SELECT ?,?,? WHERE (SELECT COUNT(*) FROM members WHERE code=?)<100 ON CONFLICT(code,player) DO NOTHING').bind(code,player,now,code).run();
  if(r.meta.changes)return 'added';
  return await isMember(code,player)?'exists':'full';
}

export async function votesFor(code:string,round:number){
  const r=await database().prepare('SELECT player,choice,revision FROM votes WHERE code=? AND round=?').bind(code,round).all<{player:string,choice:number,revision:number}>();
  const out:Record<string,{choice:number,revision:number}>={};
  for(const v of r.results??[])out[v.player]={choice:v.choice,revision:v.revision};
  return out;
}

// One small row per vote. The deadline and revision checks run inside the
// statement, so concurrent voters never contend for the session document.
export async function castVote(code:string,round:number,player:string,choice:number,revision:number,deadline:number){
  const r=await database().prepare("INSERT INTO votes(code,round,player,choice,revision) SELECT ?1,?2,?3,?4,?5 WHERE ?6 > CAST(unixepoch('subsec')*1000 AS INTEGER) ON CONFLICT(code,round,player) DO UPDATE SET choice=excluded.choice,revision=excluded.revision WHERE excluded.revision>votes.revision").bind(code,round,player,choice,revision,deadline).run();
  return !!r.meta.changes;
}

export function snapshot(g:Game){return `${g.phase}|${g.round}|${g.paused}|${g.deadline}|${g.events.length}|${g.history.length}`;}

export async function persist(code:string,g:Game,version:number,now:number){
  const expires=g.phase==='finished'?g.finishedAt+7*DAY:g.phase==='lobby'?g.created+DAY:now+DAY;
  g.version=version+1;
  const r=await database().prepare('UPDATE sessions SET data=?,version=?,expires=? WHERE code=? AND version=?').bind(JSON.stringify(g),g.version,expires,code,version).run();
  return !!r.meta.changes;
}

// Only phase transitions and host actions touch the session document. If a
// concurrent writer wins the version guard we return its snapshot instead of
// queueing retries, so a poll never turns into a 503.
export async function transact(code:string,id:string,owner:string,mutate:((g:Game,isOwner:boolean,now:number)=>void)|null){
  for(let attempt=0;attempt<4;attempt++){
    const {row,g,now,stats}=await load(code,id);
    await beat(code,row.lastSeen,now);
    const isOwner=owner?await hash(owner)===row.owner:false;
    const roundBefore=g.round;
    g.lastSeen=Math.max(g.lastSeen,row.lastSeen??0);
    const before=snapshot(g);
    const counted=g.phase==='voting'&&now>=g.deadline?await votesFor(code,g.round):undefined;
    touch(g,now,Math.random,counted);
    if(mutate)mutate(g,isOwner,now);
    if(g.round!==roundBefore){stats.answered=0;stats.mine=null;}
    if(snapshot(g)===before){g.version=row.version;return {g,now,isOwner,stats};}
    if(await persist(code,g,row.version,now))return {g,now,isOwner,stats};
    await new Promise(resolve=>setTimeout(resolve,4+Math.random()*12));
  }
  const {row,g,now,stats}=await load(code,id);g.version=row.version;
  return {g,now,isOwner:owner?await hash(owner)===row.owner:false,stats};
}

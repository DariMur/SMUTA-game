import {rateWindow} from './rate-window.ts';
import {env} from 'cloudflare:workers';
import {createGame,touch,type Game} from './engine.ts';
export class ApiError extends Error{constructor(message:string,public status=400,public retryAfter?:number){super(message);}}
export const database=()=>env.DB as D1Database;
export const token=()=>crypto.randomUUID()+crypto.randomUUID();
export async function hash(s:string){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)))].map(x=>x.toString(16).padStart(2,'0')).join('');}
export async function rate(key:string,max:number,window:number){const db=database();await db.prepare('DELETE FROM limits WHERE key IN (SELECT key FROM limits WHERE expires<? LIMIT 20)').bind(Date.now()).run();const {bucket,retryAfter}=rateWindow(Date.now(),window);const r=await db.prepare('INSERT INTO limits(key,count,expires) VALUES (?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1 RETURNING count').bind(key+':'+bucket,Date.now()+window*2).first<{count:number}>();if(r&&r.count>max)throw new ApiError('Слишком много запросов. Повторите позже.',429,retryAfter);}
export async function create(owner:string,key:string,now:number){const db=database();await db.prepare('DELETE FROM sessions WHERE code IN (SELECT code FROM sessions WHERE expires<? LIMIT 20)').bind(now).run();const creation=await hash(owner+key),ownerHash=await hash(owner);let old=await db.prepare('SELECT code FROM sessions WHERE creation=?').bind(creation).first<{code:string}>();if(old)return old.code;await rate('create:'+ownerHash,5,3600000);for(let i=0;i<8;i++){const code=crypto.randomUUID().replaceAll('-','').slice(0,6).toUpperCase();try {await db.prepare('INSERT INTO sessions VALUES (?,?,?,0,?,?)').bind(code,ownerHash,creation,JSON.stringify(createGame(now)),now+86400000).run();return code;}catch{old=await db.prepare('SELECT code FROM sessions WHERE creation=?').bind(creation).first<{code:string}>();if(old)return old.code;}}throw new ApiError('Не удалось создать код',503);}
export async function transact(code:string,id:string,owner:string,mutate:((g:Game,isOwner:boolean,now:number)=>void)|null,casting=false){const db=database();for(let attempt=0;attempt<160;attempt++){const observedAt=Date.now();
type Row={owner:string,version:number,data:string,expires:number,scene?:string};
// One roundtrip for an ordinary poll. Preserve stale activity until touch can
// detect the >60s gap. The large immutable script stays in D1 on this path.
const row=mutate
?await db.prepare('SELECT * FROM sessions WHERE code=?').bind(code).first<Row>()
:await db.prepare(`UPDATE sessions SET
 data=CASE WHEN expires<? OR (json_extract(data,'$.phase') NOT IN ('lobby','finished') AND ?-json_extract(data,'$.lastSeen')>60000) THEN data ELSE json_set(data,'$.lastSeen',MAX(json_extract(data,'$.lastSeen'),?)) END,
 expires=CASE WHEN expires<? OR json_extract(data,'$.phase') IN ('lobby','finished') THEN expires ELSE MAX(expires,?) END
 WHERE code=? RETURNING owner,version,expires,json_remove(data,'$.script') AS data,
 json_object('title',json_extract(data,'$.script['||json_extract(data,'$.round')||'].title'),'year',json_extract(data,'$.script['||json_extract(data,'$.round')||'].year')) AS scene`)
.bind(observedAt,observedAt,observedAt,observedAt,observedAt+86400000,code).first<Row>();
if(!row)throw new ApiError('Неизвестный код игры',404);const now=Date.now();if(row.expires<now){await db.prepare('DELETE FROM sessions WHERE code=? AND expires<?').bind(code,now).run();throw new ApiError('Срок хранения игры истёк',410);}const g=JSON.parse(row.data) as Game;
if(!mutate){if(g.phase!=='lobby'&&g.phase!=='finished'&&!g.paused&&now>=g.deadline){const full=await db.prepare('SELECT data FROM sessions WHERE code=? AND version=?').bind(code,row.version).first<{data:string}>();if(!full)continue;g.script=(JSON.parse(full.data) as Game).script;}else{g.script=[];g.script[g.round]=JSON.parse(row.scene!);}}
const before={phase:g.phase,round:g.round,paused:g.paused,deadline:g.deadline,events:g.events.length,history:g.history.length};const isOwner=owner?await hash(owner)===row.owner:false;touch(g,now);if(mutate)mutate(g,isOwner,now);
// A plain poll refreshes activity without becoming a new game revision.
// A concurrent mutation wins the version guard: return this snapshot and let
// the next poll observe it instead of joining the mutation retry queue.
const changed=mutate||g.phase!==before.phase||g.round!==before.round||g.paused!==before.paused||g.deadline!==before.deadline||g.events.length!==before.events||g.history.length!==before.history;
if(!changed){g.version=row.version;return {g,now,isOwner};}

if(!mutate&&!g.script[0]?.choices){const full=await db.prepare('SELECT data FROM sessions WHERE code=? AND version=?').bind(code,row.version).first<{data:string}>();if(!full)continue;g.script=(JSON.parse(full.data) as Game).script;}g.version=row.version+1;const expires=g.phase==='finished'?g.finishedAt+7*86400000:g.phase==='lobby'?g.created+86400000:now+86400000;const result=await db.prepare("UPDATE sessions SET data=?,version=?,expires=? WHERE code=? AND version=? AND (?=0 OR ? > CAST(unixepoch('subsec')*1000 AS INTEGER))").bind(JSON.stringify(g),g.version,expires,code,row.version,casting?1:0,g.deadline).run();if(result.meta.changes)return {g,now,isOwner};await new Promise(resolve=>setTimeout(resolve,5+Math.random()*40));}throw new ApiError('Сервер занят, повторите запрос',503);}

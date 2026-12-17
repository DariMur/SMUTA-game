import {create,transact,load,beat,addMember,castVote,token,rate,ApiError} from '@/lib/store';
import {publicGame,start,vote} from '@/lib/engine';
function cookies(r:Request){return Object.fromEntries((r.headers.get('cookie')||'').split(';').map(s=>s.trim().split('=')));}
function reply(data:unknown,status=200,extra:Record<string,string>={}){return Response.json(data,{status,headers:{'Cache-Control':'no-store',...extra}});}
async function readBody(r:Request){const reader=r.body?.getReader();if(!reader)throw new ApiError('Пустой запрос');const parts:Uint8Array[]=[];let size=0;try{for(;;){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>8192){await reader.cancel();throw new ApiError('Запрос слишком большой',413);}parts.push(value);}}finally{reader.releaseLock();}const result=new Uint8Array(size);let offset=0;for(const part of parts){result.set(part,offset);offset+=part.length;}return new TextDecoder().decode(result);}
async function handle(r:Request){const url=new URL(r.url),ck=cookies(r);let owner=ck.smuta_owner||'',id=ck.smuta_player||'';const fresh=!id;if(!id)id=token();const secure=url.protocol==='https:'?'; Secure':'';const cookie=(name:string,value:string)=>`${name}=${value}; Path=/; HttpOnly; SameSite=Strict; Max-Age=604800${secure}`;
try {if(r.method==='GET'&&url.searchParams.has('bootstrap')){if(!owner)owner=token();return reply({ready:true},200,{'Set-Cookie':cookie('smuta_owner',owner)});}let body:Record<string,any>={};if(r.method==='POST'){if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError('Ожидается JSON',415);const raw=await readBody(r);body=JSON.parse(raw);if(!body||typeof body!=='object'||Array.isArray(body))throw new ApiError('Некорректный запрос');}const action=r.method==='GET'?'state':body.action;
if(r.method==='POST'&&r.headers.get('origin')!==url.origin)throw new ApiError('Запрос с другого сайта запрещён',403);
if(action==='create'){if(typeof body.key!=='string'||body.key.length>100)throw new ApiError('Нужен ключ создания');if(!owner)throw new ApiError('Обновите страницу для создания игры',409);const code=await create(owner,body.key,Date.now());return reply({code,host:'/host/'+code,screen:'/screen/'+code,play:'/play/'+code},200,{'Set-Cookie':cookie('smuta_owner',owner)});}
const code=String(body.code||url.searchParams.get('code')||'').toUpperCase();if(!/^[A-F0-9]{6}$/.test(code)){await rate('bad:'+id,10,60000);throw new ApiError('Введите шестизначный код игры');}
if(!['state','join','vote','start'].includes(action))throw new ApiError('Неизвестная команда');
if(action==='vote')await rate('vote:'+code+':'+id,10,10000);
const headers:Record<string,string>={};if(fresh)headers['Set-Cookie']=cookie('smuta_player',id);
if(action==='join'){
  const {row,g,now,stats:live}=await load(code,id);await beat(code,row.lastSeen,now);
  const result=await addMember(code,id,now);if(result==='full')throw new ApiError('В игре уже 100 участников',409);
  if(result==='added'){live.participants+=1;live.joined=true;}
  g.version=row.version;
  return reply({...publicGame(g,id,now,live),isOwner:false},200,headers);
}
if(action==='vote'){
  const {row,g,now,stats:live}=await load(code,id);await beat(code,row.lastSeen,now);
  vote(g,id,body.round,body.choice,body.revision,body.scenario,now,live.joined);
  const changed=await castVote(code,g.round,id,body.choice,body.revision,g.deadline);
  if(changed){if(!live.mine)live.answered+=1;live.mine={choice:body.choice,revision:body.revision};}
  g.version=row.version;
  return reply({...publicGame(g,id,now,live),isOwner:false},200,headers);
}
const {g,now,isOwner,stats:live}=await transact(code,id,owner,action==='state'?null:(g,isOwner,now)=>{if(!isOwner)throw new ApiError('Управление доступно только ведущему',403);start(g,now);});
return reply({...publicGame(g,id,now,live),isOwner},200,headers);
}catch(e){const errorHeaders:Record<string,string>=fresh?{'Set-Cookie':cookie('smuta_player',id)}:{};if(e instanceof ApiError&&e.status===404){try{await rate('bad:'+id,10,60000);}catch(rateError){if(rateError instanceof ApiError&&rateError.status===429)return reply({error:rateError.message},429,{...errorHeaders,'Retry-After':String(rateError.retryAfter)});throw rateError;}}if(e instanceof ApiError)return reply({error:e.message},e.status,{...errorHeaders,...(e.status===429?{'Retry-After':String(e.retryAfter)}:{})});if(e instanceof SyntaxError)return reply({error:'Некорректный JSON'},400);if(e instanceof Error&&/Голос|голос|войдите/.test(e.message))return reply({error:e.message},409);console.error('Game request failed',e instanceof Error?`${e.name}: ${e.message}`:String(e));return reply({error:'Сервер временно недоступен. Повторяем подключение.'},503);}}
export const GET=handle;export const POST=handle;

// Supervises the standalone dev server.
//
// `wrangler dev` is the only runtime Cloudflare ships for a local D1 binding, and
// it is a development server: it can exit on its own, or stay alive with a dead
// listening socket. Both look like "container Up, every request 502". Instead of
// restarting the whole container (which replays migrations and drops the port for
// tens of seconds), this supervisor restarts only the server process group.
//
// A probe must fail `PROBE_FAILS` times in a row before the server is restarted,
// so a single slow request under load can never take the game down.
import {spawn} from 'node:child_process';
import fs from 'node:fs';

const port = Number(process.env.PORT || 3000);
const dataDir = process.env.DATA_DIR || '/data';
const state = `${dataDir}/state`;
const logLevel = process.env.WRANGLER_LOG_LEVEL || 'warn';
const interval = Number(process.env.PROBE_INTERVAL_MS || 2000);
const maxFails = Number(process.env.PROBE_FAILS || 3);
const probeTimeout = Number(process.env.PROBE_TIMEOUT_MS || 2000);
const grace = Number(process.env.START_GRACE_MS || 25000);
// workerd grows its heap monotonically under a long game (roughly 100 MB per
// round at 50 players, ~1 GB total at round 15). A restart is cheap and safe —
// the game state lives in D1 — so the supervisor recycles the process before the
// host runs out of RAM. The default leaves a normal 50-player game untouched.
const memoryLimitMb = Number(process.env.MEMORY_LIMIT_MB || 1800);
const root = process.env.APP_ROOT || '/app';

const log = message => process.stderr.write(`supervisor: ${message}\n`);
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

let child = null;
let stopping = false;
let killing = false;
let restarts = 0;
let lastStart = 0;

function start() {
  lastStart = Date.now();
  child = spawn(process.execPath, [
    '--import', './scripts/sites-env.mjs',
    './node_modules/wrangler/bin/wrangler.js', 'dev', '--local',
    '--config', 'dist/server/wrangler.docker.json',
    '--persist-to', state,
    '--ip', '0.0.0.0', '--port', String(port), '--inspector-port', '0',
    '--show-interactive-dev-session', 'false', '--log-level', logLevel,
  ], {cwd: root, stdio: ['ignore', 'inherit', 'inherit'], detached: true});
  child.on('error', error => log(`spawn failed: ${error.message}`));
  child.on('exit', (code, signal) => {
    if (stopping || killing) return;
    log(`server exited (code=${code} signal=${signal}) after ${((Date.now() - lastStart) / 1000).toFixed(0)}s`);
    child = null;
    void restart();
  });
  log(`server started pid ${child.pid} on port ${port}`);
}

async function restart() {
  if (Date.now() - lastStart > 60000) restarts = 0;
  restarts += 1;
  // A server that cannot stay up for a minute is a broken container, not a
  // transient hiccup: let Docker recreate it instead of looping here forever.
  if (restarts > 5) {
    log('server keeps failing right after start; exiting for container restart');
    process.exit(1);
  }
  await sleep(1000);
  if (!stopping) start();
}

// 0 = healthy, 1 = socket dead, 2 = timeout, 3 = answering but not ready
async function probe() {
  try {
    const response = await fetch(`http://127.0.0.1:${port}/api/game?bootstrap=1`, {
      signal: AbortSignal.timeout(probeTimeout),
      headers: {accept: 'application/json'},
    });
    if (!response.ok) return 3;
    const body = await response.json().catch(() => null);
    return body?.ready === true ? 0 : 3;
  } catch (error) {
    const code = error?.cause?.code || error?.code || error?.name || '';
    return /ECONNREFUSED|ECONNRESET|EPIPE/.test(String(code)) ? 1 : 2;
  }
}

function workerdRssMb() {
  let pids = [];
  try {
    pids = fs.readdirSync('/proc').filter(name => /^\d+$/.test(name));
  } catch {
    return 0;
  }
  let total = 0;
  for (const pid of pids) {
    try {
      const cmd = fs.readFileSync(`/proc/${pid}/cmdline`, 'utf8');
      if (!cmd.includes('workerd')) continue;
      const rss = /VmRSS:\s+(\d+)/.exec(fs.readFileSync(`/proc/${pid}/status`, 'utf8'))?.[1];
      if (rss) total += Number(rss);
    } catch {}
  }
  return Math.round(total / 1024);
}

function diagnostics() {
  let pids = [];
  try {
    pids = fs.readdirSync('/proc').filter(name => /^\d+$/.test(name));
  } catch {
    return;
  }
  for (const pid of pids) {
    try {
      const status = fs.readFileSync(`/proc/${pid}/status`, 'utf8');
      const rss = /VmRSS:\s+(\d+)/.exec(status)?.[1];
      const cmd = fs.readFileSync(`/proc/${pid}/cmdline`, 'utf8').replaceAll('\0', ' ').trim().slice(0, 70);
      if (rss && Number(rss) > 20000) log(`  pid=${pid} rss=${Math.round(Number(rss) / 1024)}MB ${cmd}`);
    } catch {}
  }
}

function stopChild(signal) {
  if (!child) return;
  try {
    process.kill(-child.pid, signal);
  } catch {
    try {
      child.kill(signal);
    } catch {}
  }
}

async function recycle(reason) {
  log(`${reason}; restarting server`);
  diagnostics();
  killing = true;
  const dead = child;
  stopChild('SIGTERM');
  await new Promise(resolve => {
    const timer = setTimeout(resolve, 3000);
    dead?.once('exit', () => {
      clearTimeout(timer);
      resolve();
    });
  });
  stopChild('SIGKILL');
  child = null;
  killing = false;
  await restart();
}

async function watch() {
  let fails = 0;
  for (;;) {
    await sleep(interval);
    if (stopping) return;
    if (!child) {
      fails = 0;
      continue;
    }
    if (Date.now() - lastStart < grace) continue;
    const rss = workerdRssMb();
    if (rss > memoryLimitMb) {
      await recycle(`workerd rss=${rss}MB above limit ${memoryLimitMb}MB`);
      fails = 0;
      continue;
    }
    const code = await probe();
    if (code === 0) {
      if (fails > 0) log('probe recovered');
      fails = 0;
      continue;
    }
    fails += 1;
    log(`probe=${code} fail ${fails}/${maxFails}`);
    if (fails < maxFails) continue;
    await recycle(`no healthy answer on port ${port} for ${Math.round((interval * maxFails) / 1000)}s`);
    fails = 0;
  }
}

function shutdown(signal) {
  if (stopping) return;
  stopping = true;
  log(`received ${signal}, stopping server`);
  const exit = () => process.exit(0);
  const timer = setTimeout(() => {
    stopChild('SIGKILL');
    exit();
  }, 8000);
  if (child) child.once('exit', () => {
    clearTimeout(timer);
    exit();
  });
  else exit();
  stopChild('SIGTERM');
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));

fs.mkdirSync(state, {recursive: true});
start();
void watch();

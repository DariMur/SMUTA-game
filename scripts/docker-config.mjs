import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

export function dockerConfig(built, root, publicOrigin = '') {
  let origin = '';
  if (publicOrigin) {
    const url = new URL(publicOrigin);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.pathname !== '/' || url.search || url.hash) {
      throw new Error('PUBLIC_ORIGIN must be an http(s) origin without a path, credentials or query');
    }
    origin = url.origin;
  }
  if (!built.d1_databases?.some(db => db.binding === 'DB')) throw new Error('Build is missing the DB binding');
  return {
    ...built,
    name: 'smuta-docker',
    main: path.join(root, 'dist/server/docker-entry.js'),
    assets: {...built.assets, directory: path.join(root, 'dist/client')},
    dev: {...built.dev, ip: '0.0.0.0', local_protocol: 'http'},
    vars: {...built.vars, PUBLIC_ORIGIN: origin},
    d1_databases: built.d1_databases.map(db => ({...db, migrations_dir: path.join(root, 'drizzle'), remote: false})),
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const root = process.cwd();
  const port = Number(process.env.PORT || 3000);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('PORT must be 1–65535');
  const built = JSON.parse(fs.readFileSync('dist/server/wrangler.json', 'utf8'));
  const config = dockerConfig(built, root, process.env.PUBLIC_ORIGIN || '');
  fs.copyFileSync('docker/worker-entry.js', 'dist/server/docker-entry.js');
  fs.writeFileSync('dist/server/wrangler.docker.json', JSON.stringify(config, null, 2) + '\n');
  console.log('Standalone configuration ready: local DB, persistent data, no remote bindings.');
}

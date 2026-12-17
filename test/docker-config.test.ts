import {test} from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import {dockerConfig} from '../scripts/docker-config.mjs';

test('standalone config uses local DB and an explicit migration directory', () => {
  const root = path.resolve('example');
  const built = {main:'index.js', assets:{directory:'../client'}, d1_databases:[{binding:'DB', database_id:'local'}]};
  const result = dockerConfig(built, root);
  assert.equal(result.d1_databases[0].remote, false);
  assert.equal(result.d1_databases[0].migrations_dir, path.join(root, 'drizzle'));
  assert.equal(result.vars.PUBLIC_ORIGIN, '');
  assert.equal(result.main, path.join(root, 'dist/server/docker-entry.js'));
  assert.equal(built.main, 'index.js');
});

test('HTTPS proxy origin is explicit and cannot include paths or credentials', () => {
  const built = {d1_databases:[{binding:'DB'}]};
  assert.equal(dockerConfig(built, '/app', 'https://game.example.org/').vars.PUBLIC_ORIGIN, 'https://game.example.org');
  for (const bad of ['https://user:pass@example.org', 'https://example.org/play', 'https://example.org/?x=1', 'file:///tmp']) {
    assert.throws(() => dockerConfig(built, '/app', bad));
  }
  assert.throws(() => dockerConfig({}, '/app'));
});

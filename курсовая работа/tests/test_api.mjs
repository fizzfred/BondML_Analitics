// Проверка PHP API и раздачи сайта через `php -S`. Пропускается, если PHP не установлен.
import { strict as assert } from 'node:assert';
import { spawn, spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const hasPhp = spawnSync('php', ['-v']).status === 0;
const publicDir = fileURLToPath(new URL('../public', import.meta.url));
const serviceDir = fileURLToPath(new URL('../services/catalog', import.meta.url));
const hasReport = existsSync(join(publicDir, 'docs', 'report.html'));
const servers = [];

async function serve(root, port) {
  const proc = spawn('php', ['-S', `127.0.0.1:${port}`, '-t', root], { stdio: 'ignore' });
  servers.push(proc);
  for (let i = 0; i < 50; i++) {
    try { await fetch(`http://127.0.0.1:${port}/`); return `http://127.0.0.1:${port}`; } catch { await new Promise((r) => setTimeout(r, 100)); }
  }
  throw new Error('php -S не запустился');
}

let base;
before(async () => { if (hasPhp) base = await serve(publicDir, 8765); });
after(() => servers.forEach((s) => s.kill()));

test('GET /api/bonds.php: 200, JSON, список облигаций', { skip: !hasPhp && 'PHP не установлен' }, async () => {
  const r = await fetch(`${base}/api/bonds.php`);
  assert.equal(r.status, 200);
  assert.match(r.headers.get('content-type'), /application\/json/);
  const data = await r.json();
  assert.ok(Array.isArray(data.bonds) && data.bonds.length > 0);
});

test('POST /api/bonds.php: 405', { skip: !hasPhp && 'PHP не установлен' }, async () => {
  const r = await fetch(`${base}/api/bonds.php`, { method: 'POST' });
  assert.equal(r.status, 405);
});

test('страница и ресурсы отдаются сервером', { skip: !hasPhp && 'PHP не установлен' }, async () => {
  for (const p of ['/', '/css/style.css', '/js/app.js', '/js/data.js', '/js/charts.js', '/js/predict.js',
    '/js/presentation/catalog.js', '/js/application/bondAnalysis.js', '/js/infrastructure/artifacts.js',
    '/data/model.json', '/data/metrics.json', '/data/test_predictions.csv', '/charts/01_actual_vs_predicted.png']) {
    const r = await fetch(base + p);
    assert.equal(r.status, 200, p);
  }
});

test('HTML-отчёт отдается при наличии сборки', { skip: !hasPhp || !hasReport }, async () => {
  const r = await fetch(`${base}/docs/report.html`);
  assert.equal(r.status, 200);
});

test('нет файла → 404, повреждён → 500 (JSON-ошибка)', { skip: !hasPhp && 'PHP не установлен' }, async () => {
  const tmp = mkdtempSync(join(tmpdir(), 'bondml-'));
  const root = join(tmp, 'public');
  cpSync(serviceDir, join(tmp, 'services', 'catalog'), { recursive: true });
  cpSync(join(publicDir, 'api'), join(root, 'api'), { recursive: true });
  const url = await serve(root, 8766);
  let r = await fetch(`${url}/api/bonds.php`);
  assert.equal(r.status, 404);
  assert.ok((await r.json()).error);
  cpSync(join(publicDir, 'data'), join(root, 'data'), { recursive: true });
  writeFileSync(join(root, 'data', 'bonds.json'), '{broken');
  r = await fetch(`${url}/api/bonds.php`);
  assert.equal(r.status, 500);
  assert.ok((await r.json()).error);
  rmSync(tmp, { recursive: true, force: true });
});

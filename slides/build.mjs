import { cpSync, mkdirSync, watchFile } from 'node:fs';
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { browserPath } from './browser.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const mode = process.argv[2] || 'html';
if (!['prepare', 'html', 'pdf', 'publish', 'dev'].includes(mode)) throw new Error(`Mode inconnu : ${mode}`);
const marp = `${root}node_modules/.bin/marp`;
const source = 'slides/index.rendered.md';
const env = { ...process.env, BROWSER_PATH: browserPath() };
function run(command, args) {
  const result = spawnSync(command, args, { cwd: root, env, stdio: 'inherit' });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${command} a échoué (${result.status ?? result.signal}).`);
}
function prepare() {
  run(process.env.PYTHON || 'python3', ['slides/render_mermaid.py']);
}
function html() {
  run(marp, [source, '--html', '-o', 'dist/slides/index.html']);
  cpSync(`${root}slides/assets`, `${root}dist/slides/assets`, { recursive: true });
}
function pdf() {
  run(marp, [source, '--html', '--pdf', '--browser', 'chrome', '--browser-path', env.BROWSER_PATH,
             '--allow-local-files', '-o', 'dist/slides/presentation.pdf']);
}
prepare();
if (mode === 'dev') {
  const server = spawn(marp, ['--server', '--html', 'slides'], { cwd: root, env, stdio: 'inherit' });
  console.log('Présentation : http://localhost:8080/index.rendered.md');
  // Regénérer les SVG après chaque modification de la source ou du thème Mermaid.
  for (const file of ['slides/index.md', 'slides/mermaid.json']) {
    watchFile(`${root}${file}`, { interval: 500 }, () => {
      try { prepare(); } catch (error) { console.error(error.message); }
    });
  }
  server.on('exit', code => process.exit(code ?? 1));
  for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => server.kill(signal));
} else if (mode !== 'prepare') {
  mkdirSync(`${root}dist/slides`, { recursive: true });
  if (mode !== 'pdf') html();
  if (mode !== 'html') pdf();
  if (mode === 'publish') cpSync(`${root}dist/slides`, `${root}site/slides`, { recursive: true });
}

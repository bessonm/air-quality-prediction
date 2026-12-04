// Un même navigateur épinglé pour Mermaid et les exports Marp, en local et en CI.
import { Browser, computeExecutablePath, install } from '@puppeteer/browsers';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const options = {
  browser: Browser.CHROME,
  buildId: '148.0.7778.97',
  cacheDir: fileURLToPath(new URL('../node_modules/.cache/slides-browser', import.meta.url)),
};

export function browserPath() {
  const executable = process.env.BROWSER_PATH || computeExecutablePath(options);
  if (!existsSync(executable)) throw new Error('Navigateur absent : lancer npm run slides:browser.');
  return executable;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  if (process.argv.includes('--install')) await install(options);
  console.log(browserPath());
}

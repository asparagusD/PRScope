// jsdom does not cascade custom properties from a stylesheet into getComputedStyle, but it does
// read inline ones. This sets every motion token from tokens.css on the document element, so
// the motion tests run on the real durations and curves. Test support only.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

// Vitest turns a `?raw` CSS import into '' and import.meta.url is not a file URL under jsdom,
// so read from the workspace root, where Vitest runs.
const tokensCss = readFileSync(join(process.cwd(), 'src/styles/tokens.css'), 'utf8');

export function loadMotionTokens(): () => void {
  const root = document.documentElement;
  const start = tokensCss.indexOf(':root {');
  const rootBlock = tokensCss.slice(start, tokensCss.indexOf('}', start));
  const names: string[] = [];
  for (const m of rootBlock.matchAll(/(--(?:duration|ease|press)-[a-z0-9-]+)\s*:\s*([^;]+);/g)) {
    root.style.setProperty(m[1] as string, (m[2] as string).trim());
    names.push(m[1] as string);
  }
  return () => names.forEach((name) => root.style.removeProperty(name));
}

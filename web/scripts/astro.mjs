// Runs the Astro CLI on web/site with telemetry off, on every OS (npm scripts cannot set an
// environment variable portably). Usage: node scripts/astro.mjs <dev|build|check|preview> [args]
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const bin = fileURLToPath(new URL('../node_modules/astro/bin/astro.mjs', import.meta.url));
const root = fileURLToPath(new URL('../site', import.meta.url));
const result = spawnSync(process.execPath, [bin, ...process.argv.slice(2), '--root', root], {
  stdio: 'inherit',
  env: { ...process.env, ASTRO_TELEMETRY_DISABLED: '1' },
});
process.exit(result.status ?? 1);

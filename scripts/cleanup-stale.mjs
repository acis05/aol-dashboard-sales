import { rmSync } from 'node:fs';
import { resolve } from 'node:path';

const stale = [
  'app/api/accounts',
  'app/api/dashboard',
  'app/api/diagnostics/accounts',
  'app/api/diagnostics/journals',
  'app/api/diagnostics/journal-detail',
  'app/api/diagnostics/journal-mapped',
  'lib/analytics.ts',
  'lib/types.ts',
  'tsconfig.tsbuildinfo'
];

for (const rel of stale) {
  const p = resolve(process.cwd(), rel);
  rmSync(p, { recursive: true, force: true });
}
console.log('Sales-only cleanup complete.');

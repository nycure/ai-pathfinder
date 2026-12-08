import { spawn, spawnSync } from 'node:child_process';
import path from 'node:path';
import { createMockServer } from './mock-server.mjs';

const MOCK_PORT = 54321;
const NEXT_PORT = 3100;

const mockServer = createMockServer();
mockServer.keepAliveTimeout = 50;

mockServer.listen(MOCK_PORT, '127.0.0.1', () => {
  console.log(`[E2E Mock Auth/API] listening on http://127.0.0.1:${MOCK_PORT}`);

  const nextBin = path.resolve(import.meta.dirname, '..', 'node_modules', 'next', 'dist', 'bin', 'next');
  const nextProc = spawn(process.execPath, [nextBin, 'dev', '-H', '127.0.0.1', '-p', String(NEXT_PORT)], {
    cwd: path.resolve(import.meta.dirname, '..'),
    stdio: 'inherit',
    env: {
      ...process.env,
      NO_PROXY: '127.0.0.1,localhost',
      no_proxy: '127.0.0.1,localhost',
      NEXT_PUBLIC_SUPABASE_URL: `http://127.0.0.1:${MOCK_PORT}`,
      NEXT_PUBLIC_SUPABASE_ANON_KEY: 'e2e-mock-anon-key',
      NEXT_PUBLIC_API_URL: `http://127.0.0.1:${MOCK_PORT}/api`,
    },
  });

  let shuttingDown = false;
  const shutdown = () => {
    if (shuttingDown) return;
    shuttingDown = true;
    try {
      mockServer.closeAllConnections?.();
      mockServer.close();
    } catch {}
    if (nextProc.pid) {
      if (process.platform === 'win32') {
        spawnSync('taskkill', ['/pid', String(nextProc.pid), '/T', '/F'], { stdio: 'ignore' });
      } else {
        nextProc.kill('SIGTERM');
      }
    }
    process.exit(0);
  };

  process.stdin.resume();
  process.stdin.on('end', shutdown);
  process.stdin.on('close', shutdown);
  process.on('SIGINT', shutdown);
  process.on('SIGTERM', shutdown);
  process.on('SIGBREAK', shutdown);
  nextProc.on('exit', (code) => {
    mockServer.closeAllConnections?.();
    mockServer.close();
    process.exit(code ?? 0);
  });
});

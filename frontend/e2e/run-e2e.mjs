import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { createMockServer } from './mock-server.mjs';

const MOCK_PORT = 54321;
const NEXT_PORT = 3100;
const FRONTEND_DIR = path.resolve(import.meta.dirname, '..');

function waitForServer(url, timeoutMs = 60000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const attempt = () => {
      const req = http.get(url, (res) => {
        res.resume();
        resolve();
      });
      req.on('error', () => {
        if (Date.now() > deadline) {
          reject(new Error(`Timed out waiting for ${url}`));
          return;
        }
        setTimeout(attempt, 400);
      });
      req.setTimeout(2000, () => req.destroy());
    };
    attempt();
  });
}

async function main() {
  const captureFig5 = process.argv.includes('--capture-fig5');
  const mockServer = createMockServer();
  mockServer.keepAliveTimeout = 50;

  await new Promise((resolve) => mockServer.listen(MOCK_PORT, '127.0.0.1', resolve));
  console.log(`[E2E] Mock auth/API listening on http://127.0.0.1:${MOCK_PORT}`);

  const nextBin = path.join(FRONTEND_DIR, 'node_modules', 'next', 'dist', 'bin', 'next');
  const nextProc = spawn(process.execPath, [nextBin, 'dev', '-H', '127.0.0.1', '-p', String(NEXT_PORT)], {
    cwd: FRONTEND_DIR,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: {
      ...process.env,
      NO_PROXY: '127.0.0.1,localhost',
      no_proxy: '127.0.0.1,localhost',
      NEXT_PUBLIC_SUPABASE_URL: `http://127.0.0.1:${MOCK_PORT}`,
      NEXT_PUBLIC_SUPABASE_ANON_KEY: 'e2e-mock-anon-key',
      NEXT_PUBLIC_API_URL: `http://127.0.0.1:${MOCK_PORT}/api`,
    },
  });

  nextProc.stderr.on('data', (chunk) => process.stderr.write(chunk));

  const cleanup = () => {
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
  };

  try {
    await waitForServer(`http://127.0.0.1:${NEXT_PORT}/login`, 60000);
    console.log(`[E2E] Next.js dev server ready on http://127.0.0.1:${NEXT_PORT}`);

    const pwCli = path.join(FRONTEND_DIR, 'node_modules', '@playwright', 'test', 'cli.js');
    const pwArgs = [pwCli, 'test'];
    if (captureFig5) {
      pwArgs.push('--grep', 'renders 3-column workspace');
    }

    const exitCode = await new Promise((resolve) => {
      const pwProc = spawn(process.execPath, pwArgs, {
        cwd: FRONTEND_DIR,
        stdio: 'inherit',
        env: {
          ...process.env,
          E2E_EXTERNAL_SERVER: '1',
          NO_PROXY: '127.0.0.1,localhost',
          no_proxy: '127.0.0.1,localhost',
          ...(captureFig5
            ? {
                CAPTURE_UI_FIG5_2_PATH: path.resolve(
                  FRONTEND_DIR,
                  '..',
                  'project_academic',
                  'images',
                  'fig5_2_ui_workspace_canvas.png',
                ),
              }
            : {}),
        },
      });
      pwProc.on('exit', (code) => resolve(code ?? 1));
    });

    if (captureFig5 && exitCode === 0) {
      const masterImg = path.resolve(
        FRONTEND_DIR,
        '..',
        'project_academic',
        'images',
        'fig5_2_ui_workspace_canvas.png',
      );
      const reportImg = path.resolve(
        FRONTEND_DIR,
        '..',
        'project_academic',
        'project_reports',
        'images',
        'fig5_2_ui_workspace_canvas.png',
      );
      if (fs.existsSync(masterImg)) {
        fs.mkdirSync(path.dirname(reportImg), { recursive: true });
        fs.copyFileSync(masterImg, reportImg);
      }
    }

    cleanup();
    process.exit(exitCode);
  } catch (err) {
    console.error('[E2E] Runner error:', err);
    cleanup();
    process.exit(1);
  }
}

main();

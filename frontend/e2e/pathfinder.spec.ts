import path from 'node:path';
import { test, expect } from '@playwright/test';
import { SAMPLE_ROADMAP_PAYLOAD } from './mock-server.mjs';

test.describe('AI Pathfinder E2E', () => {
  test('redirects unauthenticated root requests to login page', async ({ page }) => {
    await page.context().clearCookies();
    await page.goto('/');

    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole('heading', { name: 'Welcome Back' })).toBeVisible();
    await expect(page.locator('input[type="email"]')).toBeVisible();
    await expect(page.locator('input[type="password"]')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Sign In' })).toBeVisible();
  });

  test('renders public vanity portfolio route cleanly', async ({ page }) => {
    await page.goto('/nitin_dev');

    await expect(page.getByText('Public Learner Portfolio: @nitin_dev')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Path to Applied AI Engineer' })).toBeVisible();
    await expect(page.locator('.react-flow__node')).toHaveCount(5);
  });

  test('signs in, shows loading state on goal submission, and renders 3-column workspace and DAG canvas', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 860 });

    // Authenticate via /login against the local test auth stub
    await page.goto('/login');
    await page.locator('input[type="email"]').fill('nitin@galgotias.edu');
    await page.locator('input[type="password"]').fill('test-password-123');
    await page.getByRole('button', { name: 'Sign In' }).click();

    await expect(page).toHaveURL('http://127.0.0.1:3100/');
    await expect(page.getByRole('heading', { name: 'AI Pathfinder' })).toBeVisible();
    await expect(page.getByText('What do you want to master?')).toBeVisible();

    const goalInput = page.locator(
      'input[placeholder*="E.g., I want to become a full-stack AI engineer"]',
    );
    await expect(goalInput).toBeVisible();

    // Delay roadmap generation slightly to verify loading state before rendering workspace
    await page.route('**/api/generate-roadmap', async (route) => {
      await new Promise((r) => setTimeout(r, 700));
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(SAMPLE_ROADMAP_PAYLOAD),
      });
    });

    await goalInput.fill('I know basic Python and want to become an Applied AI Engineer');
    await page.locator('button[type="submit"]').click();

    await expect(page.getByText('Loading your workspace...')).toBeVisible();

    // Verify 3-column workspace transition (AppSidebar + MilestoneFeed + MilestoneStudioPane)
    await expect(page.getByRole('button', { name: 'Visual Graph' })).toBeVisible({ timeout: 15000 });
    await expect(page.getByText('Milestone Studio')).toBeVisible();
    await expect(page.getByText('Transformers & Semantic RAG Pipelines').first()).toBeVisible();

    // Switch to Visual Graph to verify React Flow DAG canvas renders alongside Studio Pane
    await page.getByRole('button', { name: 'Visual Graph' }).click();
    await expect(page.locator('.react-flow__node')).toHaveCount(5);

    if (process.env.CAPTURE_UI_FIG5_2_PATH) {
      const fitBtn = page.getByRole('button', { name: 'Fit View' });
      if (await fitBtn.isVisible()) {
        await fitBtn.click();
      }
      await page.addStyleTag({
        content:
          '[data-nextjs-dialog-overlay], [data-nextjs-toast], nextjs-portal { display: none !important; }',
      });
      await page.waitForTimeout(500);
      await page.screenshot({
        path: path.resolve(process.env.CAPTURE_UI_FIG5_2_PATH),
        type: 'png',
      });
    }
  });
});

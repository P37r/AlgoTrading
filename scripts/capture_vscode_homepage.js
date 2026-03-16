const { chromium } = require('playwright');

async function dismissCookieBanner(page) {
  const candidates = [
    page.getByRole('button', { name: /decline/i }),
    page.getByRole('button', { name: /reject/i }),
    page.getByRole('button', { name: /necessary only/i }),
    page.getByRole('button', { name: /accept only necessary/i }),
    page.getByRole('button', { name: /close/i }),
  ];

  for (const locator of candidates) {
    try {
      if (await locator.first().isVisible({ timeout: 3000 })) {
        await locator.first().click();
        return true;
      }
    } catch {
      // Try the next likely cookie-dismiss control.
    }
  }

  return false;
}

async function main() {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 2200 } });

  await page.goto('https://code.visualstudio.com/', {
    waitUntil: 'domcontentloaded',
    timeout: 60000,
  });

  await dismissCookieBanner(page);
  await page.screenshot({
    path: 'artifacts/code-visualstudio-homepage.png',
    fullPage: true,
  });

  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});

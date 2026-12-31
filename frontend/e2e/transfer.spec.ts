import { test, expect } from '@playwright/test';
import { mkdirSync } from 'node:fs';

const out = 'test-results/delivery';
test('inspect whole-document exceptions, approve a diff, reload history and download all three files', async ({
  page,
}) => {
  mkdirSync(out, { recursive: true });
  await page.goto('/');
  const shot = async (name: string) => {
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: out + '/' + name + '.png', fullPage: true });
  };
  await shot('start');
  await page.getByText('Try 60-row demo').click();
  await expect(page.getByText('60 of 60 rows')).toBeVisible();
  await expect(page.getByText('Expected unit SET')).toBeVisible();
  await expect(page.locator('aside')).toContainText('PG · row 5');
  await shot('desktop');
  await page.locator('tbody').getByRole('button', { name: 'Inspect row 5', exact: true }).click();
  await expect(page.locator('aside')).toContainText('This row passed');
  await page.locator('aside').getByText('Inspect row 6').click();
  await expect(page.locator('aside')).toContainText('UOM_MISMATCH');
  await page.getByRole('button', { name: 'Check', exact: true }).click();
  await expect(page.locator('aside')).toContainText('AMBIGUOUS_DATE');
  await page.getByRole('button', { name: 'All rows' }).click();
  await page.getByLabel('Search rows').fill('ST-2404');
  await expect(page.locator('tbody tr')).toHaveCount(3);
  await page.locator('tbody').getByRole('button', { name: 'Inspect row 12' }).click();
  await shot('atomic');
  await page.getByLabel('Search rows').fill('');
  await page.getByText('Exports', { exact: true }).click();
  await expect(page.locator('a[aria-disabled=true]')).toHaveCount(2);
  await page.getByRole('button', { name: 'Review changes' }).click();
  await expect(page.locator('.pair')).toHaveCount(8);
  await expect(page.locator('dialog')).toContainText('⟨ZW⟩017·');
  await expect(page.locator('button[type="submit"]')).toBeDisabled();
  await page.getByLabel('Reviewer name').fill('Demo reviewer');
  await shot('changes');
  await page.getByText('Confirm 8 changes').click();
  await expect(page.getByText('Change history')).toBeVisible();
  await page.reload();
  await page.getByText('Change history').click();
  await expect(page.locator('dialog')).toContainText('Confirmed by Demo reviewer');
  await page.getByLabel('Close').click();
  await page.getByText('Exports', { exact: true }).click();
  await shot('exports');
  for (const name of ['clean_ready.xlsx', 'rejected_rows.xlsx', 'clean_ready_utf8bom.csv']) {
    const wait = page.waitForEvent('download');
    await page.getByText(name, { exact: true }).click();
    const file = await wait;
    expect(file.suggestedFilename()).toEqual(name);
    await file.saveAs(out + '/' + name);
  }
  await page.getByLabel('Close').click();
  for (const width of [820, 390, 320]) {
    await page.setViewportSize({ width, height: 860 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    if (width === 390) {
      await expect(page.locator('#row-5 .linked-tag')).toBeVisible();
      await shot('mobile');
    }
  }
});
test('upload a transfer and item master, fail invalid headers, retry and trace source rows', async ({
  page,
}) => {
  await page.goto('/');
  await page.getByText('Open files').click();
  await page.getByLabel('Stock transfers', { exact: true }).setInputFiles('../demo-data/items.csv');
  await page.getByLabel('Item master', { exact: true }).setInputFiles('../demo-data/items.csv');
  await page.getByText('Validate files').click();
  await expect(page.getByRole('alert')).toContainText('Expected unique columns');
  await page.getByLabel('Stock transfers', { exact: true }).setInputFiles('../demo-data/stock-transfers.csv');
  await page.getByText('Validate files').click();
  await expect(page.getByText('60 of 60 rows')).toBeVisible();
  await page.getByLabel('Search rows').fill('ORPHAN_CONTINUATION');
  await expect(page.locator('tbody tr')).toHaveCount(2);
  await expect(page.locator('aside')).toContainText('Unassigned');
});

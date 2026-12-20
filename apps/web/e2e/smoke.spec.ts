import { expect, test } from '@playwright/test'

/**
 * Critical smoke: shell routes render. Requires `npm run dev` (or preview)
 * and optionally a live API. Skips timeline content assertions when API is down.
 */
test('three primary screens are reachable', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Evidence Timeline' })).toBeVisible()

  await page.getByRole('link', { name: 'Decision Inspector' }).click()
  await expect(page.getByRole('heading', { name: 'Decision Inspector' })).toBeVisible()

  await page.getByRole('link', { name: 'Impact Inbox' }).click()
  await expect(page.getByRole('heading', { name: 'Impact Inbox' })).toBeVisible()
})

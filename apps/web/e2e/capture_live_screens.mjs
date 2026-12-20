/**
 * Capture genuine UI screenshots against a running Vite server + live API.
 * Usage: node e2e/capture_live_screens.mjs
 */
import { chromium } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

const BASE = process.env.PLAYWRIGHT_BASE_URL ?? 'http://127.0.0.1:5173'
const DECISION_ID =
  process.env.DEMO_DECISION_ID ?? '72c1f84e-39fe-4be6-a69c-0ef8bdc4e91d'
const OUT = path.resolve('../../docs/assets/ui')

fs.mkdirSync(OUT, { recursive: true })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })

await page.goto(BASE + '/')
await page.getByRole('heading', { name: 'Evidence Timeline' }).waitFor()
await page.getByPlaceholder('supplier:…').fill('supplier:ui-demo')
await page.getByRole('button', { name: 'Apply filters' }).click()
await page.getByText('impact_case_creation').first().waitFor({ timeout: 15000 })
await page.screenshot({
  path: path.join(OUT, '01_evidence_timeline.png'),
  fullPage: true,
})

await page.goto(`${BASE}/decisions/${DECISION_ID}`)
await page.getByRole('heading', { name: 'Decision Inspector' }).waitFor()
await page.getByText('Snapshot integrity hash').waitFor({ timeout: 15000 })
await page.screenshot({
  path: path.join(OUT, '02_decision_inspector.png'),
  fullPage: true,
})

await page.getByRole('button', { name: 'Historical reconstruction' }).click()
await page.getByText('Reconstructed context').waitFor({ timeout: 15000 })
await page.screenshot({
  path: path.join(OUT, '03_decision_reconstruction.png'),
  fullPage: true,
})

await page.getByRole('button', { name: 'Deterministic replay' }).click()
await page.getByText('Replay result').waitFor({ timeout: 15000 })
await page.screenshot({
  path: path.join(OUT, '04_decision_replay.png'),
  fullPage: true,
})

await page.goto(BASE + '/impact')
await page.getByRole('heading', { name: 'Impact Inbox' }).waitFor()
await page.getByRole('button', { name: 'Request reassessment' }).waitFor({
  timeout: 15000,
})
await page.screenshot({
  path: path.join(OUT, '05_impact_inbox.png'),
  fullPage: true,
})

await browser.close()
console.log('Wrote screenshots to', OUT)

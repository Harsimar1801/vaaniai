import { expect, test } from '@playwright/test'

test('ending a preview deletes the session and another call starts fresh', async ({ page, request }) => {
  test.skip(!process.env.PLAYWRIGHT_BASE_URL, 'Requires the Compose API and Redis')
  await page.goto('/')
  const created = () => page.waitForResponse(response =>
    response.url().endsWith('/api/v1/sessions') && response.status() === 201)
  const first = created()
  await page.getByRole('link', { name: 'Try preview' }).click()
  const original = (await (await first).json()).session_id
  const url = '/api/v1/sessions/' + original
  expect((await request.get(url)).status()).toBe(200)
  await page.getByRole('button', { name: 'End call' }).click()
  await expect(page.getByRole('button', { name: 'Start another preview' })).toBeVisible()
  expect((await request.get(url)).status()).toBe(404)
  const next = created()
  await page.getByRole('button', { name: 'Start another preview' }).click()
  const fresh = await (await next).json()
  expect(fresh.session_id).not.toBe(original)
  expect(fresh.transcript).toEqual([])
  await page.getByRole('button', { name: 'End call' }).click()
  await expect(page.getByRole('button', { name: 'Start another preview' })).toBeVisible()
})

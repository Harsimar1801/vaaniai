import { expect, test } from '@playwright/test'

test('text chat streams, stops, retries and carries successful context', async ({ page }) => {
  let calls = 0
  await page.route('**/api/v1/sessions', route => route.fulfill({
    status: 201, json: { session_id: 'a3a49bdb-740b-4ad5-9141-bac725128010' },
  }))
  await page.route('**/api/v1/chat', async route => {
    const request = route.request().postDataJSON()
    const ids = { request_id: request.request_id, generation_id: request.generation_id }
    calls++
    if (calls === 1) return
    if (calls === 3) expect(request.messages.map((message: { role: string }) => message.role)).toEqual(['user'])
    await route.fulfill({
      contentType: 'application/x-ndjson',
      body: [
        { type: 'delta', text: 'வணக்கம்' },
        { type: 'delta', text: '!' },
        { type: 'done' },
      ].map(event => JSON.stringify({ ...event, ...ids })).join('\n') + '\n',
    })
  })
  await page.goto('/')
  await page.getByRole('link', { name: 'Text chat' }).click()
  await page.getByLabel('Chat language').selectOption('ta-IN')
  await page.getByLabel('Your message').fill('Say hello')
  await page.getByRole('button', { name: 'Send' }).click()
  await expect.poll(() => calls).toBe(1)
  await expect(page.getByText('Vaani is responding…')).toBeVisible()
  await page.getByRole('button', { name: 'Stop generation' }).click()
  await expect(page.getByText('Response stopped.')).toBeVisible()
  await page.getByRole('button', { name: 'Retry' }).click()
  await expect(page.getByText('வணக்கம்!')).toBeVisible()
  await page.getByLabel('Your message').fill('What did you say?')
  await page.getByRole('button', { name: 'Send' }).click()
  await expect(page.getByText('வணக்கம்!', { exact: true })).toHaveCount(2)
})

test('text chat displays the reference attached to the corresponding answer', async ({page}) => {
  await page.route('**/api/v1/sessions', route => route.fulfill({
    status:201, json:{session_id:'a3a49bdb-740b-4ad5-9141-bac725128010'},
  }))
  await page.route('**/api/v1/chat', route => {
    const { request_id, generation_id } = route.request().postDataJSON()
    const source = {title:'Weather fixture', url:'https://api.open-meteo.com/v1/forecast',
      snippet:'28 °C', provider:'Open-Meteo', valid_at:'2026-11-29T08:00:00Z',
      retrieved_at:'2026-11-29T08:05:00Z', source_type:'weather_model'}
    return route.fulfill({contentType:'application/x-ndjson',body:[
      {type:'sources',sources:[source]}, {type:'delta',text:'A model estimate of 28 degrees.'}, {type:'done'},
    ].map(event => JSON.stringify({...event, request_id, generation_id})).join('\n')+'\n'})
  })
  await page.goto('/#chat')
  await page.getByLabel('Your message').fill('Current weather?')
  await page.getByRole('button',{name:'Send',exact:true}).click()
  await page.getByText('Sources (1)').click()
  await expect(page.getByRole('link',{name:'Weather fixture · Open-Meteo'})).toHaveAttribute('href','https://api.open-meteo.com/v1/forecast')
})

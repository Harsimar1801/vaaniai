import { expect, test } from '@playwright/test'

test('business cards show source, timestamp and unknown facts and bind references to the displayed list', async ({page}) => {
  const session = 'a3a49bdb-740b-4ad5-9141-bac725128010'
  const snapshot = '91b53bdb-740b-4ad5-9141-bac725128011'
  let searched = false
  await page.route('**/api/v1/sessions', route => route.fulfill({status:201,json:{session_id:session}}))
  await page.route('**/businesses', route => route.fulfill({json:{
    snapshot, status: searched ? 'Mapped options' : null, total:searched ? 1 : 0,
    results:searched ? [{business_id:'fixture:1',name:'Fictional Repair Shop',category:'phone_repair',
      sources:['https://example.org/fictional-record'],retrieved_at:'2026-11-29T08:00:00Z',
      ranking_reasons:['Mapped service category matches'],conflicts:[]}] : [],
  }}))
  await page.route('**/api/v1/chat', route => {
    const {request_id,generation_id,result_snapshot_id} = route.request().postDataJSON()
    if (searched) expect(result_snapshot_id).toBe(snapshot)
    searched = true
    return route.fulfill({contentType:'application/x-ndjson',body:[
      {type:'delta',text:'Fixture reply.'},{type:'done'},
    ].map(e=>JSON.stringify({...e,request_id,generation_id})).join('\n')+'\n'})
  })
  await page.goto('/#chat')
  const send = async (message:string) => {
    await page.getByLabel('Your message').fill(message)
    await page.getByRole('button',{name:'Send',exact:true}).click()
  }
  await send('My phone screen broke')
  const panel = page.getByRole('region',{name:'Nearby businesses'})
  await expect(panel.getByRole('heading',{name:'Fictional Repair Shop'})).toBeVisible()
  await expect(panel.getByText('Unknown',{exact:true})).toBeVisible()
  await expect(panel.getByText(/Availability unknown/)).toBeVisible()
  await expect(panel.locator('time')).toHaveAttribute('datetime','2026-11-29T08:00:00Z')
  await expect(panel.getByRole('link',{name:'example.org 1'})).toHaveAttribute('href','https://example.org/fictional-record')
  await send('The first business')
  await expect(page.getByText('Fixture reply.',{exact:true})).toHaveCount(2)
})

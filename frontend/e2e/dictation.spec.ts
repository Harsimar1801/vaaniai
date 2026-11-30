import {test,expect} from '@playwright/test'

test('external text insertion stays editable until submitted to the current chat', async ({page})=>{
  const turns:{session_id:string;messages:{content:string}[]}[]=[]
  await page.route('**/api/v1/chat',route=>{
    const req=route.request().postDataJSON()
    turns.push(req)
    return route.fulfill({contentType:'application/x-ndjson',body:[
      {type:'delta',text:'Fixture response'},{type:'done'}
    ].map(e=>JSON.stringify({...e,request_id:req.request_id,generation_id:req.generation_id})).join('\n')+'\n'})
  })
  await page.goto('/#chat')
  await page.getByRole('button',{name:'Dictate with Wispr Flow'}).click()
  const editor=page.getByLabel('Your message')
  await expect(editor).toBeFocused()
  for(const phrase of ['चेन्नई में मौसम कैसा है?', 'சென்னையில் இப்போது மழையா?']){
    const before=turns.length
    await editor.focus()
    await page.keyboard.insertText(phrase)
    await editor.press('Enter')
    await expect(editor).toHaveValue(phrase+'\n')
    expect(turns).toHaveLength(before)
    await page.getByRole('button',{name:'Send',exact:true}).click()
    await expect.poll(()=>turns.length).toBe(before+1)
    expect(turns[before].messages.at(-1)?.content).toBe(phrase)
  }
  expect(turns[0].session_id).toBe(turns[1].session_id)
})

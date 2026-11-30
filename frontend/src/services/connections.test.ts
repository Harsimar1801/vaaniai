import {afterEach,expect,it,vi} from 'vitest'
import {clipboard,dialler} from './connections'

afterEach(()=>vi.unstubAllGlobals())
it('hands an international number to the system dialler only',async()=>{
  const assign=vi.fn()
  vi.stubGlobal('window',{location:{assign}})
  await expect(dialler.connect('wrong')).rejects.toThrow()
  expect(assign).not.toHaveBeenCalled()
  await dialler.connect('+12025550123')
  expect(assign).toHaveBeenCalledWith('tel:+12025550123')
})
it('copies a reviewed number and propagates clipboard failure',async()=>{
  const writeText=vi.fn()
  vi.stubGlobal('navigator',{clipboard:{writeText}})
  await clipboard.connect('+12025550123')
  expect(writeText).toHaveBeenCalledWith('+12025550123')
  writeText.mockRejectedValue(new Error('Clipboard denied'))
  await expect(clipboard.connect('+12025550123')).rejects.toThrow('Clipboard denied')
})

import { describe, expect, it } from 'vitest'
import { callDuration, callReducer, startCall } from './call'

describe('preview call', () => {
  it('connects and walks through a preview turn', () => {
    let call = startCall('ta-IN', 1000)
    expect(call.phase).toBe('connecting')
    call = callReducer(call, { type: 'advance', revision: call.revision })
    expect(call.phase).toBe('listening')
    call = callReducer(call, { type: 'submit', text: '  Search nearby  ' })
    expect(call).toMatchObject({ phase: 'processing', language: 'ta-IN', text: 'Search nearby' })
    for (const phase of ['searching', 'speaking', 'listening']) {
      call = callReducer(call, { type: 'advance', revision: call.revision })
      expect(call.phase).toBe(phase)
    }
    expect(call.results).toBe(true)
  })

  it('discards obsolete transitions after a location or language change', () => {
    const searching = callReducer(startCall('en-IN', 0), { type: 'scenario', phase: 'searching' })
    const updated = callReducer(searching, { type: 'location' })
    expect(callReducer(updated, { type: 'advance', revision: searching.revision })).toBe(updated)
    const switched = callReducer(updated, { type: 'language', value: 'hi-IN' })
    expect(switched).toMatchObject({ phase: 'listening', language: 'hi-IN', results: false })
  })

  it('toggles mute, freezes duration and starts cleanly', () => {
    let call = startCall('en-IN', 0)
    call = callReducer(call, { type: 'mute' })
    expect(call.muted).toBe(true)
    call = callReducer(call, { type: 'mute' })
    expect(call.muted).toBe(false)
    call = callReducer(call, { type: 'end', now: 62000 })
    expect(callDuration(call, 100000)).toBe('01:02')
    expect(callReducer(call, { type: 'submit', text: 'stale' })).toBe(call)
    call = callReducer(call, { type: 'start', now: 100000 })
    expect(call).toMatchObject({ phase: 'connecting', startedAt: 100000, results: false, text: '' })
  })
})

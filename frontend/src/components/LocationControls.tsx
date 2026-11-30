import { useEffect, useRef, useState } from 'react'
import { LocateFixed, MapPin } from 'lucide-react'

export function LocationControls({ initialLocality, onChange }: {
  initialLocality: string
  onChange: () => void
}) {
  const [locality, setLocality] = useState(initialLocality)
  const [message, setMessage] = useState(initialLocality ? 'Using your preview preference.' : '')
  const request = useRef(0)
  useEffect(() => () => { request.current++ }, [])

  function locate() {
    const revision = ++request.current
    if (!navigator.geolocation) {
      setMessage('Location permission is unavailable. Enter a locality instead.')
      return
    }
    setMessage('Waiting for browser location permission…')
    navigator.geolocation.getCurrentPosition(() => {
      if (revision !== request.current) return
      setLocality('')
      setMessage('Location permission granted. The preview discards coordinates.')
      onChange()
    }, () => {
      if (revision === request.current) setMessage('Location could not be accessed. Enter a locality instead.')
    }, { enableHighAccuracy: false, timeout: 8000, maximumAge: 0 })
  }

  return <section className="panel call-side" aria-labelledby="location-title">
    <h2 id="location-title"><MapPin size={19} aria-hidden="true" /> Location</h2>
    <p>Try location controls. Preview results use a fixed fictional set.</p>
    <label>Manual location<input placeholder="City or neighborhood" maxLength={80}
      value={locality} onChange={event => {
        request.current++
        setLocality(event.target.value)
        setMessage('')
        onChange()
      }} /></label>
    <label>Search radius<select defaultValue="5" onChange={onChange}>
      {[1, 2, 5, 10, 25].map(radius => <option value={radius} key={radius}>{radius} km</option>)}
    </select></label>
    <button className="secondary" type="button" onClick={locate}>
      <LocateFixed size={17} aria-hidden="true" /> Use my location
    </button>
    <p role="status">{message}</p>
  </section>
}

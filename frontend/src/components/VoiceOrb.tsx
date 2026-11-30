const bars = [14, 24, 42, 26, 60, 84, 48, 72, 96, 62, 100, 62, 96, 72, 48, 84, 60, 26, 42, 24, 14]

export function VoiceOrb({ state = 'idle' }: { state?: string }) {
  return <div className="orb-art" data-phase={state} aria-hidden="true">
    <div className="orb">
      <div className="wave">{bars.map((height, index) =>
        <span key={index} style={{ height: height + '%', animationDelay: index * -75 + 'ms' }} />)}</div>
    </div>
  </div>
}

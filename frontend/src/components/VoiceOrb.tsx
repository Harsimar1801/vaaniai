export function VoiceOrb({ state = 'idle' }: { state?: string }) {
  return <div className="orb-art" data-phase={state} aria-hidden="true">
    <div className="orb-grid" />
    <div className="orb-orbit orbit-one" />
    <div className="orb-orbit orbit-two" />
    <div className="orb">
      <div className="orb-light" />
      <div className="wave">{[13, 23, 38, 19, 52, 77, 39, 63, 91, 49, 68, 30, 44, 21, 12].map((height, index) =>
        <span key={index} style={{ height: height + '%', animationDelay: index * -90 + 'ms' }} />)}</div>
    </div>
  </div>
}

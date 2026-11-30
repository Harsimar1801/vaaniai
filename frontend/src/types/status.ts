export type State = 'connected' | 'unavailable' | 'unknown' | 'checking'
export type Services = Record<'backend' | 'postgres' | 'redis', State>

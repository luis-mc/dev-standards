export type WakeEntry = { line: string; news: string[] }

declare module 'claude-code' {
  interface PluginState {
    'luismc-delivery': { entries: Shaped<WakeEntry[]>; error: string; note: string }
  }
}

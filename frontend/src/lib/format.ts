const numberFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 })

export function formatMiles(miles: number): string {
  return `${numberFormat.format(miles)} mi`
}

export function formatPounds(pounds: number): string {
  return `${new Intl.NumberFormat('en-US').format(Math.round(pounds))} lb`
}

export function formatDuration(minutes: number): string {
  const total = Math.round(minutes)
  const hours = Math.floor(total / 60)
  const mins = total % 60
  if (hours === 0) return `${mins}m`
  return `${hours}h ${String(mins).padStart(2, '0')}m`
}

/** "Wed, Dec 23, 4:31 PM CST" in the viewer's own timezone. */
export function formatDateTime(iso: string, timeZone?: string): string {
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
    timeZone,
  }).format(new Date(iso))
}

export function formatTime(iso: string, timeZone?: string): string {
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    hour: 'numeric',
    minute: '2-digit',
    timeZone,
  }).format(new Date(iso))
}

const pad = (n: number) => String(n).padStart(2, '0')

/** Date → value for <input type="datetime-local"> (local wall time, minute precision). */
export function toLocalInputValue(date: Date): string {
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  )
}

/** <input type="datetime-local"> value (local wall time) → ISO-8601 UTC. */
export function localInputToIso(value: string): string {
  return new Date(value).toISOString()
}

/** The next full hour from `now`, at least 30 minutes away. */
export function defaultDeparture(now: Date = new Date()): Date {
  const next = new Date(now)
  next.setMinutes(0, 0, 0)
  next.setHours(next.getHours() + (now.getMinutes() >= 30 ? 2 : 1))
  return next
}

export function browserTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone
}

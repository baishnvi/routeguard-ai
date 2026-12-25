/**
 * The API sends local times as "2026-12-26T08:00-06:00". The clock reading in that string is
 * already right for its place, so it is shown as is and never moved to the browser's timezone.
 */
export function localTime(iso: string, withDate = true): string {
  const wallClock = new Date(`${iso.slice(0, 16)}Z`);
  return new Intl.DateTimeFormat('en-US', {
    timeZone: 'UTC',
    ...(withDate && { weekday: 'short', month: 'short', day: 'numeric' }),
    hour: 'numeric',
    minute: '2-digit',
  }).format(wallClock);
}

export function timeInZone(utc: string, timeZone: string): string {
  return new Intl.DateTimeFormat('en-US', {
    timeZone,
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZoneName: 'short',
  }).format(new Date(utc));
}

export function zoneAbbreviation(timeZone: string, at: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone, timeZoneName: 'short' });
  return parts.formatToParts(at).find((part) => part.type === 'timeZoneName')?.value ?? timeZone;
}

/** Current wall-clock time in a zone, in the format of a datetime-local input. */
export function wallClockNow(timeZone?: string, addMinutes = 0): string {
  const moment = new Date(Date.now() + addMinutes * 60_000);
  return new Intl.DateTimeFormat('sv-SE', { timeZone, dateStyle: 'short', timeStyle: 'short' })
    .format(moment)
    .replace(' ', 'T');
}

export function duration(seconds: number): string {
  const minutes = Math.round(seconds / 60);
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours} h ${String(minutes % 60).padStart(2, '0')} min` : `${minutes} min`;
}

export const miles = (value: number, digits = 0) =>
  `${value.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })} mi`;

/** Small but non-zero mileage must not read as "0 mi". */
export const riskMiles = (value: number) => miles(value, value > 0 && value < 10 ? 1 : 0);

export const measure = (value: number | null, digits: number, unit: string) =>
  value === null ? 'No data' : `${value.toFixed(digits)} ${unit}`;

/** "Dallas, Texas, United States" -> "Dallas, Texas" */
export const shortLabel = (label: string) => label.split(', ').slice(0, 2).join(', ');

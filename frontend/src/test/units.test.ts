import { afterEach, describe, expect, it, vi } from 'vitest';

import { heatColor } from '../components/map/HeatCanvas';
import { api } from '../services/api';
import { duration, localTime, riskMiles, timeInZone } from '../utils/format';

afterEach(() => vi.unstubAllGlobals());

describe('time formatting', () => {
  it('shows the clock reading of the place, whatever the browser timezone is', () => {
    expect(localTime('2026-12-26T08:05-06:00')).toBe('Sat, Dec 26, 8:05 AM');
    expect(timeInZone('2026-12-26T14:05:00Z', 'America/Denver')).toBe('Sat, Dec 26, 7:05 AM MST');
  });
  it('formats durations and small mileages', () => {
    expect(duration(7260)).toBe('2 h 01 min');
    expect(riskMiles(0)).toBe('0 mi');
    expect(riskMiles(0.4)).toBe('0.4 mi');
  });
});

describe('heat colour', () => {
  it('uses the class colour at the top of a class and a paler one lower down', () => {
    expect(heatColor(4, 1)).toEqual([179, 20, 43]);
    expect(heatColor(4, 0)).toEqual([217, 138, 149]);
  });
  it('never shows a missing forecast as low risk', () => {
    expect(heatColor(null, null)).not.toEqual(heatColor(1, 1));
  });
});

describe('api client', () => {
  it('turns a structured server error into an ApiError', async () => {
    const body = { error: { code: 'no_route', message: 'No route.', fields: {} } };
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status: 422 })));
    await expect(api.health()).rejects.toMatchObject({ code: 'no_route', message: 'No route.' });
  });
  it('explains an unreachable backend', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed')));
    await expect(api.health()).rejects.toMatchObject({ code: 'network' });
  });
});

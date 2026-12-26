import type { CorridorForecast, Health, Place, PlanInput, TripPlan } from '../types/api';

// Built app: same origin, because Django serves both. Vite dev server: the local backend.
const DEFAULT_BASE_URL = import.meta.env.PROD ? '/api' : 'http://127.0.0.1:8000/api';
const BASE_URL = (import.meta.env.VITE_API_BASE_URL || DEFAULT_BASE_URL).replace(/\/$/, '');

export class ApiError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = 20_000): Promise<T> {
  const timeout = AbortSignal.timeout(timeoutMs);
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
  let response: Response;
  try {
    response = await fetch(BASE_URL + path, { ...init, signal });
  } catch (error) {
    if (init.signal?.aborted) throw error;
    if (timeout.aborted) {
      throw new ApiError('The server took too long to answer. Try again.', 'timeout');
    }
    throw new ApiError(
      'Cannot reach the routing server. Check that the backend is running, then try again.',
      'network',
    );
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const error = body?.error;
    throw new ApiError(
      error?.message ?? `The server returned an error (${response.status}).`,
      error?.code ?? 'http',
      error?.fields,
    );
  }
  if (body === null) throw new ApiError('The server sent an unreadable answer.', 'http');
  return body as T;
}

export const api = {
  health: () => request<Health>('/health/', {}, 60_000), // a sleeping free host needs time to wake

  searchPlaces: (query: string, signal: AbortSignal) =>
    request<{ results: Place[] }>(`/geocode/?q=${encodeURIComponent(query)}`, { signal }).then(
      (body) => body.results,
    ),

  planTrip: (input: PlanInput) =>
    request<TripPlan>(
      '/routes/plan/',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(input),
      },
      120_000,
    ),

  forecast: (routeId: string, signal: AbortSignal) =>
    request<CorridorForecast>(`/routes/${routeId}/forecast/`, { signal }),
};

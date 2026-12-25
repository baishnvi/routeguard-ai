import { useCallback, useEffect, useRef, useState } from 'react';

import { api, ApiError } from '../services/api';
import type { CorridorForecast, PlanInput, TripPlan } from '../types/api';

export type ForecastState =
  | { status: 'idle' | 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; byRoute: Record<string, CorridorForecast> };

const asApiError = (error: unknown) =>
  error instanceof ApiError ? error : new ApiError('Something went wrong. Try again.', 'unknown');

/** Plans a trip, then loads the 0-48 h corridor forecast of every route once. */
export function useTripPlan() {
  const [plan, setPlan] = useState<TripPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [forecast, setForecast] = useState<ForecastState>({ status: 'idle' });
  const [forecastAttempt, setForecastAttempt] = useState(0);
  const busy = useRef(false); // state updates too late to stop a double click

  const submit = useCallback(async (input: PlanInput): Promise<TripPlan | null> => {
    if (busy.current) return null;
    busy.current = true;
    setLoading(true);
    setError(null);
    try {
      const result = await api.planTrip(input);
      setPlan(result);
      return result;
    } catch (caught) {
      setError(asApiError(caught));
      return null;
    } finally {
      busy.current = false;
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!plan) return;
    const controller = new AbortController();
    setForecast({ status: 'loading' });
    Promise.all(plan.routes.map((route) => api.forecast(route.id, controller.signal)))
      .then((all) => {
        if (controller.signal.aborted) return;
        const byRoute = Object.fromEntries(all.map((item) => [item.route_id, item]));
        setForecast({ status: 'ready', byRoute });
      })
      .catch((caught) => {
        if (controller.signal.aborted) return;
        setForecast({ status: 'error', message: asApiError(caught).message });
      });
    return () => controller.abort();
  }, [plan, forecastAttempt]);

  const retryForecast = useCallback(() => setForecastAttempt((n) => n + 1), []);
  return { plan, loading, error, forecast, submit, retryForecast };
}

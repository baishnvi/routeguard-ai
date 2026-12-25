import { useEffect, useState } from 'react';

import { api } from '../services/api';
import type { Place } from '../types/api';

const DEBOUNCE_MS = 250;
const MIN_LENGTH = 2;

/** Suggestions for the typed text. A failed search only hides suggestions: text still submits. */
export function usePlaceSearch(query: string, enabled: boolean) {
  const [state, setState] = useState<{ query: string; places: Place[] } | null>(null);
  const text = query.trim();
  const active = enabled && text.length >= MIN_LENGTH;

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      api
        .searchPlaces(text, controller.signal)
        .then((places) => setState({ query: text, places }))
        .catch(() => undefined);
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text, active]);

  return {
    places: active && state ? state.places : [],
    noMatch: active && state?.query === text && state.places.length === 0,
  };
}

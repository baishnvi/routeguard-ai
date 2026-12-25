import type { Interval, Place, PlanInput } from '../types/api';
import { wallClockNow } from './format';

export interface LocationValue {
  text: string;
  place: Place | null; // set when a suggestion was picked; cleared when the text is edited
}

export interface FormValues {
  origin: LocationValue;
  destination: LocationValue;
  departure: string;
  load: string;
  interval: Interval;
}

export type FormErrors = Partial<Record<keyof PlanInput, string>>;

const PAST_GRACE_MINUTES = 60; // same allowance as the backend

export function validate(values: FormValues): FormErrors {
  const errors: FormErrors = {};
  const origin = values.origin.text.trim();
  const destination = values.destination.text.trim();
  if (!origin) errors.origin = 'Enter where the trip starts.';
  if (!destination) errors.destination = 'Enter where the trip ends.';
  else if (origin.toLowerCase() === destination.toLowerCase()) {
    errors.destination = 'Destination must be different from the origin.';
  }

  if (!values.departure) errors.departure_datetime = 'Choose a departure date and time.';
  else if (
    values.origin.place && // "past" can only be judged once the origin's timezone is known
    values.departure < wallClockNow(values.origin.place.timezone, -PAST_GRACE_MINUTES)
  ) {
    errors.departure_datetime = 'Departure is in the past at the origin.';
  }

  const load = Number(values.load);
  if (!values.load.trim()) errors.load_weight_lb = 'Enter the load weight in pounds.';
  else if (!Number.isFinite(load) || load <= 0) {
    errors.load_weight_lb = 'Load weight must be more than 0 lb.';
  }
  return errors;
}

export function toPlanInput(values: FormValues): PlanInput {
  return {
    origin: values.origin.place ?? values.origin.text.trim(),
    destination: values.destination.place ?? values.destination.text.trim(),
    departure_datetime: values.departure,
    load_weight_lb: Number(values.load),
    sampling_interval_miles: values.interval,
  };
}

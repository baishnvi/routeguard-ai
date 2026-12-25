import { useId, useState, type FormEvent } from 'react';

import type { Interval, PlanInput } from '../types/api';
import { wallClockNow, zoneAbbreviation } from '../utils/format';
import { toPlanInput, validate, type FormErrors, type FormValues } from '../utils/validation';
import { Field } from './Field';
import { LocationInput } from './LocationInput';

const INTERVALS: Interval[] = [10, 25, 50];

const initialValues = (): FormValues => ({
  origin: { text: '', place: null },
  destination: { text: '', place: null },
  departure: `${wallClockNow(undefined, 60).slice(0, 13)}:00`,
  load: '',
  interval: 25,
});

interface Props {
  loading: boolean;
  serverErrors: FormErrors;
  onSubmit: (input: PlanInput) => void;
}

export function PlannerForm({ loading, serverErrors, onSubmit }: Props) {
  const departureId = useId();
  const loadId = useId();
  const [values, setValues] = useState(initialValues);
  const [clientErrors, setClientErrors] = useState<FormErrors | null>(null);
  // Server errors describe the last request, so they show until the next local check.
  const errors = clientErrors ?? serverErrors;

  const set = <K extends keyof FormValues>(key: K, value: FormValues[K]) => {
    const next = { ...values, [key]: value };
    setValues(next);
    if (Object.keys(errors).length) setClientErrors(validate(next));
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (loading) return;
    const found = validate(values);
    if (Object.keys(found).length) {
      setClientErrors(found);
      return;
    }
    setClientErrors(null);
    onSubmit(toPlanInput(values));
  };

  const originPlace = values.origin.place;
  const departureHint = originPlace
    ? `Local time in ${originPlace.label.split(',')[0]} (${zoneAbbreviation(originPlace.timezone)})`
    : 'Local time at the origin';

  return (
    <form onSubmit={submit} noValidate className="space-y-4" aria-label="Plan a trip">
      <LocationInput
        label="Origin"
        placeholder="City, state or postal code"
        value={values.origin}
        error={errors.origin}
        onChange={(value) => set('origin', value)}
      />
      <LocationInput
        label="Destination"
        placeholder="City, state or postal code"
        value={values.destination}
        error={errors.destination}
        onChange={(value) => set('destination', value)}
      />
      <Field
        id={departureId}
        label="Departure"
        error={errors.departure_datetime}
        hint={departureHint}
      >
        <input
          id={departureId}
          type="datetime-local"
          className="field"
          value={values.departure}
          aria-invalid={Boolean(errors.departure_datetime)}
          aria-describedby={`${departureId}-message`}
          onChange={(event) => set('departure', event.target.value)}
        />
      </Field>
      <Field
        id={loadId}
        label="Load weight (lb)"
        error={errors.load_weight_lb}
        hint="High-wind limits are stricter above 30,000 lb and 40,000 lb."
      >
        <input
          id={loadId}
          type="number"
          inputMode="numeric"
          min={1}
          step="any"
          className="field"
          placeholder="42000"
          value={values.load}
          aria-invalid={Boolean(errors.load_weight_lb)}
          aria-describedby={`${loadId}-message`}
          onChange={(event) => set('load', event.target.value)}
        />
      </Field>
      <fieldset>
        <legend className="mb-1 font-semibold">Check weather every</legend>
        <div className="grid grid-cols-3 overflow-hidden rounded border border-[#8a96a3]">
          {INTERVALS.map((interval) => (
            <label
              key={interval}
              className="cursor-pointer border-l border-[#8a96a3] bg-white py-2 text-center first:border-l-0 has-checked:bg-ink has-checked:font-semibold has-checked:text-white has-focus-visible:outline-3 has-focus-visible:-outline-offset-3 has-focus-visible:outline-link"
            >
              <input
                type="radio"
                name="interval"
                className="sr-only"
                value={interval}
                checked={values.interval === interval}
                onChange={() => set('interval', interval)}
              />
              {interval} miles
            </label>
          ))}
        </div>
        {errors.sampling_interval_miles && (
          <p role="alert" className="mt-1 text-sm font-semibold text-alarm">
            {errors.sampling_interval_miles}
          </p>
        )}
      </fieldset>
      <button
        type="submit"
        disabled={loading}
        className="w-full rounded bg-link px-4 py-3 text-lg font-bold text-white hover:bg-[#17449f] disabled:cursor-progress disabled:bg-[#5c6977]"
      >
        {loading ? 'Finding routes…' : 'Find routes'}
      </button>
    </form>
  );
}

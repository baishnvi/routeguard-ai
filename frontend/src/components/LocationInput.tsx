import { useId, useState, type KeyboardEvent } from 'react';

import { usePlaceSearch } from '../hooks/usePlaceSearch';
import type { Place } from '../types/api';
import type { LocationValue } from '../utils/validation';
import { Field } from './Field';

interface Props {
  label: string;
  placeholder: string;
  value: LocationValue;
  error?: string;
  onChange: (value: LocationValue) => void;
}

export function LocationInput({ label, placeholder, value, error, onChange }: Props) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const { places, noMatch } = usePlaceSearch(value.text, open && !value.place);
  const showList = open && places.length > 0;

  const choose = (place: Place) => {
    onChange({ text: place.label, place });
    setOpen(false);
    setActive(-1);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'Escape') setOpen(false);
    if (!showList) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const step = event.key === 'ArrowDown' ? 1 : -1;
      setActive((index) => (index + step + places.length) % places.length);
    } else if (event.key === 'Enter' && places[active]) {
      event.preventDefault();
      choose(places[active]);
    }
  };

  return (
    <Field id={id} label={label} error={error} hint={noMatch ? 'No matching place found.' : undefined}>
      <div className="relative">
        <input
          id={id}
          className="field"
          role="combobox"
          aria-expanded={showList}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={showList && active >= 0 ? `${id}-${active}` : undefined}
          aria-invalid={Boolean(error)}
          aria-describedby={`${id}-message`}
          autoComplete="off"
          placeholder={placeholder}
          value={value.text}
          onChange={(event) => {
            onChange({ text: event.target.value, place: null });
            setOpen(true);
            setActive(-1);
          }}
          onKeyDown={onKeyDown}
          onBlur={() => setOpen(false)}
        />
        {showList && (
          <ul
            id={`${id}-list`}
            role="listbox"
            aria-label={`${label} suggestions`}
            className="absolute inset-x-0 top-full z-20 mt-1 max-h-64 overflow-auto rounded border border-line bg-white py-1 shadow-lg"
          >
            {places.map((place, index) => (
              <li
                key={`${place.latitude},${place.longitude}`}
                id={`${id}-${index}`}
                role="option"
                aria-selected={index === active}
                className={`cursor-pointer px-3 py-2 ${index === active ? 'bg-canvas' : ''}`}
                onMouseEnter={() => setActive(index)}
                onMouseDown={(event) => {
                  event.preventDefault(); // keep focus so blur does not close the list first
                  choose(place);
                }}
              >
                {place.label}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Field>
  );
}

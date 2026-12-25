import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import App from '../App';
import { api, ApiError } from '../services/api';
import type { TripPlan } from '../types/api';
import { corridorForecast, PLAN } from './fixtures';

// jsdom has no canvas or layout. This stand-in exposes what the real map would report to App.
vi.mock('../components/map/RouteMap', () => ({
  default: (props: {
    selectedRoute: { label: string } | null;
    hour: number;
    onSelectCheckpoint: (index: number) => void;
  }) => (
    <div data-testid="map" data-route={props.selectedRoute?.label} data-hour={props.hour}>
      <button onClick={() => props.onSelectCheckpoint(1)}>map checkpoint 1</button>
    </div>
  ),
}));

vi.mock('../services/api', async (importOriginal) => {
  const original = await importOriginal<typeof import('../services/api')>();
  return {
    ...original,
    api: { health: vi.fn(), searchPlaces: vi.fn(), planTrip: vi.fn(), forecast: vi.fn() },
  };
});

const mocked = vi.mocked(api);

beforeEach(() => {
  vi.resetAllMocks();
  mocked.health.mockResolvedValue({ status: 'ok', problems: [] });
  mocked.searchPlaces.mockResolvedValue([]);
  mocked.planTrip.mockResolvedValue(PLAN);
  mocked.forecast.mockImplementation(async (id) => corridorForecast(id));
});

const submitButton = () => screen.getByRole('button', { name: /find(ing)? routes/i });

async function fillForm(user = userEvent.setup()) {
  render(<App />);
  await user.type(screen.getByLabelText('Origin'), 'Chicago, IL');
  await user.type(screen.getByLabelText('Destination'), 'Dallas, TX');
  await user.type(screen.getByLabelText('Load weight (lb)'), '42000');
  return user;
}

async function planTrip() {
  const user = await fillForm();
  await user.click(submitButton());
  await screen.findByText('2 routes compared');
  return user;
}

describe('form', () => {
  it('names every missing field and sends nothing', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(submitButton());
    expect(screen.getByText('Enter where the trip starts.')).toBeVisible();
    expect(screen.getByText('Enter where the trip ends.')).toBeVisible();
    expect(screen.getByText('Enter the load weight in pounds.')).toBeVisible();
    expect(mocked.planTrip).not.toHaveBeenCalled();
  });

  it('rejects the same origin and destination, and a load of zero', async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText('Origin'), 'Dallas');
    await user.type(screen.getByLabelText('Destination'), ' dallas');
    await user.type(screen.getByLabelText('Load weight (lb)'), '0');
    await user.click(submitButton());
    expect(screen.getByText('Destination must be different from the origin.')).toBeVisible();
    expect(screen.getByText('Load weight must be more than 0 lb.')).toBeVisible();
  });

  it('sends the chosen departure unchanged and defaults to 25 miles', async () => {
    const user = await fillForm();
    fireEvent.change(screen.getByLabelText('Departure'), { target: { value: '2027-01-02T06:45' } });
    await user.click(submitButton());
    expect(mocked.planTrip).toHaveBeenCalledWith({
      origin: 'Chicago, IL',
      destination: 'Dallas, TX',
      departure_datetime: '2027-01-02T06:45',
      load_weight_lb: 42000,
      sampling_interval_miles: 25,
    });
  });

  it('sends the coordinates of a chosen suggestion', async () => {
    mocked.searchPlaces.mockResolvedValue([PLAN.origin]);
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText('Origin'), 'chic');
    await user.click(await screen.findByRole('option', { name: PLAN.origin.label }));
    expect(screen.getByText('Local time in Chicago (CST)')).toBeVisible();
    await user.type(screen.getByLabelText('Destination'), 'Dallas');
    await user.type(screen.getByLabelText('Load weight (lb)'), '1000');
    await user.click(screen.getByLabelText('10 miles'));
    await user.click(submitButton());
    expect(mocked.planTrip.mock.calls[0][0]).toMatchObject({
      origin: PLAN.origin,
      sampling_interval_miles: 10,
    });
  });
});

describe('request states', () => {
  it('shows progress and ignores a second submit', async () => {
    let finish!: (plan: TripPlan) => void;
    mocked.planTrip.mockReturnValue(new Promise((resolve) => (finish = resolve)));
    const user = await fillForm();
    await user.click(submitButton());
    expect(submitButton()).toBeDisabled();
    expect(screen.getByRole('status')).toHaveTextContent('Finding routes');
    fireEvent.submit(screen.getByRole('form', { name: 'Plan a trip' }));
    expect(mocked.planTrip).toHaveBeenCalledTimes(1);
    await act(async () => finish(PLAN));
    expect(await screen.findByText('2 routes compared')).toBeVisible();
  });

  it('shows a general API error and keeps the form usable', async () => {
    mocked.planTrip.mockRejectedValue(new ApiError('The routing service is unavailable.', 'x'));
    const user = await fillForm();
    await user.click(submitButton());
    expect(await screen.findByText('The routing service is unavailable.')).toBeVisible();
    expect(submitButton()).toBeEnabled();
    expect(screen.getByLabelText('Origin')).toHaveValue('Chicago, IL');
  });

  it('puts a field error from the server on its field', async () => {
    mocked.planTrip.mockRejectedValue(
      new ApiError('x', 'location_not_found', { origin: 'No place found for "Chicago, IL".' }),
    );
    const user = await fillForm();
    await user.click(submitButton());
    expect(await screen.findByText('No place found for "Chicago, IL".')).toBeVisible();
    expect(screen.getByLabelText('Origin')).toBeInvalid();
  });

  it('shows a missing API key as soon as the page loads', async () => {
    mocked.health.mockResolvedValue({
      status: 'misconfigured',
      problems: ['ROUTING_PROVIDER is mapbox, but MAPBOX_ACCESS_TOKEN is not set.'],
    });
    render(<App />);
    expect(await screen.findByRole('alert')).toHaveTextContent('MAPBOX_ACCESS_TOKEN');
  });
});

describe('results', () => {
  it('shows the recommendation, both cards and the notice', async () => {
    await planTrip();
    const sign = screen.getByRole('region', { name: 'Recommendation' });
    expect(sign).toHaveTextContent('Take Route A');
    expect(sign).toHaveTextContent('It has the fewest Severe miles (0).');
    expect(screen.getByText('Only 2 routes are available for this trip.')).toBeVisible();
    const cardB = screen.getByRole('article', { name: 'Route B' });
    expect(cardB).toHaveTextContent('Severe weather');
    expect(cardB).toHaveTextContent('25 mi');
    expect(cardB).toHaveTextContent('More Severe miles than Route A');
    expect(cardB).toHaveTextContent('Arrives Sat, Dec 26, 10:20 AM CST');
  });

  it('says so when no route is safe', async () => {
    mocked.planTrip.mockResolvedValue({
      ...PLAN,
      recommendation: {
        status: 'no_safe_route',
        route_id: null,
        headline: 'No safe route is available',
        explanation: 'Every route reaches No Travel weather.',
      },
    });
    await planTrip();
    expect(screen.getByText('No safe route is available')).toBeVisible();
  });

  it('sends the selected route to the map', async () => {
    const user = await planTrip();
    expect(await screen.findByTestId('map')).toHaveAttribute('data-route', 'Route A');
    await user.click(screen.getByRole('button', { name: 'Show Route B' }));
    expect(screen.getByTestId('map')).toHaveAttribute('data-route', 'Route B');
    expect(screen.getByRole('button', { name: 'Shown on map' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  it('keeps the entered trip for editing', async () => {
    const user = await planTrip();
    await user.click(screen.getByRole('button', { name: 'Edit trip' }));
    expect(screen.getByLabelText('Load weight (lb)')).toHaveValue(42000);
  });
});

describe('checkpoint details', () => {
  it('shows measurements, arrival, forecast time and the load rule', async () => {
    const user = await planTrip();
    await user.click(screen.getByRole('button', { name: 'Show Route B' }));
    await user.click(await screen.findByText('map checkpoint 1'));
    const panel = screen.getByRole('region', { name: 'Checkpoint details' });
    expect(panel).toHaveTextContent('Mile 25');
    expect(panel).toHaveTextContent('Arrive Sat, Dec 26, 9:20 AM CST');
    expect(panel).toHaveTextContent('Forecast for 9:00 AM CST, 20 min before arrival.');
    expect(panel).toHaveTextContent('41.2 mph');
    expect(panel).toHaveTextContent('more than 40,000 lb');
    await user.click(within(panel).getByRole('button', { name: 'Next' }));
    expect(panel).toHaveTextContent('Destination');
    expect(within(panel).getByRole('button', { name: 'Next' })).toBeDisabled();
  });
});

describe('forecast slider', () => {
  const slider = () => screen.getByRole('slider', { name: 'Forecast hour after departure' });

  it('runs from 0 to 48 and updates the map, timestamp and summary', async () => {
    await planTrip();
    await waitFor(() => expect(slider()).toBeEnabled());
    expect(slider()).toHaveValue('0');
    expect(slider()).toHaveAttribute('min', '0');
    expect(slider()).toHaveAttribute('max', '48');

    fireEvent.change(slider(), { target: { value: '12' } });
    expect(screen.getByText('12 h after departure')).toBeVisible();
    expect(screen.getByText(/Dec 26, 8:00 PM CST/)).toBeVisible();
    expect(screen.getByText(/worst risk is severe, wind up to 47 mph/)).toBeVisible();
    expect(await screen.findByTestId('map')).toHaveAttribute('data-hour', '12');
  });

  it('says when an hour has no forecast', async () => {
    await planTrip();
    await waitFor(() => expect(slider()).toBeEnabled());
    fireEvent.change(slider(), { target: { value: '48' } });
    expect(screen.getByText(/no forecast is available for this hour/)).toBeVisible();
  });

  it('loads each route once and can retry after a failure', async () => {
    mocked.forecast.mockRejectedValueOnce(new ApiError('Timed out.', 'timeout'));
    const user = await planTrip();
    await user.click(await screen.findByRole('button', { name: 'Load again' }));
    await waitFor(() => expect(slider()).toBeEnabled());
    mocked.forecast.mockClear();
    fireEvent.change(slider(), { target: { value: '5' } });
    fireEvent.change(slider(), { target: { value: '6' } });
    expect(mocked.forecast).not.toHaveBeenCalled();
  });
});

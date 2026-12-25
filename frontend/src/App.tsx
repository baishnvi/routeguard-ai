import { lazy, Suspense, useCallback, useEffect, useState } from 'react';

import { CheckpointDetails } from './components/CheckpointDetails';
import { CheckpointTable } from './components/CheckpointTable';
import { ForecastSlider } from './components/ForecastSlider';
import { GuideSign } from './components/GuideSign';
import { PlannerForm } from './components/PlannerForm';
import { RouteCard } from './components/RouteCard';
import { useTripPlan } from './hooks/useTripPlan';
import { api, ApiError } from './services/api';
import type { PlanInput, TripPlan } from './types/api';
import { shortLabel, timeInZone } from './utils/format';

const RouteMap = lazy(() => import('./components/map/RouteMap'));

export default function App() {
  const { plan, loading, error, forecast, submit, retryForecast } = useTripPlan();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [checkpointIndex, setCheckpointIndex] = useState<number | null>(null);
  const [hour, setHour] = useState(0);
  const [editing, setEditing] = useState(true);

  const selectedRoute = plan?.routes.find((route) => route.id === selectedId) ?? null;
  const checkpoint =
    checkpointIndex === null ? undefined : selectedRoute?.checkpoints[checkpointIndex];

  const planTrip = async (input: PlanInput) => {
    const result = await submit(input);
    if (!result) return;
    setSelectedId(result.routes[0].id); // routes arrive in ranking order
    setCheckpointIndex(null);
    setHour(0);
    setEditing(false);
  };

  const selectRoute = useCallback((id: string) => {
    setSelectedId(id);
    setCheckpointIndex(null);
  }, []);

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      <Header />
      <main className="grid min-h-0 flex-1 grid-cols-[minmax(0,1fr)] content-start gap-4 p-4 lg:grid-cols-[380px_minmax(0,1fr)] lg:content-stretch">
        {/* On small screens the wrapper disappears, so the answer and map come before the cards. */}
        <div className="contents lg:block lg:min-h-0 lg:space-y-4 lg:overflow-y-auto lg:pr-1">
          {/* Hidden rather than unmounted, so "Edit trip" brings back exactly what was typed. */}
          <section className="rounded-md bg-white p-4" hidden={!editing}>
            <PlannerForm
              loading={loading}
              serverErrors={error?.fields ?? {}}
              onSubmit={planTrip}
            />
            {error && Object.keys(error.fields).length === 0 && (
              <p role="alert" className="mt-3 rounded border border-alarm p-3 text-alarm">
                {error.message}
              </p>
            )}
          </section>
          {plan && !editing && <TripSummary plan={plan} onEdit={() => setEditing(true)} />}
          {plan && !loading && (
            <section aria-label="Route comparison" className="order-3 space-y-3">
              <h2 className="text-lg font-bold">
                {plan.routes.length === 1 ? '1 route found' : `${plan.routes.length} routes compared`}
              </h2>
              {plan.routes.map((route) => (
                <RouteCard
                  key={route.id}
                  route={route}
                  selected={route.id === selectedId}
                  onSelect={selectRoute}
                />
              ))}
              <DataNotes plan={plan} />
            </section>
          )}
        </div>

        <div className="order-2 flex min-w-0 flex-col gap-4 lg:min-h-0 lg:overflow-y-auto">
          {plan && <GuideSign plan={plan} />}
          {plan && plan.notices.length > 0 && (
            <ul
              aria-label="Notices"
              className="shrink-0 space-y-1 rounded-md border-l-4 border-[#f0c62a] bg-white px-4 py-3"
            >
              {plan.notices.map((notice) => (
                <li key={notice}>{notice}</li>
              ))}
            </ul>
          )}
          <div className="relative min-h-[480px] flex-1 lg:min-h-[460px]">
            <Suspense fallback={<p className="p-4 text-muted">Loading map…</p>}>
              <RouteMap
                plan={plan}
                selectedRoute={selectedRoute}
                checkpointIndex={checkpointIndex}
                forecast={forecast}
                hour={hour}
                onSelectRoute={selectRoute}
                onSelectCheckpoint={setCheckpointIndex}
              />
            </Suspense>
            {(loading || !plan) && <MapMessage loading={loading} />}
            {selectedRoute && checkpoint && (
              <div className="absolute inset-x-2 bottom-2 z-[1001] sm:inset-x-auto sm:top-2 sm:right-2 sm:bottom-auto sm:max-h-[calc(100%-1rem)] sm:w-80 sm:overflow-y-auto">
                <CheckpointDetails
                  checkpoint={checkpoint}
                  total={selectedRoute.checkpoint_count}
                  onStep={setCheckpointIndex}
                  onClose={() => setCheckpointIndex(null)}
                />
              </div>
            )}
          </div>
          {plan && selectedRoute && (
            <>
              <ForecastSlider
                forecast={forecast}
                route={selectedRoute}
                timezone={plan.origin.timezone}
                hour={hour}
                onChange={setHour}
                onRetry={retryForecast}
              />
              <CheckpointTable
                route={selectedRoute}
                selectedIndex={checkpointIndex}
                onSelect={setCheckpointIndex}
              />
            </>
          )}
        </div>
      </main>
    </div>
  );
}

function Header() {
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => {
    api
      .health()
      .then((health) => setProblem(health.problems.join(' ') || null))
      .catch((error) =>
        setProblem(error instanceof ApiError ? error.message : 'The server is not responding.'),
      );
  }, []);
  return (
    <header>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-line bg-white px-4 py-3">
        <img src="/favicon.svg" alt="" className="size-9" />
        <h1 className="text-xl leading-6 font-bold">Weather-Aware Truck Routing</h1>
        <p className="text-muted">
          Compares routes by the weather your truck will meet when it gets there.
        </p>
      </div>
      {problem && (
        <p role="alert" className="bg-alarm px-4 py-2 font-semibold text-white">
          {problem}
        </p>
      )}
    </header>
  );
}

function MapMessage({ loading }: { loading: boolean }) {
  return (
    <div className="pointer-events-none absolute inset-0 z-[1001] grid place-items-center rounded-md bg-white/45 p-6">
      <div role="status" className="max-w-sm rounded-md bg-white px-5 py-4 text-center shadow-lg">
        <p className="text-lg font-bold">{loading ? 'Finding routes' : 'Where is the truck going?'}</p>
        <p className="text-muted">
          {loading
            ? 'Reading the forecast for each checkpoint at its arrival time. Long trips can take about 20 seconds.'
            : 'Enter a trip to compare up to three routes by weather risk.'}
        </p>
      </div>
    </div>
  );
}

function TripSummary({ plan, onEdit }: { plan: TripPlan; onEdit: () => void }) {
  return (
    <section aria-label="Trip" className="rounded-md bg-white p-4">
      <p className="text-lg leading-6 font-bold">
        {shortLabel(plan.origin.label)} to {shortLabel(plan.destination.label)}
      </p>
      <p className="mt-1 text-muted">
        Leaves {timeInZone(plan.departure.utc, plan.departure.timezone)}.{' '}
        {plan.load_weight_lb.toLocaleString('en-US')} lb. Weather every{' '}
        {plan.sampling_interval_miles} miles.
      </p>
      <button
        type="button"
        onClick={onEdit}
        className="mt-3 w-full rounded border border-[#8a96a3] px-3 py-2 font-semibold hover:bg-canvas"
      >
        Edit trip
      </button>
    </section>
  );
}

function DataNotes({ plan }: { plan: TripPlan }) {
  return (
    <div className="space-y-2 pb-2 text-sm text-muted">
      <p>
        Arrival times assume non-stop driving at normal traffic speeds. Routes are calculated for
        cars, so check truck restrictions such as low bridges and weight limits yourself.
      </p>
      <p>
        Routes: {plan.providers.routing}. Places: {plan.providers.geocoding}. Weather:{' '}
        {plan.providers.weather}.
      </p>
    </div>
  );
}

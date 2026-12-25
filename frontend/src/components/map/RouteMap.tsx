import L from 'leaflet';
import { memo, useEffect, useMemo, useState } from 'react';
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polyline,
  TileLayer,
  Tooltip,
  useMap,
} from 'react-leaflet';

import type { ForecastState } from '../../hooks/useTripPlan';
import type { Place, TripPlan, TruckRoute } from '../../types/api';
import { duration, localTime, miles } from '../../utils/format';
import { RISK_STYLE, routeColor, SAFETY } from '../../utils/risk';
import { HeatCanvas, type HeatSource } from './HeatCanvas';
import { Legend } from './Legend';

const USA: L.LatLngBoundsExpression = [
  [25, -124],
  [49.4, -67],
];
const TILES = {
  url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  attribution:
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | Weather: <a href="https://open-meteo.com/">Open-Meteo</a> (CC BY 4.0)',
};
const TILE_FAILURES_BEFORE_NOTICE = 4;

interface Props {
  plan: TripPlan | null;
  selectedRoute: TruckRoute | null;
  checkpointIndex: number | null;
  forecast: ForecastState;
  hour: number;
  onSelectRoute: (id: string) => void;
  onSelectCheckpoint: (index: number) => void;
}

export default function RouteMap(props: Props) {
  const { plan, selectedRoute, checkpointIndex, forecast, hour } = props;
  const { onSelectRoute, onSelectCheckpoint } = props;
  const [showHeat, setShowHeat] = useState(true);
  const [tileFailures, setTileFailures] = useState(0);

  return (
    <div className="absolute inset-0 isolate flex flex-col overflow-hidden rounded-md">
      <MapContainer bounds={USA} className="w-full flex-1" preferCanvas zoomSnap={0.25}>
        <TileLayer
          {...TILES}
          maxZoom={18}
          eventHandlers={{
            tileerror: () => setTileFailures((count) => count + 1),
            tileload: () => setTileFailures(0),
          }}
        />
        {showHeat && plan && forecast.status === 'ready' && (
          <Heat plan={plan} forecast={forecast.byRoute} hour={hour} />
        )}
        {plan && selectedRoute && (
          <>
            <RouteLines routes={plan.routes} selected={selectedRoute} onSelect={onSelectRoute} />
            <Checkpoints
              route={selectedRoute}
              selectedIndex={checkpointIndex}
              onSelect={onSelectCheckpoint}
            />
            <EndMarker place={plan.origin} kind="origin" />
            <EndMarker place={plan.destination} kind="destination" />
            <FitRoute route={selectedRoute} />
          </>
        )}
        <KeepSize />
      </MapContainer>
      {plan && <Legend showHeat={showHeat} onToggleHeat={setShowHeat} />}
      {tileFailures >= TILE_FAILURES_BEFORE_NOTICE && (
        <p
          role="status"
          className="absolute top-2 left-14 z-[1000] max-w-xs rounded bg-white px-3 py-2 text-sm shadow"
        >
          The background map is not loading. Routes and weather are still correct.
        </p>
      )}
    </div>
  );
}

interface HeatProps {
  plan: TripPlan;
  forecast: Record<string, HeatSource['forecast']>;
  hour: number;
}

function Heat({ plan, forecast, hour }: HeatProps) {
  const map = useMap();
  const [layer] = useState(() => new HeatCanvas());
  const sources = useMemo(
    () =>
      plan.routes
        .filter((route) => forecast[route.id])
        .map((route) => ({ route, forecast: forecast[route.id] })),
    [plan, forecast],
  );
  useEffect(() => {
    layer.addTo(map);
    return () => void layer.remove();
  }, [layer, map]);
  useEffect(() => layer.setData(sources, hour), [layer, sources, hour]);
  return null;
}

interface RouteLinesProps {
  routes: TruckRoute[];
  selected: TruckRoute;
  onSelect: (id: string) => void;
}

/** Memoized with Checkpoints: moving the slider must redraw only the heat canvas. */
const RouteLines = memo(function RouteLines({ routes, selected, onSelect }: RouteLinesProps) {
  const ordered = [...routes].sort((a, b) => Number(a === selected) - Number(b === selected));
  return ordered.map((route) => {
    const active = route === selected;
    return (
      // The key includes `active` because Leaflet draws in insertion order: selected goes on top.
      <Polyline
        key={`${route.id}-${active}`}
        positions={route.geometry}
        pathOptions={{
          color: routeColor(route.label),
          weight: active ? 5 : 3.5,
          opacity: active ? 1 : 0.75,
          dashArray: active ? undefined : '9 7',
        }}
        eventHandlers={{ click: () => onSelect(route.id) }}
      >
        <Tooltip sticky>
          <strong>{route.label}</strong> {route.summary}
          <br />
          {duration(route.duration_seconds)}, {miles(route.distance_miles)}, arrives{' '}
          {localTime(route.arrival.eta_local)}
          <br />
          {SAFETY[route.safety_status].label}
        </Tooltip>
        <RouteLabel route={route} />
      </Polyline>
    );
  });
});

/** A small name tag, placed at a different fraction of each route so that tags do not collide. */
function RouteLabel({ route }: { route: TruckRoute }) {
  const fraction = { 'Route A': 0.4, 'Route B': 0.5, 'Route C': 0.6 }[route.label] ?? 0.5;
  const target = route.distance_miles * fraction;
  const index = route.geometry_miles.findIndex((mile) => mile >= target);
  const icon = useMemo(
    () =>
      L.divIcon({
        className: '',
        iconSize: [22, 22],
        html: `<span style="display:grid;place-items:center;width:22px;height:22px;padding-top:2px;border-radius:5px;border:2px solid #fff;background:${routeColor(route.label)};color:#fff;font-weight:700;font-size:13px">${route.label.slice(-1)}</span>`,
      }),
    [route.label],
  );
  return <Marker position={route.geometry[Math.max(index, 0)]} icon={icon} interactive={false} />;
}

interface CheckpointsProps {
  route: TruckRoute;
  selectedIndex: number | null;
  onSelect: (index: number) => void;
}

const Checkpoints = memo(function Checkpoints({ route, selectedIndex, onSelect }: CheckpointsProps) {
  return route.checkpoints.map((checkpoint) => {
    const active = checkpoint.index === selectedIndex;
    const style = RISK_STYLE[checkpoint.load_adjusted_risk];
    return (
      <CircleMarker
        key={`${checkpoint.id}-${active}`}
        center={[checkpoint.latitude, checkpoint.longitude]}
        radius={active ? 10 : route.checkpoint_count > 60 ? 4.5 : 6}
        pathOptions={{
          color: active ? '#16202c' : '#ffffff',
          weight: active ? 3 : 1.5,
          fillColor: style.color,
          fillOpacity: 1,
        }}
        eventHandlers={{ click: () => onSelect(checkpoint.index) }}
      >
        <Tooltip>
          Mile {checkpoint.distance_miles}, {localTime(checkpoint.eta_local)}
          <br />
          <strong>{style.label}</strong>
        </Tooltip>
      </CircleMarker>
    );
  });
});

const END_ICONS = {
  origin: '<circle cx="11" cy="11" r="7" fill="#fff" stroke="#16202c" stroke-width="5"/>',
  destination:
    '<rect x="2" y="2" width="18" height="18" rx="3" fill="#16202c" stroke="#fff" stroke-width="2"/><rect x="8" y="8" width="6" height="6" fill="#fff"/>',
};

function EndMarker({ place, kind }: { place: Place; kind: keyof typeof END_ICONS }) {
  const icon = useMemo(
    () =>
      L.divIcon({
        className: '',
        iconSize: [22, 22],
        html: `<svg width="22" height="22" viewBox="0 0 22 22">${END_ICONS[kind]}</svg>`,
      }),
    [kind],
  );
  return (
    <Marker
      position={[place.latitude, place.longitude]}
      icon={icon}
      interactive={false}
      keyboard={false}
    >
      <Tooltip permanent direction="top" offset={[0, -10]} className="map-label">
        {place.label.split(',')[0]}
      </Tooltip>
    </Marker>
  );
}

function FitRoute({ route }: { route: TruckRoute }) {
  const map = useMap();
  useEffect(() => {
    const fit = () => void map.fitBounds(L.latLngBounds(route.geometry), { padding: [36, 36] });
    fit();
    map.on('resize', fit); // the panel changes height when results appear around it
    return () => void map.off('resize', fit);
  }, [map, route]);
  return null;
}

/** Leaflet only listens to window resizes; the panel around it changes size as well. */
function KeepSize() {
  const map = useMap();
  useEffect(() => {
    const observer = new ResizeObserver(() => map.invalidateSize());
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map]);
  return null;
}

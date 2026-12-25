import L from 'leaflet';

import type { CorridorForecast, TruckRoute } from '../../types/api';
import { RISK_STYLE, riskFromScore } from '../../utils/risk';

const RADIUS = 30; // CSS pixels
const SPACING = 7;
const RESOLUTION = 0.5; // the picture is soft, so half resolution looks the same and draws faster
const PADDING = 0.25; // drawn beyond the view, so short drags never show an edge

export interface HeatSource {
  route: TruckRoute;
  forecast: CorridorForecast;
}

type Rgb = [number, number, number];
interface Splat {
  x: number;
  y: number;
  color: Rgb;
  weight: number;
}

const rgb = (hex: string): Rgb => {
  const value = parseInt(hex.slice(1), 16);
  return [value >> 16, (value >> 8) & 255, value & 255];
};
const mix = (a: Rgb, b: Rgb, t: number): Rgb =>
  a.map((v, i) => Math.round(v + (b[i] - v) * t)) as Rgb;
const WHITE: Rgb = [255, 255, 255];

/** The hue is always the risk class. Position inside the class only changes how pale it is. */
export function heatColor(risk: number | null, shade: number | null): Rgb {
  const base = rgb(RISK_STYLE[riskFromScore(risk)].color);
  return risk === null ? base : mix(base, WHITE, 0.5 * (1 - (shade ?? 1)));
}

/**
 * Draws forecast risk as a continuous glow along each route.
 *
 * A density heatmap (such as leaflet.heat) adds up overlapping points, so its colour depends on
 * zoom level and on how close checkpoints are. Here colour depends on the forecast only.
 */
export class HeatCanvas extends L.Layer {
  private canvas = L.DomUtil.create('canvas', 'leaflet-zoom-animated');
  private sources: HeatSource[] = [];
  private hour = 0;
  private bounds = L.latLngBounds([0, 0], [0, 0]);
  private frame = 0;

  setData(sources: HeatSource[], hour: number): void {
    this.sources = sources;
    this.hour = hour;
    this.schedule();
  }

  onAdd(map: L.Map): this {
    const pane = map.getPane('heat') ?? map.createPane('heat');
    pane.style.zIndex = '350'; // above tiles, below route lines
    pane.classList.add('heat-pane');
    pane.appendChild(this.canvas);
    this.canvas.style.opacity = '0.62';
    this.canvas.style.transformOrigin = '0 0';
    this.schedule();
    return this;
  }

  onRemove(): this {
    cancelAnimationFrame(this.frame);
    this.canvas.remove();
    return this;
  }

  getEvents() {
    return { moveend: this.draw, resize: this.schedule, zoomanim: this.animateZoom };
  }

  private schedule = (): void => {
    cancelAnimationFrame(this.frame);
    this.frame = requestAnimationFrame(this.draw);
  };

  private animateZoom = (event: L.LeafletEvent): void => {
    const { zoom, center } = event as L.ZoomAnimEvent;
    const map = this._map;
    const topLeft = map
      .project(this.bounds.getNorthWest(), zoom)
      .subtract(map.project(center, zoom))
      .add(map.getSize().divideBy(2))
      .add(map.containerPointToLayerPoint([0, 0]));
    L.DomUtil.setTransform(this.canvas, topLeft, map.getZoomScale(zoom));
  };

  private draw = (): void => {
    const map = this._map;
    if (!map) return;
    const size = map.getSize();
    const pad = size.multiplyBy(PADDING);
    const origin = map.containerPointToLayerPoint(pad.multiplyBy(-1)).round();
    const full = size.add(pad.multiplyBy(2)).round();
    this.bounds = L.latLngBounds(
      map.layerPointToLatLng(origin),
      map.layerPointToLatLng(origin.add(full)),
    );

    this.canvas.width = full.x * RESOLUTION;
    this.canvas.height = full.y * RESOLUTION;
    this.canvas.style.width = `${full.x}px`;
    this.canvas.style.height = `${full.y}px`;
    L.DomUtil.setPosition(this.canvas, origin);
    const context = this.canvas.getContext('2d');
    if (!context) return;
    context.scale(RESOLUTION, RESOLUTION);

    const splats = this.sources.flatMap((source) => this.splats(source, origin, full));
    splats.sort((a, b) => a.weight - b.weight); // worse weather is painted on top
    for (const { x, y, color } of splats) {
      const gradient = context.createRadialGradient(x, y, 0, x, y, RADIUS);
      const channel = color.join(',');
      gradient.addColorStop(0, `rgba(${channel},0.55)`);
      gradient.addColorStop(0.5, `rgba(${channel},0.28)`);
      gradient.addColorStop(1, `rgba(${channel},0)`);
      context.fillStyle = gradient;
      context.fillRect(x - RADIUS, y - RADIUS, RADIUS * 2, RADIUS * 2);
    }
  };

  /** Walk the drawn line at even pixel spacing, blending between neighbouring checkpoints. */
  private splats({ route, forecast }: HeatSource, origin: L.Point, size: L.Point): Splat[] {
    const hour = forecast.hours[this.hour];
    const stops = forecast.points.map((point, index) => ({
      mile: point.distance_miles,
      color: heatColor(hour.risk[index], hour.shade[index]),
      weight: hour.risk[index] ?? 0,
    }));
    const result: Splat[] = [];
    let stop = 0;
    let carried = 0; // pixels walked since the last splat
    let previous = this.project(route.geometry[0], origin);

    for (let i = 1; i < route.geometry.length; i++) {
      const next = this.project(route.geometry[i], origin);
      const length = previous.distanceTo(next);
      const [mileFrom, mileTo] = [route.geometry_miles[i - 1], route.geometry_miles[i]];
      for (let walked = SPACING - carried; walked <= length; walked += SPACING) {
        const along = walked / length;
        const x = previous.x + (next.x - previous.x) * along;
        const y = previous.y + (next.y - previous.y) * along;
        if (x < -RADIUS || y < -RADIUS || x > size.x + RADIUS || y > size.y + RADIUS) continue;
        const mile = mileFrom + (mileTo - mileFrom) * along;
        while (stop < stops.length - 2 && stops[stop + 1].mile < mile) stop++;
        const [a, b] = [stops[stop], stops[stop + 1]];
        const t = Math.min(Math.max((mile - a.mile) / (b.mile - a.mile || 1), 0), 1);
        result.push({
          x,
          y,
          color: mix(a.color, b.color, t),
          weight: a.weight + (b.weight - a.weight) * t,
        });
      }
      carried = (carried + length) % SPACING;
      previous = next;
    }
    return result;
  }

  private project(point: [number, number], origin: L.Point): L.Point {
    return this._map.latLngToLayerPoint(point).subtract(origin);
  }
}

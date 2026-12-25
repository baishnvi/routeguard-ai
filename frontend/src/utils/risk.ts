import type { RiskName, RiskOrUnknown, SafetyStatus } from '../types/api';

export const RISKS: RiskName[] = ['LOW', 'MODERATE', 'HIGH', 'SEVERE', 'NO_TRAVEL'];

export const RISK_STYLE: Record<RiskOrUnknown, { label: string; color: string; ink: string }> = {
  LOW: { label: 'Low', color: '#4caf6e', ink: '#0d2b17' },
  MODERATE: { label: 'Moderate', color: '#f0c62a', ink: '#2e2500' },
  HIGH: { label: 'High', color: '#e8651a', ink: '#260f00' },
  SEVERE: { label: 'Severe', color: '#b3142b', ink: '#ffffff' },
  NO_TRAVEL: { label: 'No travel', color: '#3f1030', ink: '#ffffff' },
  UNAVAILABLE: { label: 'No forecast', color: '#9aa4af', ink: '#16202c' },
};

export const riskFromScore = (score: number | null): RiskOrUnknown =>
  score === null ? 'UNAVAILABLE' : RISKS[score - 1];

export const SAFETY: Record<SafetyStatus, { label: string; risk: RiskOrUnknown }> = {
  clear: { label: 'No high-risk weather', risk: 'LOW' },
  uncertain: { label: 'Forecast incomplete', risk: 'UNAVAILABLE' },
  caution: { label: 'High-risk weather', risk: 'HIGH' },
  severe: { label: 'Severe weather', risk: 'SEVERE' },
  no_travel: { label: 'Unsafe: no travel', risk: 'NO_TRAVEL' },
};

/** Fixed per route (A, B, C), and checked to stay distinct with colour-vision deficiency. */
const ROUTE_COLORS: Record<string, string> = {
  'Route A': '#1f56c4',
  'Route B': '#d6409f',
  'Route C': '#7a6a00',
};
export const routeColor = (label: string) => ROUTE_COLORS[label] ?? '#1f56c4';

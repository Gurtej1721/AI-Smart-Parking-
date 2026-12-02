import { SlotDisplayState } from '../types';

export const SLOT_STATE_CONFIG: Record<
  SlotDisplayState,
  {
    label: string;
    fill: string;
    stroke: string;
    badgeBg: string;
    badgeText: string;
    dot: string;
  }
> = {
  available: {
    label: 'Available',
    fill: '#ecfdf5',
    stroke: '#10b981',
    badgeBg: 'bg-emerald-50 border border-emerald-200',
    badgeText: 'text-emerald-700',
    dot: 'bg-emerald-500',
  },
  occupied: {
    label: 'Occupied',
    fill: '#fef2f2',
    stroke: '#ef4444',
    badgeBg: 'bg-red-50 border border-red-200',
    badgeText: 'text-red-700',
    dot: 'bg-red-500',
  },
  reserved: {
    label: 'Reserved',
    fill: '#eff6ff',
    stroke: '#3b82f6',
    badgeBg: 'bg-blue-50 border border-blue-200',
    badgeText: 'text-blue-700',
    dot: 'bg-blue-500',
  },
  violation: {
    label: 'Violation',
    fill: '#fff7ed',
    stroke: '#f97316',
    badgeBg: 'bg-orange-50 border border-orange-200',
    badgeText: 'text-orange-700',
    dot: 'bg-orange-500',
  },
  uncertain: {
    label: 'Uncertain / Unavailable',
    fill: '#f1f5f9',
    stroke: '#64748b',
    badgeBg: 'bg-slate-100 border border-slate-300',
    badgeText: 'text-slate-700',
    dot: 'bg-slate-500',
  },
};

export function formatSlotType(slotType: string): string {
  switch (slotType) {
    case 'ev':
      return 'EV Charging';
    case 'vip':
      return 'VIP Permit';
    case 'disabled':
      return 'Accessible';
    case 'restricted':
      return 'Restricted';
    default:
      return 'Standard';
  }
}

export function formatEventType(eventType: string): string {
  return eventType
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}

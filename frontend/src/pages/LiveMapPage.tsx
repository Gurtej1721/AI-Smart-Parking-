import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CalendarPlus, Filter, Info } from 'lucide-react';
import { ParkingMapCanvas } from '../components/parking/ParkingMapCanvas';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../hooks/useWebSocket';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { api, extractErrorMessage } from '../services/api';
import { ParkingSlot, SlotDisplayState } from '../types';
import { SLOT_STATE_CONFIG, formatSlotType } from '../utils/statusStyles';

export const LiveMapPage: React.FC = () => {
  const { token } = useAuth();
  const navigate = useNavigate();

  const [slots, setSlots] = useState<ParkingSlot[]>([]);
  const [selectedSlot, setSelectedSlot] = useState<ParkingSlot | null>(null);
  const [zoneFilter, setZoneFilter] = useState<string>('ALL');
  const [stateFilter, setStateFilter] = useState<string>('ALL');
  const [error, setError] = useState<string | null>(null);

  const loadSlots = useCallback(async () => {
    try {
      const resp = await api.get<ParkingSlot[]>('/slots');
      setSlots(resp.data);
      setSelectedSlot((prev) =>
        prev ? resp.data.find((s) => s.id === prev.id) ?? resp.data[0] ?? null : resp.data[0] ?? null
      );
      setError(null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to fetch parking layout.'));
    }
  }, []);

  useEffect(() => {
    void loadSlots();
  }, [loadSlots]);

  const { connected } = useWebSocket(token, (msg) => {
    if (
      msg.event === 'slot_occupancy_updated' ||
      msg.event === 'reservation_created' ||
      msg.event === 'reservation_cancelled' ||
      msg.event === 'reservation_expired' ||
      msg.event === 'violation_generated' ||
      msg.event === 'security_alert_resolved'
    ) {
      void loadSlots();
    }
  });

  const zones = Array.from(new Set(slots.map((s) => s.zone)));
  const filteredSlots = slots.filter((s) => {
    if (zoneFilter !== 'ALL' && s.zone !== zoneFilter) return false;
    if (stateFilter !== 'ALL' && s.display_state !== stateFilter) return false;
    return true;
  });

  const selectedStyle = selectedSlot
    ? SLOT_STATE_CONFIG[selectedSlot.display_state] ?? SLOT_STATE_CONFIG.uncertain
    : null;

  return (
    <DashboardLayout
      wsConnected={connected}
      pageTitle="Live Interactive Parking Map"
      pageSubtitle="Configurable 2D layout synced with AI vision occupancy and reservations"
    >
      {error && (
        <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}

      {/* Filters */}
      <div className="card-surface p-4 mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-600">
          <Filter className="w-4 h-4" /> Filter Bays:
        </div>
        <div className="flex flex-wrap gap-3">
          <select
            aria-label="Filter by zone"
            value={zoneFilter}
            onChange={(e) => setZoneFilter(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
          >
            <option value="ALL">All Zones</option>
            {zones.map((z) => (
              <option key={z} value={z}>
                {z}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by state"
            value={stateFilter}
            onChange={(e) => setStateFilter(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
          >
            <option value="ALL">All States</option>
            {(['available', 'occupied', 'reserved', 'violation', 'uncertain'] as SlotDisplayState[]).map(
              (st) => (
                <option key={st} value={st}>
                  {SLOT_STATE_CONFIG[st].label}
                </option>
              )
            )}
          </select>
        </div>
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8">
          <ParkingMapCanvas
            slots={filteredSlots}
            selectedSlotId={selectedSlot?.id ?? null}
            onSelectSlot={setSelectedSlot}
          />
        </div>

        {/* Selected Slot Detail Inspector */}
        <div className="lg:col-span-4 card-surface p-5 h-fit space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
            <Info className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-900">Slot Inspector</h2>
          </div>

          {selectedSlot && selectedStyle ? (
            <div className="space-y-4 text-xs">
              <div className="flex items-center justify-between">
                <div>
                  <span className="text-xl font-extrabold text-slate-900">{selectedSlot.slot_code}</span>
                  <p className="text-slate-500">{selectedSlot.zone}</p>
                </div>
                <span className={`status-pill ${selectedStyle.badgeBg} ${selectedStyle.badgeText}`}>
                  <span className={`w-2 h-2 rounded-full ${selectedStyle.dot}`} />
                  {selectedStyle.label}
                </span>
              </div>

              <dl className="grid grid-cols-2 gap-3 p-3 rounded-lg bg-slate-50 border border-slate-200">
                <div>
                  <dt className="text-slate-500">Parking Type</dt>
                  <dd className="font-semibold text-slate-900 mt-0.5">
                    {formatSlotType(selectedSlot.slot_type)}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Physical State</dt>
                  <dd className="font-semibold text-slate-900 capitalize mt-0.5">
                    {selectedSlot.occupancy_status}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Violation Status</dt>
                  <dd className={`font-semibold mt-0.5 ${selectedSlot.violation_active ? 'text-orange-600' : 'text-emerald-600'}`}>
                    {selectedSlot.violation_active ? 'Active Incident' : 'Clear'}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Detected Vehicle</dt>
                  <dd className="font-semibold text-slate-900 capitalize mt-0.5">
                    {selectedSlot.last_vehicle_type ?? 'None'}
                    {selectedSlot.last_confidence != null
                      ? ` (${Math.round(selectedSlot.last_confidence * 100)}%)`
                      : ''}
                  </dd>
                </div>
              </dl>

              {selectedSlot.last_is_simulated && selectedSlot.occupancy_status !== 'available' && (
                <div className="p-2.5 rounded-lg bg-violet-50 border border-violet-200 text-violet-800 font-medium">
                  Observation source: Simulated video test stream
                </div>
              )}

              {selectedSlot.authorized_vehicle_info && (
                <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-blue-900">
                  <p className="font-semibold">Reservation Status</p>
                  <p className="mt-0.5">{selectedSlot.authorized_vehicle_info}</p>
                  {selectedSlot.active_reservation && (
                    <p className="text-[11px] text-blue-700 mt-1">
                      Until {new Date(selectedSlot.active_reservation.end_time).toLocaleTimeString()}
                    </p>
                  )}
                </div>
              )}

              {selectedSlot.slot_type !== 'restricted' && selectedSlot.is_active && (
                <button
                  type="button"
                  onClick={() => navigate(`/reservations?slotId=${selectedSlot.id}`)}
                  className="w-full inline-flex items-center justify-center gap-2 py-2.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white font-semibold transition-colors"
                >
                  <CalendarPlus className="w-4 h-4" />
                  Reserve Slot {selectedSlot.slot_code}
                </button>
              )}
            </div>
          ) : (
            <p className="text-xs text-slate-500">Click any slot on the map to inspect details.</p>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
};

import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { CalendarCheck, Clock, XCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../hooks/useWebSocket';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { api, extractErrorMessage } from '../services/api';
import { ParkingSlot, Reservation, Vehicle } from '../types';
import { SLOT_STATE_CONFIG, formatSlotType } from '../utils/statusStyles';

function toLocalDateTimeInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export const ReservationsPage: React.FC = () => {
  const { token, user } = useAuth();
  const [searchParams] = useSearchParams();

  const [slots, setSlots] = useState<ParkingSlot[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [reservations, setReservations] = useState<Reservation[]>([]);

  const [selectedSlotId, setSelectedSlotId] = useState<number | ''>('');
  const [selectedVehicleId, setSelectedVehicleId] = useState<number | 'custom'>('custom');
  const [customPlate, setCustomPlate] = useState('');
  const [startTime, setStartTime] = useState<string>(() =>
    toLocalDateTimeInput(new Date(Date.now() + 5 * 60000))
  );
  const [durationMinutes, setDurationMinutes] = useState<number>(60);
  const [notes, setNotes] = useState('');

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const includeAll = user?.role === 'admin' || user?.role === 'security';
      const [slotsRes, vehRes, resRes] = await Promise.all([
        api.get<ParkingSlot[]>('/slots'),
        api.get<Vehicle[]>('/vehicles'),
        api.get<Reservation[]>(`/reservations${includeAll ? '?all_users=true' : ''}`),
      ]);
      const bookable = slotsRes.data.filter((s) => s.is_active && s.slot_type !== 'restricted');
      setSlots(bookable);
      setVehicles(vehRes.data);
      setReservations(resRes.data);

      const paramSlotId = Number(searchParams.get('slotId'));
      if (paramSlotId && bookable.some((s) => s.id === paramSlotId)) {
        setSelectedSlotId(paramSlotId);
      } else if (!selectedSlotId && bookable.length > 0) {
        const firstAvail = bookable.find((s) => s.display_state === 'available') ?? bookable[0];
        setSelectedSlotId(firstAvail.id);
      }

      if (vehRes.data.length > 0 && selectedVehicleId === 'custom' && !customPlate) {
        setSelectedVehicleId(vehRes.data[0].id);
      }
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load reservation workspace.'));
    }
  }, [user?.role, searchParams, selectedSlotId, selectedVehicleId, customPlate]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const { connected } = useWebSocket(token, (msg) => {
    if (
      msg.event === 'reservation_created' ||
      msg.event === 'reservation_cancelled' ||
      msg.event === 'reservation_expired' ||
      msg.event === 'slot_occupancy_updated'
    ) {
      void loadAll();
    }
  });

  const handleBook = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    if (!selectedSlotId) {
      setError('Please select a parking slot.');
      return;
    }

    const payload: Record<string, unknown> = {
      slot_id: Number(selectedSlotId),
      start_time: new Date(startTime).toISOString(),
      duration_minutes: durationMinutes,
      notes: notes.trim() || undefined,
    };

    if (selectedVehicleId !== 'custom') {
      payload.vehicle_id = Number(selectedVehicleId);
    } else if (customPlate.trim()) {
      payload.vehicle_plate = customPlate.trim();
    } else {
      setError('Please select a vehicle or enter a license plate.');
      return;
    }

    setSubmitting(true);
    try {
      const resp = await api.post<Reservation>('/reservations', payload);
      setSuccess(`Confirmed reservation #${resp.data.id} for slot ${resp.data.slot_code}.`);
      setNotes('');
      await loadAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to create reservation.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async (id: number) => {
    setError(null);
    setSuccess(null);
    try {
      await api.post(`/reservations/${id}/cancel`);
      setSuccess(`Reservation #${id} cancelled.`);
      await loadAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to cancel reservation.'));
    }
  };

  return (
    <DashboardLayout
      wsConnected={connected}
      pageTitle="Parking Reservations"
      pageSubtitle="Reserve available bays with conflict-free atomic locking"
    >
      {error && (
        <div role="alert" className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}
      {success && (
        <div className="mb-4 p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs font-medium text-emerald-700">
          {success}
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Booking Form */}
        <div className="lg:col-span-5 card-surface p-5 h-fit space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
            <CalendarCheck className="w-4 h-4 text-brand-600" />
            <h2 className="text-base font-bold text-slate-900">Book a Parking Slot</h2>
          </div>

          <form onSubmit={handleBook} className="space-y-4 text-xs">
            <div>
              <label htmlFor="slotSelect" className="block font-semibold text-slate-700 mb-1">
                Parking Slot
              </label>
              <select
                id="slotSelect"
                value={selectedSlotId}
                onChange={(e) => setSelectedSlotId(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {slots.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.slot_code} · {s.zone} ({formatSlotType(s.slot_type)}) —{' '}
                    {SLOT_STATE_CONFIG[s.display_state].label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="vehicleSelect" className="block font-semibold text-slate-700 mb-1">
                Vehicle
              </label>
              <select
                id="vehicleSelect"
                value={selectedVehicleId}
                onChange={(e) =>
                  setSelectedVehicleId(e.target.value === 'custom' ? 'custom' : Number(e.target.value))
                }
                className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.license_plate} ({v.vehicle_type})
                  </option>
                ))}
                <option value="custom">Enter License Plate Manually</option>
              </select>
            </div>

            {selectedVehicleId === 'custom' && (
              <div>
                <label htmlFor="plateInput" className="block font-semibold text-slate-700 mb-1">
                  License Plate
                </label>
                <input
                  id="plateInput"
                  type="text"
                  value={customPlate}
                  onChange={(e) => setCustomPlate(e.target.value)}
                  placeholder="EV-2026-AR"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono uppercase"
                />
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="startTime" className="block font-semibold text-slate-700 mb-1">
                  Start Time
                </label>
                <input
                  id="startTime"
                  type="datetime-local"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  required
                  className="w-full px-3 py-2 rounded-lg border border-slate-300"
                />
              </div>

              <div>
                <label htmlFor="duration" className="block font-semibold text-slate-700 mb-1">
                  Duration
                </label>
                <select
                  id="duration"
                  value={durationMinutes}
                  onChange={(e) => setDurationMinutes(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                >
                  <option value={30}>30 minutes</option>
                  <option value={60}>1 hour</option>
                  <option value={120}>2 hours</option>
                  <option value={240}>4 hours</option>
                  <option value={480}>8 hours</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="notes" className="block font-semibold text-slate-700 mb-1">
                Notes (Optional)
              </label>
              <input
                id="notes"
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="EV charging needed"
                className="w-full px-3 py-2 rounded-lg border border-slate-300"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white font-semibold transition-colors"
            >
              {submitting ? 'Confirming Reservation...' : 'Confirm Reservation'}
            </button>
          </form>
        </div>

        {/* Reservation History Table */}
        <div className="lg:col-span-7 card-surface p-5">
          <div className="flex items-center justify-between border-b border-slate-200 pb-3 mb-4">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-slate-600" />
              <h2 className="text-base font-bold text-slate-900">
                {user?.role === 'user' ? 'My Reservations' : 'All Reservations'}
              </h2>
            </div>
            <span className="text-xs text-slate-500">{reservations.length} records</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Slot</th>
                  <th className="py-2 pr-3 font-semibold">Plate</th>
                  <th className="py-2 pr-3 font-semibold">Window</th>
                  <th className="py-2 pr-3 font-semibold">Status</th>
                  <th className="py-2 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {reservations.map((r) => (
                  <tr key={r.id}>
                    <td className="py-3 pr-3 font-bold text-slate-900">{r.slot_code}</td>
                    <td className="py-3 pr-3 font-mono">{r.vehicle_plate}</td>
                    <td className="py-3 pr-3 text-slate-600">
                      <div>{new Date(r.start_time).toLocaleString()}</div>
                      <div className="text-[11px] text-slate-400">
                        until {new Date(r.end_time).toLocaleTimeString()}
                      </div>
                    </td>
                    <td className="py-3 pr-3">
                      <span
                        className={`px-2 py-0.5 rounded-full font-semibold capitalize ${
                          r.status === 'active' || r.status === 'confirmed'
                            ? 'bg-blue-50 text-blue-700'
                            : r.status === 'cancelled'
                            ? 'bg-slate-100 text-slate-500'
                            : 'bg-emerald-50 text-emerald-700'
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="py-3 text-right">
                      {['pending', 'confirmed', 'active'].includes(r.status) ? (
                        <button
                          type="button"
                          onClick={() => handleCancel(r.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-red-200 text-red-600 hover:bg-red-50 font-semibold"
                        >
                          <XCircle className="w-3.5 h-3.5" /> Cancel
                        </button>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
                {reservations.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-slate-500">
                      No reservations found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
};

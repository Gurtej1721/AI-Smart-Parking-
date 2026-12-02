import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bell,
  CalendarClock,
  Car,
  CheckCheck,
  CheckCircle2,
  MapPin,
  Plus,
  Trash2,
  XCircle,
} from 'lucide-react';
import { StatCard } from '../components/common/StatCard';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../hooks/useWebSocket';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { api, extractErrorMessage } from '../services/api';
import { NotificationItem, ParkingSlot, Reservation, Vehicle } from '../types';

export const DashboardPage: React.FC = () => {
  const { token, user } = useAuth();
  const [slots, setSlots] = useState<ParkingSlot[]>([]);
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [newPlate, setNewPlate] = useState('');
  const [newMake, setNewMake] = useState('');
  const [newVehicleType, setNewVehicleType] = useState<'car' | 'motorcycle' | 'bus' | 'truck'>('car');

  const fetchData = useCallback(async () => {
    try {
      const [slotsRes, resRes, notifRes, vehRes] = await Promise.all([
        api.get<ParkingSlot[]>('/slots'),
        api.get<Reservation[]>('/reservations'),
        api.get<NotificationItem[]>('/notifications'),
        api.get<Vehicle[]>('/vehicles'),
      ]);
      setSlots(slotsRes.data);
      setReservations(resRes.data);
      setNotifications(notifRes.data);
      setVehicles(vehRes.data);
      setError(null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load dashboard data.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchData();
  }, [fetchData]);

  const { connected } = useWebSocket(token, () => {
    void fetchData();
  });

  const activeSlots = slots.filter((s) => s.is_active && s.slot_type !== 'restricted');
  const availableCount = activeSlots.filter((s) => s.display_state === 'available').length;
  const occupiedCount = activeSlots.filter((s) => s.display_state === 'occupied').length;
  const reservedCount = activeSlots.filter((s) => s.display_state === 'reserved').length;

  const currentReservation = reservations.find((r) => ['active', 'confirmed'].includes(r.status));

  const handleCancelReservation = async (id: number) => {
    try {
      await api.post(`/reservations/${id}/cancel`);
      await fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to cancel reservation.'));
    }
  };

  const handleMarkRead = async (id: number) => {
    await api.post(`/notifications/${id}/read`);
    await fetchData();
  };

  const handleMarkAllRead = async () => {
    await api.post('/notifications/read-all');
    await fetchData();
  };

  const handleAddVehicle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPlate.trim()) return;
    try {
      await api.post('/vehicles', {
        license_plate: newPlate.trim(),
        make: newMake.trim() || undefined,
        vehicle_type: newVehicleType,
        is_primary: vehicles.length === 0,
      });
      setNewPlate('');
      setNewMake('');
      await fetchData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to register vehicle.'));
    }
  };

  const handleDeleteVehicle = async (id: number) => {
    await api.delete(`/vehicles/${id}`);
    await fetchData();
  };

  return (
    <DashboardLayout
      wsConnected={connected}
      pageTitle={`Welcome back, ${user?.full_name ?? 'Driver'}`}
      pageSubtitle="Real-time parking availability, reservations, and vehicle activity"
    >
      {error && (
        <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}

      {/* Summary KPIs */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard
          title="Available Slots"
          value={loading ? '—' : availableCount}
          subtitle={`Out of ${activeSlots.length} bookable bays`}
          icon={CheckCircle2}
          accentClass="bg-emerald-50 text-emerald-600"
        />
        <StatCard
          title="Occupied Slots"
          value={loading ? '—' : occupiedCount}
          subtitle="Detected via live vision"
          icon={Car}
          accentClass="bg-red-50 text-red-600"
        />
        <StatCard
          title="Reserved Slots"
          value={loading ? '—' : reservedCount}
          subtitle="Active confirmed windows"
          icon={CalendarClock}
          accentClass="bg-blue-50 text-blue-600"
        />
        <StatCard
          title="Unread Alerts"
          value={notifications.filter((n) => !n.is_read).length}
          subtitle="Real-time notifications"
          icon={Bell}
          accentClass="bg-amber-50 text-amber-600"
        />
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Left 2 Columns: Current Reservation + History + Vehicles */}
        <div className="lg:col-span-2 space-y-6">
          <div className="card-surface p-5">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <h2 className="text-base font-bold text-slate-900">Current Reservation</h2>
              <div className="flex items-center gap-2">
                <Link
                  to="/map"
                  className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Open Live Map
                </Link>
                <Link
                  to="/reservations"
                  className="px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-xs font-semibold text-white"
                >
                  Quick Reserve
                </Link>
              </div>
            </div>

            {currentReservation ? (
              <div className="p-4 rounded-xl bg-blue-50/70 border border-blue-200 flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <MapPin className="w-4 h-4 text-blue-600" />
                    <span className="text-sm font-bold text-slate-900">
                      Slot {currentReservation.slot_code} ({currentReservation.zone})
                    </span>
                    <span className="status-pill bg-blue-100 text-blue-800 uppercase">
                      {currentReservation.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">
                    Vehicle: <span className="font-mono font-semibold">{currentReservation.vehicle_plate}</span>
                  </p>
                  <p className="text-xs text-slate-500">
                    Window: {new Date(currentReservation.start_time).toLocaleString()} →{' '}
                    {new Date(currentReservation.end_time).toLocaleTimeString()}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleCancelReservation(currentReservation.id)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-red-200 text-xs font-semibold text-red-600 hover:bg-red-50"
                >
                  <XCircle className="w-4 h-4" />
                  Cancel Booking
                </button>
              </div>
            ) : (
              <div className="p-6 rounded-xl bg-slate-50 border border-dashed border-slate-300 text-center">
                <p className="text-sm font-medium text-slate-700">No active parking reservation</p>
                <p className="text-xs text-slate-500 mt-1">
                  Select an available bay from the Live Map or Reservations page to reserve your spot.
                </p>
              </div>
            )}
          </div>

          {/* Registered Vehicles */}
          <div className="card-surface p-5 space-y-4">
            <h2 className="text-base font-bold text-slate-900">My Registered Vehicles</h2>
            <form onSubmit={handleAddVehicle} className="grid sm:grid-cols-4 gap-2.5">
              <input
                type="text"
                placeholder="Plate (e.g. EV-2026)"
                value={newPlate}
                onChange={(e) => setNewPlate(e.target.value)}
                required
                className="px-3 py-2 rounded-lg border border-slate-300 text-xs font-mono uppercase"
              />
              <input
                type="text"
                placeholder="Make / Model"
                value={newMake}
                onChange={(e) => setNewMake(e.target.value)}
                className="px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <select
                value={newVehicleType}
                onChange={(e) => setNewVehicleType(e.target.value as 'car' | 'motorcycle' | 'bus' | 'truck')}
                className="px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
              >
                <option value="car">Car</option>
                <option value="motorcycle">Motorcycle</option>
                <option value="bus">Bus</option>
                <option value="truck">Truck</option>
              </select>
              <button
                type="submit"
                className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white text-xs font-semibold"
              >
                <Plus className="w-3.5 h-3.5" /> Add Vehicle
              </button>
            </form>

            <div className="divide-y divide-slate-100">
              {vehicles.map((v) => (
                <div key={v.id} className="py-2.5 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-3">
                    <span className="font-mono font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-800">
                      {v.license_plate}
                    </span>
                    <span className="text-slate-600 capitalize">
                      {v.vehicle_type} {v.make ? `· ${v.make}` : ''}
                    </span>
                    {v.is_primary && (
                      <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">
                        Primary
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDeleteVehicle(v.id)}
                    className="text-slate-400 hover:text-red-600 p-1"
                    aria-label={`Delete ${v.license_plate}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
              {vehicles.length === 0 && (
                <p className="text-xs text-slate-500 py-2">No vehicles registered yet.</p>
              )}
            </div>
          </div>

          {/* Reservation History */}
          <div className="card-surface p-5">
            <h2 className="text-base font-bold text-slate-900 mb-3">Parking & Reservation History</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="py-2 pr-3 font-semibold">Slot</th>
                    <th className="py-2 pr-3 font-semibold">Plate</th>
                    <th className="py-2 pr-3 font-semibold">Start</th>
                    <th className="py-2 pr-3 font-semibold">End</th>
                    <th className="py-2 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {reservations.slice(0, 8).map((r) => (
                    <tr key={r.id}>
                      <td className="py-2.5 pr-3 font-semibold text-slate-900">{r.slot_code}</td>
                      <td className="py-2.5 pr-3 font-mono">{r.vehicle_plate}</td>
                      <td className="py-2.5 pr-3 text-slate-600">{new Date(r.start_time).toLocaleString()}</td>
                      <td className="py-2.5 pr-3 text-slate-600">{new Date(r.end_time).toLocaleTimeString()}</td>
                      <td className="py-2.5">
                        <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold capitalize">
                          {r.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                  {reservations.length === 0 && (
                    <tr>
                      <td colSpan={5} className="py-4 text-center text-slate-500">
                        No parking history recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Right Column: Notifications */}
        <div className="card-surface p-5 h-fit">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">Recent Notifications</h2>
            <button
              type="button"
              onClick={handleMarkAllRead}
              className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:text-brand-700"
            >
              <CheckCheck className="w-3.5 h-3.5" /> Mark all read
            </button>
          </div>
          <div className="space-y-3 max-h-[540px] overflow-y-auto">
            {notifications.map((n) => (
              <div
                key={n.id}
                className={`p-3 rounded-lg border text-xs space-y-1 ${
                  n.is_read
                    ? 'bg-white border-slate-200 text-slate-600'
                    : 'bg-brand-50/60 border-brand-200 text-slate-900'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="font-bold">{n.title}</span>
                  {!n.is_read && (
                    <button
                      type="button"
                      onClick={() => handleMarkRead(n.id)}
                      className="text-[11px] font-semibold text-brand-600 shrink-0"
                    >
                      Mark read
                    </button>
                  )}
                </div>
                <p className="leading-relaxed">{n.message}</p>
                <p className="text-[10px] text-slate-400">{new Date(n.created_at).toLocaleString()}</p>
              </div>
            ))}
            {notifications.length === 0 && (
              <p className="text-xs text-slate-500 text-center py-6">No notifications yet.</p>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
};

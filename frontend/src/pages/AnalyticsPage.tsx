import React, { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, Clock, ParkingSquare, ShieldAlert } from 'lucide-react';
import { StatCard } from '../components/common/StatCard';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../hooks/useWebSocket';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { api, extractErrorMessage } from '../services/api';
import { AnalyticsOverview } from '../types';
import { formatEventType } from '../utils/statusStyles';

export const AnalyticsPage: React.FC = () => {
  const { token } = useAuth();
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    try {
      const resp = await api.get<AnalyticsOverview>('/analytics/overview');
      setData(resp.data);
      setError(null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load analytics overview.'));
    }
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const { connected } = useWebSocket(token, () => {
    void loadAnalytics();
  });

  const breakdownRows = (data?.violation_breakdown ?? []).map((b) => ({
    label: formatEventType(b.event_type),
    count: b.count,
  }));

  return (
    <DashboardLayout
      wsConnected={connected}
      pageTitle="Parking Analytics & Utilization"
      pageSubtitle="Live metrics computed from PostgreSQL occupancy, reservation, and security logs"
    >
      {error && (
        <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}

      {data && (
        <div className="space-y-6">
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              title="Occupancy Rate"
              value={`${data.occupancy_percentage}%`}
              subtitle={`${data.occupied_count} occupied · ${data.reserved_count} reserved · ${data.available_count} free / ${data.total_capacity}`}
              icon={ParkingSquare}
              accentClass="bg-blue-50 text-blue-600"
            />
            <StatCard
              title="Total Reservations"
              value={data.total_reservations}
              subtitle={`${data.active_reservations} currently active`}
              icon={Activity}
              accentClass="bg-emerald-50 text-emerald-600"
            />
            <StatCard
              title="Average Duration"
              value={`${data.average_parking_duration_minutes} min`}
              subtitle={`Peak hour: ${data.peak_hour_label ?? 'N/A'}`}
              icon={Clock}
              accentClass="bg-indigo-50 text-indigo-600"
            />
            <StatCard
              title="Violations Logged"
              value={data.total_violations}
              subtitle={`${data.open_violations} currently open`}
              icon={ShieldAlert}
              accentClass="bg-orange-50 text-orange-600"
            />
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            {/* Hourly Utilization Chart */}
            <div className="card-surface p-5">
              <h2 className="text-sm font-bold text-slate-900 mb-4">Hourly Occupancy & Reservation Activity</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.hourly_utilization}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="hour_label" tick={{ fontSize: 10 }} interval={2} />
                    <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="occupied_count" name="Occupancy Events" fill="#ef4444" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="reservations_count" name="Reservations" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* 7-Day Utilization Trends */}
            <div className="card-surface p-5">
              <h2 className="text-sm font-bold text-slate-900 mb-4">7-Day Utilization & Violation Trend</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.utilization_trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date_label" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line type="monotone" dataKey="occupancy_events" name="Occupancy" stroke="#0f172a" strokeWidth={2} />
                    <Line type="monotone" dataKey="reservations" name="Reservations" stroke="#2563eb" strokeWidth={2} />
                    <Line type="monotone" dataKey="violations" name="Violations" stroke="#f97316" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Violation Frequency Breakdown */}
          <div className="card-surface p-5">
            <h2 className="text-sm font-bold text-slate-900 mb-4">Violation Frequency by Category</h2>
            {breakdownRows.length > 0 ? (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={breakdownRows} layout="vertical" margin={{ left: 30 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="label" width={160} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Incidents" fill="#f97316" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <p className="text-xs text-slate-500 py-8 text-center">
                No violation incidents recorded yet. Process a video or simulation to generate analytics.
              </p>
            )}
          </div>
        </div>
      )}
    </DashboardLayout>
  );
};

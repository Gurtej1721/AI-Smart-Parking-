import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Eye, Search, ShieldAlert, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../hooks/useWebSocket';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { api, extractErrorMessage } from '../services/api';
import { SecurityEvent } from '../types';
import { formatEventType } from '../utils/statusStyles';

const SEVERITY_BADGE: Record<string, string> = {
  critical: 'bg-red-100 text-red-800 border-red-200',
  high: 'bg-orange-100 text-orange-800 border-orange-200',
  medium: 'bg-amber-100 text-amber-800 border-amber-200',
  low: 'bg-slate-100 text-slate-700 border-slate-200',
};

const STATUS_BADGE: Record<string, string> = {
  open: 'bg-red-50 text-red-700 border-red-200',
  acknowledged: 'bg-amber-50 text-amber-700 border-amber-200',
  investigating: 'bg-blue-50 text-blue-700 border-blue-200',
  resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  dismissed: 'bg-slate-100 text-slate-600 border-slate-200',
};

export const SecurityDashboardPage: React.FC = () => {
  const { token } = useAuth();
  const [events, setEvents] = useState<SecurityEvent[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [selectedEvent, setSelectedEvent] = useState<SecurityEvent | null>(null);
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadEvents = useCallback(async () => {
    try {
      const qs = statusFilter !== 'ALL' ? `?status=${statusFilter}` : '';
      const resp = await api.get<SecurityEvent[]>(`/security-events${qs}`);
      setEvents(resp.data);
      setSelectedEvent((prev) =>
        prev ? resp.data.find((e) => e.id === prev.id) ?? resp.data[0] ?? null : resp.data[0] ?? null
      );
      setError(null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load security incidents.'));
    }
  }, [statusFilter]);

  useEffect(() => {
    void loadEvents();
  }, [loadEvents]);

  const { connected } = useWebSocket(token, (msg) => {
    if (
      msg.event === 'violation_generated' ||
      msg.event === 'security_alert_acknowledged' ||
      msg.event === 'security_alert_resolved'
    ) {
      void loadEvents();
    }
  });

  const handleAcknowledge = async (id: number) => {
    try {
      await api.post(`/security-events/${id}/acknowledge`, { notes: resolutionNotes || undefined });
      await loadEvents();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to acknowledge incident.'));
    }
  };

  const handleInvestigate = async (id: number) => {
    try {
      await api.post(`/security-events/${id}/investigate`, { notes: resolutionNotes || undefined });
      await loadEvents();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to update incident status.'));
    }
  };

  const handleResolve = async (id: number, targetStatus: 'resolved' | 'dismissed') => {
    if (resolutionNotes.trim().length < 3) {
      setError('Please enter resolution notes (minimum 3 characters).');
      return;
    }
    try {
      await api.post(`/security-events/${id}/resolve`, {
        status: targetStatus,
        resolution_notes: resolutionNotes.trim(),
      });
      setResolutionNotes('');
      await loadEvents();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to resolve incident.'));
    }
  };

  const openCount = events.filter((e) => ['open', 'acknowledged', 'investigating'].includes(e.status)).length;

  return (
    <DashboardLayout
      wsConnected={connected}
      pageTitle="Security Operations Center"
      pageSubtitle="Review AI-detected parking violations, inspect evidence, and resolve incidents"
    >
      {error && (
        <div role="alert" className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}

      <div className="card-surface p-4 mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-orange-50 text-orange-600">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <p className="text-sm font-bold text-slate-900">{openCount} Active Incidents</p>
            <p className="text-xs text-slate-500">Live deduplicated violation stream</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {(['ALL', 'open', 'acknowledged', 'investigating', 'resolved'] as const).map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold capitalize transition-colors ${
                statusFilter === st
                  ? 'bg-navy-900 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {st === 'ALL' ? 'All' : st}
            </button>
          ))}
        </div>
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Incident Queue */}
        <div className="lg:col-span-7 card-surface divide-y divide-slate-100 overflow-hidden">
          {events.map((ev) => (
            <div
              key={ev.id}
              onClick={() => setSelectedEvent(ev)}
              className={`p-4 cursor-pointer transition-colors ${
                selectedEvent?.id === ev.id ? 'bg-blue-50/50' : 'hover:bg-slate-50'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-slate-900">
                    {formatEventType(ev.event_type)}
                  </span>
                  {ev.slot_code && (
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-800 text-xs font-mono font-bold">
                      {ev.slot_code}
                    </span>
                  )}
                  {ev.is_simulated && (
                    <span className="px-2 py-0.5 rounded bg-violet-100 text-violet-700 text-[10px] font-bold">
                      SIMULATED
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border capitalize ${SEVERITY_BADGE[ev.severity]}`}>
                    {ev.severity}
                  </span>
                  <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border capitalize ${STATUS_BADGE[ev.status]}`}>
                    {ev.status}
                  </span>
                </div>
              </div>

              <p className="mt-1.5 text-xs text-slate-600">{ev.description}</p>
              <div className="mt-2 flex flex-wrap items-center gap-4 text-[11px] text-slate-500">
                <span>AI Confidence: {Math.round(ev.ai_confidence * 100)}%</span>
                {ev.vehicle_type && <span className="capitalize">Vehicle: {ev.vehicle_type}</span>}
                <span>{new Date(ev.occurred_at).toLocaleString()}</span>
              </div>
            </div>
          ))}
          {events.length === 0 && (
            <div className="p-10 text-center text-xs text-slate-500">
              No security incidents match the selected filter.
            </div>
          )}
        </div>

        {/* Incident Inspector & Workflow Actions */}
        <div className="lg:col-span-5 card-surface p-5 h-fit space-y-4">
          {selectedEvent ? (
            <>
              <div className="flex items-center justify-between border-b border-slate-200 pb-3">
                <div>
                  <span className="text-xs font-mono text-slate-500">INCIDENT #{selectedEvent.id}</span>
                  <h2 className="text-base font-bold text-slate-900">
                    {formatEventType(selectedEvent.event_type)}
                  </h2>
                </div>
                <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border capitalize ${STATUS_BADGE[selectedEvent.status]}`}>
                  {selectedEvent.status}
                </span>
              </div>

              {selectedEvent.evidence_image_url ? (
                <div className="rounded-lg overflow-hidden border border-slate-200 bg-slate-900">
                  <img
                    src={selectedEvent.evidence_image_url}
                    alt={`Evidence for incident ${selectedEvent.id}`}
                    className="w-full h-48 object-cover"
                  />
                </div>
              ) : (
                <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-500">
                  <Eye className="w-5 h-5 mx-auto mb-1 text-slate-400" />
                  No snapshot image attached to this event.
                </div>
              )}

              <div className="text-xs space-y-2">
                <p className="text-slate-700 leading-relaxed">{selectedEvent.description}</p>
                <div className="grid grid-cols-2 gap-2 p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div>
                    <span className="text-slate-500 block">Slot</span>
                    <span className="font-bold text-slate-900">{selectedEvent.slot_code ?? 'Unassigned'}</span>
                  </div>
                  <div>
                    <span className="text-slate-500 block">AI Confidence</span>
                    <span className="font-bold text-slate-900">
                      {Math.round(selectedEvent.ai_confidence * 100)}%
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Tracker ID</span>
                    <span className="font-mono font-bold text-slate-900">
                      {selectedEvent.tracker_id ?? 'N/A'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-500 block">Timestamp</span>
                    <span className="font-semibold text-slate-900">
                      {new Date(selectedEvent.occurred_at).toLocaleTimeString()}
                    </span>
                  </div>
                </div>
              </div>

              {selectedEvent.resolution_notes && (
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900">
                  <span className="font-semibold block">Notes:</span>
                  {selectedEvent.resolution_notes}
                </div>
              )}

              {!['resolved', 'dismissed'].includes(selectedEvent.status) && (
                <div className="space-y-3 pt-2 border-t border-slate-200">
                  <label htmlFor="resNotes" className="block text-xs font-semibold text-slate-700">
                    Investigation / Resolution Notes
                  </label>
                  <textarea
                    id="resNotes"
                    rows={3}
                    value={resolutionNotes}
                    onChange={(e) => setResolutionNotes(e.target.value)}
                    placeholder="Record patrol observation, warning issued, or false-positive check..."
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                  />

                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => handleAcknowledge(selectedEvent.id)}
                      className="px-3 py-2 rounded-lg border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-800 text-xs font-semibold"
                    >
                      Acknowledge
                    </button>
                    <button
                      type="button"
                      onClick={() => handleInvestigate(selectedEvent.id)}
                      className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-lg border border-blue-300 bg-blue-50 hover:bg-blue-100 text-blue-800 text-xs font-semibold"
                    >
                      <Search className="w-3.5 h-3.5" /> Investigate
                    </button>
                    <button
                      type="button"
                      onClick={() => handleResolve(selectedEvent.id, 'resolved')}
                      className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                    </button>
                    <button
                      type="button"
                      onClick={() => handleResolve(selectedEvent.id, 'dismissed')}
                      className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-lg bg-slate-700 hover:bg-slate-800 text-white text-xs font-semibold"
                    >
                      <X className="w-3.5 h-3.5" /> Dismiss
                    </button>
                  </div>
                </div>
              )}
            </>
          ) : (
            <p className="text-xs text-slate-500 text-center py-8">
              Select an incident from the queue to review details and take action.
            </p>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
};

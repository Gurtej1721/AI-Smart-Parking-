import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Camera,
  CheckCircle,
  Cpu,
  MapPin,
  Play,
  Plus,
  RefreshCw,
  Sliders,
  Square,
  Upload,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../hooks/useWebSocket';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { api, extractErrorMessage } from '../services/api';
import {
  AISession,
  ParkingRule,
  ParkingSlot,
  SystemHealth,
  UserAdmin,
  UserRole,
  VideoSource,
} from '../types';

type AdminTab = 'video' | 'slots' | 'rules' | 'users' | 'health';

export const AdminDashboardPage: React.FC = () => {
  const { token } = useAuth();
  const [tab, setTab] = useState<AdminTab>('video');

  const [sources, setSources] = useState<VideoSource[]>([]);
  const [aiSessions, setAiSessions] = useState<AISession[]>([]);
  const [slots, setSlots] = useState<ParkingSlot[]>([]);
  const [rules, setRules] = useState<ParkingRule[]>([]);
  const [users, setUsers] = useState<UserAdmin[]>([]);
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [auditLogs, setAuditLogs] = useState<
    { id: number; user_id: number | null; action: string; resource_type: string; created_at: string }[]
  >([]);

  const [selectedSourceId, setSelectedSourceId] = useState<number | null>(null);
  const [annotatedImgUrl, setAnnotatedImgUrl] = useState<string | null>(null);

  // Video upload & create states
  const [uploadName, setUploadName] = useState('');
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [newSrcName, setNewSrcName] = useState('');
  const [newSrcType, setNewSrcType] = useState<'simulated' | 'webcam'>('simulated');
  const [newSrcUri, setNewSrcUri] = useState('sim://lot-alpha-custom');

  // Slot create/edit states
  const [slotCode, setSlotCode] = useState('');
  const [slotZone, setSlotZone] = useState('Zone A');
  const [slotType, setSlotType] = useState<'standard' | 'ev' | 'disabled' | 'vip' | 'restricted'>('standard');
  const [rectX, setRectX] = useState(50);
  const [rectY, setRectY] = useState(50);
  const [rectW, setRectW] = useState(160);
  const [rectH, setRectH] = useState(145);
  const [polyText, setPolyText] = useState('[[0.05, 0.12], [0.21, 0.12], [0.21, 0.36], [0.05, 0.36]]');

  // Create user states
  const [newUserEmail, setNewUserEmail] = useState('');
  const [newUserName, setNewUserName] = useState('');
  const [newUserPass, setNewUserPass] = useState('');
  const [newUserRole, setNewUserRole] = useState<UserRole>('security');

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAdminData = useCallback(async () => {
    try {
      const [srcRes, sessRes, slotRes, ruleRes, usrRes, hlthRes, auditRes] = await Promise.all([
        api.get<VideoSource[]>('/video-sources'),
        api.get<AISession[]>('/analytics/ai-sessions?limit=15'),
        api.get<ParkingSlot[]>('/slots'),
        api.get<ParkingRule[]>('/rules'),
        api.get<UserAdmin[]>('/users'),
        api.get<SystemHealth>('/health'),
        api.get('/analytics/audit-logs?limit=25'),
      ]);
      setSources(srcRes.data);
      setAiSessions(sessRes.data);
      setSlots(slotRes.data);
      setRules(ruleRes.data);
      setUsers(usrRes.data);
      setHealth(hlthRes.data);
      setAuditLogs(auditRes.data);
      setSelectedSourceId((prev) => prev ?? srcRes.data[0]?.id ?? null);
      setError(null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load admin console data.'));
    }
  }, []);

  useEffect(() => {
    void loadAdminData();
  }, [loadAdminData]);

  const { connected } = useWebSocket(token, (msg) => {
    if (
      msg.event === 'ai_service_status_changed' ||
      msg.event === 'video_source_disconnected' ||
      msg.event === 'slot_occupancy_updated' ||
      msg.event === 'violation_generated'
    ) {
      void loadAdminData();
    }
  });

  // Poll latest authenticated annotated JPEG frame when a source is selected & running
  useEffect(() => {
    const activeSrc = sources.find((s) => s.id === selectedSourceId);
    if (!activeSrc || activeSrc.status !== 'running') {
      return;
    }

    let cancelled = false;
    let currentObjUrl: string | null = null;

    const fetchFrame = async () => {
      try {
        const resp = await api.get(`/video-sources/${activeSrc.id}/annotated-frame`, {
          responseType: 'blob',
        });
        if (cancelled) return;
        const url = URL.createObjectURL(resp.data as Blob);
        if (currentObjUrl) URL.revokeObjectURL(currentObjUrl);
        currentObjUrl = url;
        setAnnotatedImgUrl(url);
      } catch {
        // Frame might still be warming up
      }
    };

    void fetchFrame();
    const timer = window.setInterval(() => void fetchFrame(), 1200);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      if (currentObjUrl) URL.revokeObjectURL(currentObjUrl);
    };
  }, [selectedSourceId, sources]);

  const handleStartSource = async (id: number) => {
    setError(null);
    setNotice(null);
    try {
      await api.post(`/video-sources/${id}/start`);
      setSelectedSourceId(id);
      setNotice(`Started AI processing for video source #${id}.`);
      await loadAdminData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to start AI session.'));
    }
  };

  const handleStopSource = async (id: number) => {
    setError(null);
    setNotice(null);
    try {
      await api.post(`/video-sources/${id}/stop`);
      setNotice(`Stopped AI processing for video source #${id}.`);
      await loadAdminData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to stop AI session.'));
    }
  };

  const handleUploadVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile || !uploadName.trim()) {
      setError('Select a video file and enter a source name.');
      return;
    }
    setError(null);
    const form = new FormData();
    form.append('file', uploadFile);
    try {
      await api.post(`/video-sources/upload?name=${encodeURIComponent(uploadName.trim())}&fps_target=5`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setUploadName('');
      setUploadFile(null);
      setNotice('Video uploaded and registered successfully.');
      await loadAdminData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Video upload failed.'));
    }
  };

  const handleCreateSource = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post('/video-sources', {
        name: newSrcName.trim(),
        source_type: newSrcType,
        source_uri: newSrcType === 'webcam' ? newSrcUri.trim() || '0' : newSrcUri.trim(),
        fps_target: 5,
        is_simulated: newSrcType === 'simulated',
      });
      setNewSrcName('');
      setNotice('Video source added.');
      await loadAdminData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to add video source.'));
    }
  };

  const handleCreateSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const parsedPoly = JSON.parse(polyText) as number[][];
      await api.post('/slots', {
        slot_code: slotCode.trim().toUpperCase(),
        zone: slotZone.trim(),
        slot_type: slotType,
        polygon_coords: parsedPoly,
        map_rect: { x: Number(rectX), y: Number(rectY), width: Number(rectW), height: Number(rectH) },
      });
      setSlotCode('');
      setNotice('Parking slot created.');
      await loadAdminData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Invalid polygon JSON or slot configuration.'));
    }
  };

  const handleToggleSlotActive = async (slot: ParkingSlot) => {
    await api.patch(`/slots/${slot.id}`, { is_active: !slot.is_active });
    await loadAdminData();
  };

  const handleToggleRule = async (rule: ParkingRule) => {
    await api.patch(`/rules/${rule.id}`, { is_enabled: !rule.is_enabled });
    await loadAdminData();
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post('/users', {
        email: newUserEmail.trim(),
        full_name: newUserName.trim(),
        password: newUserPass,
        role: newUserRole,
      });
      setNewUserEmail('');
      setNewUserName('');
      setNewUserPass('');
      setNotice('User account created.');
      await loadAdminData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to create user.'));
    }
  };

  const handleToggleUserActive = async (u: UserAdmin) => {
    try {
      await api.patch(`/users/${u.id}`, { is_active: !u.is_active });
      await loadAdminData();
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to update user status.'));
    }
  };

  const latestSessionForSource = (srcId: number) => aiSessions.find((s) => s.video_source_id === srcId);

  return (
    <DashboardLayout
      wsConnected={connected}
      pageTitle="Administrator Console"
      pageSubtitle="Manage AI video feeds, slot polygons, parking rules, users, and system health"
    >
      {error && (
        <div role="alert" className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="mb-4 p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs font-medium text-emerald-700">
          {notice}
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 mb-6">
        {(
          [
            { id: 'video', label: 'Video & AI Feeds', icon: Camera },
            { id: 'slots', label: 'Slots & Map Layout', icon: MapPin },
            { id: 'rules', label: 'Violation Rules', icon: Sliders },
            { id: 'users', label: 'Users & Roles', icon: Users },
            { id: 'health', label: 'System Health & Audits', icon: Activity },
          ] as const
        ).map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold transition-colors ${
                tab === t.id
                  ? 'bg-navy-900 text-white shadow-sm'
                  : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Icon className="w-4 h-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: VIDEO & AI */}
      {tab === 'video' && (
        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 space-y-6">
            <div className="card-surface p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Registered Video Sources</h2>
                <button
                  type="button"
                  onClick={() => void loadAdminData()}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600 hover:text-slate-900"
                >
                  <RefreshCw className="w-3.5 h-3.5" /> Refresh
                </button>
              </div>

              <div className="space-y-3">
                {sources.map((src) => {
                  const sess = latestSessionForSource(src.id);
                  return (
                    <div
                      key={src.id}
                      onClick={() => setSelectedSourceId(src.id)}
                      className={`p-4 rounded-xl border cursor-pointer transition-colors ${
                        selectedSourceId === src.id
                          ? 'border-brand-500 bg-brand-50/30'
                          : 'border-slate-200 bg-white hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-bold text-slate-900">{src.name}</span>
                            {src.is_simulated && (
                              <span className="px-2 py-0.5 rounded bg-violet-100 text-violet-800 text-[10px] font-bold">
                                SIMULATED STREAM
                              </span>
                            )}
                            <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[10px] font-semibold uppercase">
                              {src.source_type}
                            </span>
                          </div>
                          <p className="text-[11px] font-mono text-slate-500 mt-1">
                            {src.source_uri_masked}
                          </p>
                        </div>

                        <div className="flex items-center gap-2">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[11px] font-semibold capitalize ${
                              src.status === 'running'
                                ? 'bg-emerald-100 text-emerald-800'
                                : src.status === 'error' || src.status === 'disconnected'
                                ? 'bg-red-100 text-red-700'
                                : 'bg-slate-100 text-slate-700'
                            }`}
                          >
                            {src.status}
                          </span>
                          {src.status === 'running' ? (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                void handleStopSource(src.id);
                              }}
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold"
                            >
                              <Square className="w-3 h-3" /> Stop
                            </button>
                          ) : (
                            <button
                              type="button"
                              disabled={src.source_type === 'rtsp_future'}
                              onClick={(e) => {
                                e.stopPropagation();
                                void handleStartSource(src.id);
                              }}
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-semibold"
                            >
                              <Play className="w-3 h-3" /> Start AI
                            </button>
                          )}
                        </div>
                      </div>

                      {sess && (
                        <div className="mt-3 pt-2.5 border-t border-slate-100 grid grid-cols-4 gap-2 text-[11px] text-slate-600">
                          <div>Frames: <strong>{sess.frames_processed}</strong></div>
                          <div>Detections: <strong>{sess.vehicles_detected_total}</strong></div>
                          <div>Latency: <strong>{sess.avg_latency_ms.toFixed(1)} ms</strong></div>
                          <div>FPS: <strong>{sess.fps_actual.toFixed(1)}</strong></div>
                        </div>
                      )}
                      {src.last_error && (
                        <p className="mt-2 text-[11px] text-red-600 font-medium">{src.last_error}</p>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Upload Video + Add Source */}
            <div className="grid sm:grid-cols-2 gap-4">
              <form onSubmit={handleUploadVideo} className="card-surface p-4 space-y-3 text-xs">
                <h3 className="font-bold text-slate-900 flex items-center gap-1.5">
                  <Upload className="w-4 h-4 text-brand-600" /> Upload Parking Video
                </h3>
                <input
                  type="text"
                  placeholder="Camera / Lot Name"
                  value={uploadName}
                  onChange={(e) => setUploadName(e.target.value)}
                  required
                  className="w-full px-3 py-2 rounded-lg border border-slate-300"
                />
                <input
                  type="file"
                  accept=".mp4,.avi,.mov,.mkv,.webm"
                  onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                  required
                  className="w-full text-[11px]"
                />
                <button
                  type="submit"
                  className="w-full py-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white font-semibold"
                >
                  Upload & Register
                </button>
              </form>

              <form onSubmit={handleCreateSource} className="card-surface p-4 space-y-3 text-xs">
                <h3 className="font-bold text-slate-900 flex items-center gap-1.5">
                  <Plus className="w-4 h-4 text-brand-600" /> Add Webcam / Simulator
                </h3>
                <input
                  type="text"
                  placeholder="Source Name"
                  value={newSrcName}
                  onChange={(e) => setNewSrcName(e.target.value)}
                  required
                  className="w-full px-3 py-2 rounded-lg border border-slate-300"
                />
                <select
                  value={newSrcType}
                  onChange={(e) => setNewSrcType(e.target.value as 'simulated' | 'webcam')}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                >
                  <option value="simulated">Simulated Stream (Test Mode)</option>
                  <option value="webcam">Local Webcam (Index 0)</option>
                </select>
                <input
                  type="text"
                  placeholder={newSrcType === 'webcam' ? '0' : 'sim://lot-alpha'}
                  value={newSrcUri}
                  onChange={(e) => setNewSrcUri(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono"
                />
                <button
                  type="submit"
                  className="w-full py-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white font-semibold"
                >
                  Create Source
                </button>
              </form>
            </div>
          </div>

          {/* Annotated Output Viewer */}
          <div className="lg:col-span-5 card-surface p-5 h-fit space-y-3">
            <h2 className="text-sm font-bold text-slate-900">Annotated AI Stream Preview</h2>
            <p className="text-xs text-slate-500">
              Displays live bounding boxes, ByteTrack IDs, configured slot polygons, occupancy labels, and violation overlays.
            </p>
            {annotatedImgUrl ? (
              <div className="rounded-xl overflow-hidden border border-slate-200 bg-slate-950">
                <img
                  src={annotatedImgUrl}
                  alt="Annotated AI Detection Stream"
                  className="w-full h-auto object-contain"
                />
              </div>
            ) : (
              <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-10 text-center text-xs text-slate-500">
                <Cpu className="w-6 h-6 mx-auto mb-2 text-slate-400" />
                Start a video source or simulation session to view live annotated detections.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: SLOTS & MAP LAYOUT */}
      {tab === 'slots' && (
        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={handleCreateSlot} className="lg:col-span-4 card-surface p-5 space-y-3 text-xs h-fit">
            <h2 className="text-sm font-bold text-slate-900">Add Configurable Parking Slot</h2>
            <input
              type="text"
              placeholder="Slot Code (e.g. C-01)"
              value={slotCode}
              onChange={(e) => setSlotCode(e.target.value)}
              required
              className="w-full px-3 py-2 rounded-lg border border-slate-300 uppercase font-mono"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                placeholder="Zone"
                value={slotZone}
                onChange={(e) => setSlotZone(e.target.value)}
                required
                className="px-3 py-2 rounded-lg border border-slate-300"
              />
              <select
                value={slotType}
                onChange={(e) =>
                  setSlotType(e.target.value as 'standard' | 'ev' | 'disabled' | 'vip' | 'restricted')
                }
                className="px-3 py-2 rounded-lg border border-slate-300 bg-white"
              >
                <option value="standard">Standard</option>
                <option value="ev">EV</option>
                <option value="disabled">Disabled</option>
                <option value="vip">VIP</option>
                <option value="restricted">Restricted</option>
              </select>
            </div>
            <div className="grid grid-cols-4 gap-2">
              <label className="block">
                <span className="text-[10px] text-slate-500">Map X</span>
                <input type="number" value={rectX} onChange={(e) => setRectX(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300" />
              </label>
              <label className="block">
                <span className="text-[10px] text-slate-500">Map Y</span>
                <input type="number" value={rectY} onChange={(e) => setRectY(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300" />
              </label>
              <label className="block">
                <span className="text-[10px] text-slate-500">Width</span>
                <input type="number" value={rectW} onChange={(e) => setRectW(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300" />
              </label>
              <label className="block">
                <span className="text-[10px] text-slate-500">Height</span>
                <input type="number" value={rectH} onChange={(e) => setRectH(Number(e.target.value))} className="w-full px-2 py-1.5 rounded border border-slate-300" />
              </label>
            </div>
            <div>
              <span className="text-[11px] font-semibold text-slate-600 block mb-1">
                Normalized Camera Polygon Coordinates (JSON)
              </span>
              <textarea
                rows={3}
                value={polyText}
                onChange={(e) => setPolyText(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono text-[11px]"
              />
            </div>
            <button
              type="submit"
              className="w-full py-2.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white font-semibold"
            >
              Add Slot
            </button>
          </form>

          <div className="lg:col-span-8 card-surface p-5 overflow-x-auto">
            <h2 className="text-sm font-bold text-slate-900 mb-3">Configured Parking Slots ({slots.length})</h2>
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-3">Code</th>
                  <th className="py-2 pr-3">Zone</th>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">State</th>
                  <th className="py-2 pr-3">Map Rect</th>
                  <th className="py-2 text-right">Enabled</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {slots.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 pr-3 font-bold">{s.slot_code}</td>
                    <td className="py-2.5 pr-3">{s.zone}</td>
                    <td className="py-2.5 pr-3 capitalize">{s.slot_type}</td>
                    <td className="py-2.5 pr-3 capitalize">{s.display_state}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px]">
                      {s.map_rect?.x ?? 0},{s.map_rect?.y ?? 0} ({s.map_rect?.width ?? 0}x{s.map_rect?.height ?? 0})
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => void handleToggleSlotActive(s)}
                        className={`px-2.5 py-1 rounded text-[11px] font-semibold ${
                          s.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'
                        }`}
                      >
                        {s.is_active ? 'Active' : 'Disabled'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: PARKING RULES */}
      {tab === 'rules' && (
        <div className="card-surface p-5 space-y-3">
          <h2 className="text-sm font-bold text-slate-900">AI Violation & Grace-Period Rules</h2>
          <div className="divide-y divide-slate-100">
            {rules.map((r) => (
              <div key={r.id} className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div>
                  <span className="font-bold text-slate-900">{r.name}</span>
                  <span className="ml-2 px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[11px]">
                    {r.rule_type}
                  </span>
                  <p className="text-slate-500 mt-1">
                    Min Confidence: {Math.round(r.min_confidence * 100)}% · Temporal Confirm:{' '}
                    {r.temporal_threshold_seconds}s · Severity:{' '}
                    <span className="uppercase font-semibold">{r.severity}</span>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleToggleRule(r)}
                  className={`px-3 py-1.5 rounded-lg font-semibold ${
                    r.is_enabled
                      ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {r.is_enabled ? 'Enabled' : 'Disabled'}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: USERS */}
      {tab === 'users' && (
        <div className="grid lg:grid-cols-12 gap-6">
          <form onSubmit={handleCreateUser} className="lg:col-span-4 card-surface p-5 space-y-3 text-xs h-fit">
            <h2 className="text-sm font-bold text-slate-900">Create Staff / User Account</h2>
            <input
              type="text"
              placeholder="Full Name"
              value={newUserName}
              onChange={(e) => setNewUserName(e.target.value)}
              required
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
            <input
              type="email"
              placeholder="Email"
              value={newUserEmail}
              onChange={(e) => setNewUserEmail(e.target.value)}
              required
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
            <input
              type="password"
              placeholder="Password (min 8 chars)"
              value={newUserPass}
              onChange={(e) => setNewUserPass(e.target.value)}
              required
              minLength={8}
              className="w-full px-3 py-2 rounded-lg border border-slate-300"
            />
            <select
              value={newUserRole}
              onChange={(e) => setNewUserRole(e.target.value as UserRole)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            >
              <option value="user">Driver (User)</option>
              <option value="security">Security Officer</option>
              <option value="admin">Administrator</option>
            </select>
            <button
              type="submit"
              className="w-full py-2.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white font-semibold"
            >
              Create Account
            </button>
          </form>

          <div className="lg:col-span-8 card-surface p-5 overflow-x-auto">
            <h2 className="text-sm font-bold text-slate-900 mb-3">Registered Accounts ({users.length})</h2>
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-3">Name</th>
                  <th className="py-2 pr-3">Email</th>
                  <th className="py-2 pr-3">Role</th>
                  <th className="py-2 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-2.5 pr-3 font-semibold text-slate-900">{u.full_name}</td>
                    <td className="py-2.5 pr-3">{u.email}</td>
                    <td className="py-2.5 pr-3 uppercase font-semibold">{u.role}</td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => void handleToggleUserActive(u)}
                        className={`px-2.5 py-1 rounded text-[11px] font-semibold ${
                          u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                        }`}
                      >
                        {u.is_active ? 'Active' : 'Deactivated'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 5: HEALTH & AUDIT LOGS */}
      {tab === 'health' && (
        <div className="space-y-6">
          {health && (
            <div className="grid sm:grid-cols-3 gap-4 text-xs">
              <div className="card-surface p-4 space-y-1">
                <span className="text-slate-500 font-semibold">PostgreSQL Database</span>
                <p className="text-base font-bold text-slate-900 flex items-center gap-1.5">
                  <CheckCircle
                    className={`w-4 h-4 ${
                      health.database.connected ? 'text-emerald-600' : 'text-red-600'
                    }`}
                  />
                  {health.database.connected ? 'Connected' : 'Disconnected'}
                </p>
              </div>
              <div className="card-surface p-4 space-y-1">
                <span className="text-slate-500 font-semibold">AI Vision Service</span>
                <p className="text-base font-bold text-slate-900 capitalize">
                  {health.ai_service.status} ({health.ai_service.device ?? 'N/A'})
                </p>
              </div>
              <div className="card-surface p-4 space-y-1">
                <span className="text-slate-500 font-semibold">Live Connections</span>
                <p className="text-base font-bold text-slate-900">
                  {health.websocket_clients} WebSocket · {health.running_sessions_in_db} Active AI
                </p>
              </div>
            </div>
          )}

          <div className="card-surface p-5 overflow-x-auto">
            <h2 className="text-sm font-bold text-slate-900 mb-3">Recent Audit Trail</h2>
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Resource</th>
                  <th className="py-2 pr-3">User ID</th>
                  <th className="py-2">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2 pr-3 font-mono">{l.id}</td>
                    <td className="py-2 pr-3 font-semibold">{l.action}</td>
                    <td className="py-2 pr-3">{l.resource_type}</td>
                    <td className="py-2 pr-3">{l.user_id ?? 'System'}</td>
                    <td className="py-2 text-slate-500">{new Date(l.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
};

import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  CalendarCheck,
  Camera,
  CheckCircle2,
  Cpu,
  ParkingSquare,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  const capabilities = [
    {
      icon: Camera,
      title: 'YOLO + ByteTrack Vision',
      desc: 'Detects cars, motorcycles, buses, and trucks with persistent tracking IDs across configurable camera polygons.',
    },
    {
      icon: ShieldAlert,
      title: 'Automated Violation Engine',
      desc: 'Flags unauthorized, wrong-slot, double-parked, and restricted-zone vehicles with deduplicated alerts and evidence snapshots.',
    },
    {
      icon: CalendarCheck,
      title: 'Concurrency-Safe Reservations',
      desc: 'PostgreSQL row locking and overlap constraints guarantee zero double bookings while keeping reservation state independent of raw sensors.',
    },
    {
      icon: Activity,
      title: 'Real-Time WebSocket Sync',
      desc: 'AI events update slot occupancy, reservations, security queues, and analytics charts live without page reloads.',
    },
    {
      icon: Cpu,
      title: 'Hardware-Ready Interfaces',
      desc: 'Cleanly decoupled from physical hardware today—supports video files, webcams, and labeled simulation mode, ready for RTSP & ESP32 later.',
    },
    {
      icon: TrendingUp,
      title: 'Actionable Lot Analytics',
      desc: 'Tracks live capacity, occupancy rates, peak hours, average duration, and violation frequency straight from persisted database events.',
    },
  ];

  const steps = [
    { step: '01', title: 'Configure Zones & Polygons', desc: 'Admins define parking bays, restricted fire lanes, and camera polygons dynamically.' },
    { step: '02', title: 'Reserve Slots Atomically', desc: 'Drivers browse live availability and book slots with conflict-free time windows.' },
    { step: '03', title: 'Analyze Video Streams', desc: 'PyTorch YOLO + ByteTrack associates vehicles with polygons and verifies reservations.' },
    { step: '04', title: 'Respond in Real Time', desc: 'Security resolves verified alerts with evidence images while dashboards sync instantaneously.' },
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Navbar */}
      <header className="bg-navy-900 text-white border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-brand-600 flex items-center justify-center">
              <ParkingSquare className="w-5 h-5 text-white" />
            </div>
            <span className="text-lg font-bold tracking-tight">SmartPark AI</span>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-sm font-semibold transition-colors"
              >
                Open Dashboard
                <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-4 py-2 rounded-lg text-sm font-medium text-slate-200 hover:text-white hover:bg-slate-800 transition-colors"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-sm font-semibold text-white transition-colors"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="bg-navy-900 text-white py-16 sm:py-24 border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-600/20 border border-brand-500/40 text-brand-100 text-xs font-semibold">
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
              Computer Vision + Real-Time Parking Operations
            </div>
            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
              Intelligent Parking Operations Powered by Real-Time AI Vision
            </h1>
            <p className="text-base sm:text-lg text-slate-300 max-w-2xl leading-relaxed">
              Unify YOLO vehicle detection, ByteTrack occupancy tracking, atomic slot reservations,
              and automated violation enforcement in one commercial smart-city command center.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                to={user ? '/map' : '/register'}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-brand-600 hover:bg-brand-700 text-sm font-semibold text-white shadow-sm transition-colors"
              >
                {user ? 'Explore Live Parking Map' : 'Create Driver Account'}
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-navy-800 hover:bg-navy-700 border border-slate-700 text-sm font-semibold text-slate-100 transition-colors"
              >
                Sign In to Console
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="bg-navy-950/90 border border-slate-800 rounded-2xl p-6 space-y-4 shadow-2xl">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Live Slot State Legend
                </span>
                <span className="text-xs font-mono text-emerald-400">WS /api/v1</span>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30">
                  <span className="text-xs font-semibold text-emerald-300">Available</span>
                  <p className="text-xs text-slate-400 mt-1">Ready for instant booking</p>
                </div>
                <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30">
                  <span className="text-xs font-semibold text-red-300">Occupied</span>
                  <p className="text-xs text-slate-400 mt-1">Confirmed by AI tracking</p>
                </div>
                <div className="p-3 rounded-lg bg-blue-500/10 border border-blue-500/30">
                  <span className="text-xs font-semibold text-blue-300">Reserved</span>
                  <p className="text-xs text-slate-400 mt-1">Active booking window</p>
                </div>
                <div className="p-3 rounded-lg bg-orange-500/10 border border-orange-500/30">
                  <span className="text-xs font-semibold text-orange-300">Violation</span>
                  <p className="text-xs text-slate-400 mt-1">Dispatched to Security</p>
                </div>
              </div>
              <div className="pt-2 text-xs text-slate-400 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-brand-500 shrink-0" />
                <span>Supports uploaded video files, webcams, and labeled simulation mode.</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <div className="max-w-2xl mb-10">
          <h2 className="text-2xl sm:text-3xl font-bold text-slate-900">
            End-to-End Smart Parking Capabilities
          </h2>
          <p className="mt-2 text-slate-600">
            Engineered as an integrated operations platform across computer vision, PostgreSQL persistence, and role-based workflows.
          </p>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {capabilities.map((cap) => {
            const Icon = cap.icon;
            return (
              <div key={cap.title} className="card-surface p-6 space-y-3">
                <div className="w-10 h-10 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="text-base font-bold text-slate-900">{cap.title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{cap.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works */}
      <section className="bg-white border-y border-slate-200 py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 mb-10">
            How the Platform Operates
          </h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {steps.map((s) => (
              <div key={s.step} className="p-5 rounded-xl bg-slate-50 border border-slate-200">
                <span className="text-xs font-mono font-bold text-brand-600">STEP {s.step}</span>
                <h3 className="mt-2 text-base font-bold text-slate-900">{s.title}</h3>
                <p className="mt-1.5 text-sm text-slate-600">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-navy-950 text-slate-400 py-8 px-4 sm:px-6">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
          <span>SmartPark AI — Intelligent Parking Operations Platform</span>
          <span>Hardware integration intentionally deferred; video upload, webcam & simulation active.</span>
        </div>
      </footer>
    </div>
  );
};

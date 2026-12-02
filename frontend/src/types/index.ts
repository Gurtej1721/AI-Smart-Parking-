export type UserRole = 'user' | 'security' | 'admin';

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  phone?: string | null;
  is_active: boolean;
}

export interface UserAdmin extends UserSummary {
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: UserSummary;
}

export interface Vehicle {
  id: number;
  user_id: number;
  license_plate: string;
  make?: string | null;
  model?: string | null;
  color?: string | null;
  vehicle_type: 'car' | 'motorcycle' | 'bus' | 'truck';
  is_primary: boolean;
  created_at: string;
}

export type SlotDisplayState = 'available' | 'occupied' | 'reserved' | 'violation' | 'uncertain';

export interface ActiveReservationBadge {
  id: number;
  start_time: string;
  end_time: string;
  status: string;
  is_mine: boolean;
  vehicle_plate?: string | null;
  user_name?: string | null;
}

export interface ParkingSlot {
  id: number;
  slot_code: string;
  zone: string;
  slot_type: 'standard' | 'ev' | 'disabled' | 'vip' | 'restricted';
  occupancy_status: 'available' | 'occupied' | 'uncertain' | 'maintenance';
  display_state: SlotDisplayState;
  violation_active: boolean;
  polygon_coords: number[][];
  map_rect: {
    x?: number;
    y?: number;
    width?: number;
    height?: number;
  };
  camera_id?: number | null;
  is_active: boolean;
  last_vehicle_type?: string | null;
  last_tracker_id?: number | null;
  last_confidence?: number | null;
  last_is_simulated: boolean;
  last_updated_at?: string | null;
  active_reservation?: ActiveReservationBadge | null;
  authorized_vehicle_info?: string | null;
}

export interface Reservation {
  id: number;
  user_id: number;
  slot_id: number;
  slot_code?: string | null;
  zone?: string | null;
  vehicle_id?: number | null;
  vehicle_plate: string;
  start_time: string;
  end_time: string;
  status: 'pending' | 'confirmed' | 'active' | 'completed' | 'cancelled' | 'expired';
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SecurityEvent {
  id: number;
  event_type: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  status: 'open' | 'acknowledged' | 'investigating' | 'resolved' | 'dismissed';
  slot_id?: number | null;
  slot_code?: string | null;
  reservation_id?: number | null;
  video_source_id?: number | null;
  ai_session_id?: number | null;
  tracker_id?: number | null;
  vehicle_type?: string | null;
  ai_confidence: number;
  is_simulated: boolean;
  evidence_image_url?: string | null;
  description: string;
  dedup_key: string;
  acknowledged_by?: number | null;
  acknowledged_at?: string | null;
  resolved_by?: number | null;
  resolved_at?: string | null;
  resolution_notes?: string | null;
  occurred_at: string;
  created_at: string;
  updated_at: string;
}

export interface VideoSource {
  id: number;
  name: string;
  source_type: 'uploaded_file' | 'webcam' | 'simulated' | 'rtsp_future';
  source_uri_masked: string;
  status: 'idle' | 'running' | 'stopped' | 'error' | 'disconnected';
  fps_target: number;
  resolution_width: number;
  resolution_height: number;
  is_simulated: boolean;
  config_json: Record<string, unknown>;
  last_frame_at?: string | null;
  last_error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AISession {
  id: number;
  video_source_id: number;
  status: 'starting' | 'running' | 'stopping' | 'completed' | 'failed';
  model_name: string;
  device: string;
  is_simulated: boolean;
  frames_processed: number;
  vehicles_detected_total: number;
  events_emitted: number;
  avg_latency_ms: number;
  fps_actual: number;
  started_at: string;
  stopped_at?: string | null;
  last_heartbeat_at: string;
  error_message?: string | null;
}

export interface ParkingRule {
  id: number;
  name: string;
  rule_type: string;
  slot_id?: number | null;
  zone?: string | null;
  is_enabled: boolean;
  min_confidence: number;
  temporal_threshold_seconds: number;
  grace_period_minutes: number;
  severity: 'low' | 'medium' | 'high' | 'critical';
  params_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface NotificationItem {
  id: number;
  user_id?: number | null;
  target_role?: string | null;
  title: string;
  message: string;
  notification_type: 'reservation' | 'occupancy' | 'violation' | 'system';
  is_read: boolean;
  related_entity_type?: string | null;
  related_entity_id?: number | null;
  created_at: string;
}

export interface AnalyticsOverview {
  total_capacity: number;
  occupied_count: number;
  reserved_count: number;
  available_count: number;
  violation_count: number;
  uncertain_count: number;
  occupancy_percentage: number;
  total_reservations: number;
  active_reservations: number;
  total_violations: number;
  open_violations: number;
  average_parking_duration_minutes: number;
  peak_hour_label?: string | null;
  hourly_utilization: {
    hour_label: string;
    occupancy_events: number;
    occupied_count: number;
    reservations_count: number;
  }[];
  violation_breakdown: {
    event_type: string;
    count: number;
  }[];
  utilization_trends: {
    date_label: string;
    occupancy_events: number;
    reservations: number;
    violations: number;
  }[];
}

export interface SystemHealth {
  status: string;
  timestamp: string;
  database: { connected: boolean; error?: string | null };
  ai_service: {
    status: string;
    device?: string;
    active_sessions?: number;
    model_loaded?: boolean;
    error?: string;
  };
  running_sessions_in_db: number;
  websocket_clients: number;
}

export interface LiveEventMessage {
  event: string;
  timestamp?: string;
  payload: Record<string, unknown>;
}

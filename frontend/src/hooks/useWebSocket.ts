import { useEffect, useRef, useState } from 'react';
import { LiveEventMessage } from '../types';

export function useWebSocket(
  token: string | null,
  onMessage: (msg: LiveEventMessage) => void
): { connected: boolean; lastEvent: LiveEventMessage | null } {
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<LiveEventMessage | null>(null);
  const handlerRef = useRef(onMessage);
  handlerRef.current = onMessage;

  useEffect(() => {
    if (!token) {
      setConnected(false);
      return;
    }

    let ws: WebSocket | null = null;
    let reconnectTimer: number | undefined;
    let heartbeatTimer: number | undefined;
    let stopped = false;

    const resolveWsUrl = (): string => {
      const configured = import.meta.env.VITE_WS_URL as string | undefined;
      if (configured) {
        return `${configured}?token=${encodeURIComponent(token)}`;
      }
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      return `${protocol}//${window.location.host}/ws/live?token=${encodeURIComponent(token)}`;
    };

    const connect = () => {
      if (stopped) return;
      try {
        ws = new WebSocket(resolveWsUrl());
      } catch {
        setConnected(false);
        reconnectTimer = window.setTimeout(connect, 3000);
        return;
      }

      ws.onopen = () => {
        setConnected(true);
        heartbeatTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data) as LiveEventMessage;
          setLastEvent(parsed);
          handlerRef.current(parsed);
        } catch {
          // Ignore malformed keepalive packets
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (heartbeatTimer) window.clearInterval(heartbeatTimer);
        if (!stopped) {
          reconnectTimer = window.setTimeout(connect, 3000);
        }
      };

      ws.onerror = () => {
        setConnected(false);
      };
    };

    connect();

    return () => {
      stopped = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      if (heartbeatTimer) window.clearInterval(heartbeatTimer);
      if (ws && ws.readyState <= WebSocket.OPEN) {
        ws.close();
      }
    };
  }, [token]);

  return { connected, lastEvent };
}

import React from 'react';
import { Car, ShieldAlert } from 'lucide-react';
import { ParkingSlot } from '../../types';
import { SLOT_STATE_CONFIG, formatSlotType } from '../../utils/statusStyles';

interface ParkingMapCanvasProps {
  slots: ParkingSlot[];
  selectedSlotId: number | null;
  onSelectSlot: (slot: ParkingSlot) => void;
}

export const ParkingMapCanvas: React.FC<ParkingMapCanvasProps> = ({
  slots,
  selectedSlotId,
  onSelectSlot,
}) => {
  // Derive bounding canvas dynamically from configured slot map_rect values
  const maxX = Math.max(1000, ...slots.map((s) => (s.map_rect?.x ?? 0) + (s.map_rect?.width ?? 160) + 50));
  const maxY = Math.max(540, ...slots.map((s) => (s.map_rect?.y ?? 0) + (s.map_rect?.height ?? 145) + 50));

  return (
    <div className="card-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 className="text-sm font-bold text-slate-900">Interactive Lot Layout</h2>
          <p className="text-xs text-slate-500">
            Rendered dynamically from configured database coordinates. Click any bay to inspect or reserve.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs">
          {(['available', 'occupied', 'reserved', 'violation', 'uncertain'] as const).map((state) => (
            <span key={state} className="inline-flex items-center gap-1.5 text-slate-700 font-medium">
              <span className={`w-2.5 h-2.5 rounded-full ${SLOT_STATE_CONFIG[state].dot}`} />
              {SLOT_STATE_CONFIG[state].label}
            </span>
          ))}
        </div>
      </div>

      <div className="w-full overflow-x-auto bg-slate-100 rounded-xl border border-slate-200 p-3">
        <svg
          viewBox={`0 0 ${maxX} ${maxY}`}
          className="w-full min-w-[680px] h-auto select-none"
          role="img"
          aria-label="Live 2D Smart Parking Map"
        >
          {/* Lot pavement background */}
          <rect x={0} y={0} width={maxX} height={maxY} rx={14} fill="#e2e8f0" />

          {/* Driving aisle lane */}
          <rect x={25} y={220} width={maxX - 50} height={90} rx={8} fill="#cbd5e1" />
          <line
            x1={40}
            y1={265}
            x2={maxX - 40}
            y2={265}
            stroke="#94a3b8"
            strokeWidth={3}
            strokeDasharray="16 14"
          />
          <text
            x={maxX / 2}
            y={254}
            textAnchor="middle"
            fill="#475569"
            fontSize="13"
            fontWeight="700"
            letterSpacing="2"
          >
            MAIN DRIVING AISLE — NO STOPPING
          </text>

          {/* Configurable Parking Slot Bays */}
          {slots.map((slot, index) => {
            const x = slot.map_rect?.x ?? 50 + (index % 5) * 180;
            const y = slot.map_rect?.y ?? (index < 5 ? 50 : 335);
            const width = slot.map_rect?.width ?? 160;
            const height = slot.map_rect?.height ?? 145;

            const style = SLOT_STATE_CONFIG[slot.display_state] ?? SLOT_STATE_CONFIG.uncertain;
            const isSelected = slot.id === selectedSlotId;

            return (
              <g
                key={slot.id}
                onClick={() => onSelectSlot(slot)}
                className="cursor-pointer transition-opacity hover:opacity-95"
                data-testid={`map-slot-${slot.slot_code}`}
              >
                <rect
                  x={x}
                  y={y}
                  width={width}
                  height={height}
                  rx={10}
                  fill={style.fill}
                  stroke={isSelected ? '#0f172a' : style.stroke}
                  strokeWidth={isSelected ? 4 : 2.5}
                />

                {/* Slot Code & Type */}
                <text x={x + 12} y={y + 24} fontSize="16" fontWeight="800" fill="#0f172a">
                  {slot.slot_code}
                </text>
                <text x={x + width - 12} y={y + 24} textAnchor="end" fontSize="11" fontWeight="600" fill="#475569">
                  {formatSlotType(slot.slot_type)}
                </text>

                {/* Status Badge inside bay */}
                <rect
                  x={x + 12}
                  y={y + height - 34}
                  width={width - 24}
                  height={22}
                  rx={6}
                  fill={style.stroke}
                  fillOpacity={0.14}
                />
                <text
                  x={x + width / 2}
                  y={y + height - 19}
                  textAnchor="middle"
                  fontSize="11"
                  fontWeight="700"
                  fill="#0f172a"
                >
                  {style.label.toUpperCase()}
                </text>

                {/* Vehicle or Violation indicator */}
                {slot.display_state === 'occupied' && (
                  <g transform={`translate(${x + width / 2 - 14}, ${y + 50})`}>
                    <Car width={28} height={28} color="#dc2626" />
                  </g>
                )}
                {slot.display_state === 'violation' && (
                  <g transform={`translate(${x + width / 2 - 14}, ${y + 50})`}>
                    <ShieldAlert width={28} height={28} color="#ea580c" />
                  </g>
                )}
                {slot.authorized_vehicle_info && (
                  <text
                    x={x + width / 2}
                    y={y + 96}
                    textAnchor="middle"
                    fontSize="10.5"
                    fontWeight="600"
                    fill="#1e40af"
                  >
                    {slot.authorized_vehicle_info}
                  </text>
                )}
                {slot.last_is_simulated && slot.occupancy_status !== 'available' && (
                  <text x={x + 12} y={y + 42} fontSize="9.5" fontWeight="700" fill="#7c3aed">
                    [SIMULATED]
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};

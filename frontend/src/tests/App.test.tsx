import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ParkingMapCanvas } from '../components/parking/ParkingMapCanvas';
import { AuthProvider } from '../context/AuthContext';
import { LoginPage } from '../pages/LoginPage';
import { RegisterPage } from '../pages/RegisterPage';
import { DashboardPage } from '../pages/DashboardPage';
import { ReservationsPage } from '../pages/ReservationsPage';
import { api } from '../services/api';
import { ParkingSlot } from '../types';

const SAMPLE_SLOTS: ParkingSlot[] = [
  {
    id: 1,
    slot_code: 'A-01',
    zone: 'Zone A',
    slot_type: 'standard',
    occupancy_status: 'available',
    display_state: 'available',
    violation_active: false,
    polygon_coords: [[0.05, 0.12], [0.21, 0.12], [0.21, 0.36], [0.05, 0.36]],
    map_rect: { x: 50, y: 50, width: 160, height: 145 },
    is_active: true,
    last_is_simulated: false,
  },
  {
    id: 2,
    slot_code: 'A-02',
    zone: 'Zone A',
    slot_type: 'ev',
    occupancy_status: 'occupied',
    display_state: 'occupied',
    violation_active: false,
    polygon_coords: [[0.23, 0.12], [0.39, 0.12], [0.39, 0.36], [0.23, 0.36]],
    map_rect: { x: 230, y: 50, width: 160, height: 145 },
    is_active: true,
    last_is_simulated: false,
  },
  {
    id: 3,
    slot_code: 'R-01',
    zone: 'Restricted',
    slot_type: 'restricted',
    occupancy_status: 'occupied',
    display_state: 'violation',
    violation_active: true,
    polygon_coords: [[0.77, 0.62], [0.93, 0.62], [0.93, 0.88], [0.77, 0.88]],
    map_rect: { x: 770, y: 335, width: 160, height: 145 },
    is_active: true,
    last_is_simulated: true,
  },
];

describe('SmartPark AI Frontend Components', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('renders configurable 2D parking map and triggers slot selection', () => {
    const onSelect = vi.fn();
    render(
      <ParkingMapCanvas slots={SAMPLE_SLOTS} selectedSlotId={1} onSelectSlot={onSelect} />
    );
    expect(screen.getByText('A-01')).toBeInTheDocument();
    expect(screen.getByText('A-02')).toBeInTheDocument();
    expect(screen.getByText('R-01')).toBeInTheDocument();
    expect(screen.getByText('[SIMULATED]')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('map-slot-A-02'));
    expect(onSelect).toHaveBeenCalledWith(SAMPLE_SLOTS[1]);
  });

  it('handles login form API errors gracefully', async () => {
    vi.spyOn(api, 'post').mockRejectedValueOnce({
      isAxiosError: true,
      response: { data: { detail: 'Invalid email or password.' } },
      message: 'Request failed with status code 401',
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>
    );

    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: 'driver@smartpark.ai' },
    });
    fireEvent.change(screen.getByLabelText(/Password/i), {
      target: { value: 'wrongpass' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/Invalid email or password/i);
    });
  });

  it('validates registration password confirmation mismatch', async () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <RegisterPage />
        </MemoryRouter>
      </AuthProvider>
    );

    fireEvent.change(screen.getByLabelText(/Full Name/i), { target: { value: 'Alex Rivera' } });
    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: 'alex@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/Password \(min 8 chars\)/i), {
      target: { value: 'StrongPass123!' },
    });
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), {
      target: { value: 'Mismatch123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Register Account/i }));

    expect(screen.getByRole('alert')).toHaveTextContent(/Passwords do not match/i);
  });

  it('renders user dashboard stats from backend API', async () => {
    localStorage.setItem('smartpark_token', 'fake-jwt');
    localStorage.setItem(
      'smartpark_user',
      JSON.stringify({ id: 3, email: 'driver@smartpark.ai', full_name: 'Alex Rivera', role: 'user', is_active: true })
    );

    vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
      if (url === '/auth/me') {
        return { data: { id: 3, email: 'driver@smartpark.ai', full_name: 'Alex Rivera', role: 'user', is_active: true } };
      }
      if (url === '/slots') return { data: SAMPLE_SLOTS };
      if (url === '/reservations') return { data: [] };
      if (url === '/notifications') return { data: [] };
      if (url === '/vehicles') return { data: [] };
      return { data: [] };
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <DashboardPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Available Slots')).toBeInTheDocument();
      expect(screen.getByText('Out of 2 bookable bays')).toBeInTheDocument();
    });
  });

  it('submits reservation and surfaces backend conflict error cleanly', async () => {
    localStorage.setItem('smartpark_token', 'fake-jwt');
    localStorage.setItem(
      'smartpark_user',
      JSON.stringify({ id: 3, email: 'driver@smartpark.ai', full_name: 'Alex Rivera', role: 'user', is_active: true })
    );

    vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
      if (url === '/auth/me') {
        return { data: { id: 3, email: 'driver@smartpark.ai', full_name: 'Alex Rivera', role: 'user', is_active: true } };
      }
      if (url === '/slots') return { data: SAMPLE_SLOTS };
      if (url === '/vehicles') return { data: [] };
      if (url.startsWith('/reservations')) return { data: [] };
      return { data: [] };
    });
    vi.spyOn(api, 'post').mockRejectedValueOnce({
      isAxiosError: true,
      response: { data: { detail: 'Slot A-01 is already reserved.' } },
      message: 'Conflict',
    });

    render(
      <AuthProvider>
        <MemoryRouter>
          <ReservationsPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByLabelText(/License Plate/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/License Plate/i), {
      target: { value: 'TEST-999' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Confirm Reservation/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/already reserved/i);
    });
  });
});

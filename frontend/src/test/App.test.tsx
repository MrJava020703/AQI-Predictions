import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import AQIGauge from '../components/dashboard/AQIGauge';
import { DataBadge, ErrorBanner } from '../components/common/States';
import { getAqiMeta, compassDirection } from '../utils/aqi';

describe('CPCB AQI Utilities', () => {
  it('maps exact CPCB categories', () => {
    expect(getAqiMeta(35).label).toBe('Good');
    expect(getAqiMeta(75).label).toBe('Satisfactory');
    expect(getAqiMeta(150).label).toBe('Moderate');
    expect(getAqiMeta(250).label).toBe('Poor');
    expect(getAqiMeta(350).label).toBe('Very Poor');
    expect(getAqiMeta(450).label).toBe('Severe');
    expect(getAqiMeta(null).label).toBe('AQI unavailable');
  });

  it('converts wind degrees to compass directions', () => {
    expect(compassDirection(0)).toBe('N');
    expect(compassDirection(90)).toBe('E');
    expect(compassDirection(180)).toBe('S');
    expect(compassDirection(null)).toBe('—');
  });
});

describe('UI Components', () => {
  it('renders AQIGauge with valid value and category', () => {
    render(<AQIGauge aqi={168} />);
    expect(screen.getByText('168')).toBeInTheDocument();
    expect(screen.getByText('Moderate')).toBeInTheDocument();
  });

  it('renders AQIGauge safely when AQI is unavailable', () => {
    render(<AQIGauge aqi={null} />);
    expect(screen.getByText('—')).toBeInTheDocument();
    expect(screen.getByText('AQI unavailable')).toBeInTheDocument();
  });

  it('renders DataBadge variants', () => {
    render(<DataBadge kind="observed" />);
    expect(screen.getByText('Live Observed')).toBeInTheDocument();
  });

  it('renders ErrorBanner and handles retry click', () => {
    const onRetry = vi.fn();
    render(<ErrorBanner message="Network offline" onRetry={onRetry} />);
    expect(screen.getByText('Network offline')).toBeInTheDocument();
    screen.getByRole('button', { name: /try again/i }).click();
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { LocationInfo } from '../types/aqi';

const DEFAULT_LOCATION: LocationInfo = {
  name: 'New Delhi',
  state: 'Delhi',
  country: 'India',
  country_code: 'IN',
  latitude: 28.6139,
  longitude: 77.209,
  timezone: 'Asia/Kolkata',
};

interface AppContextValue {
  location: LocationInfo;
  setLocation: (loc: LocationInfo) => void;
  dark: boolean;
  toggleDark: () => void;
  refreshIntervalSec: number;
  setRefreshIntervalSec: (sec: number) => void;
  geolocate: () => Promise<string | null>;
  geoLoading: boolean;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [location, setLocationState] = useState<LocationInfo>(() => {
    try {
      const saved = localStorage.getItem('aerosense_location');
      return saved ? (JSON.parse(saved) as LocationInfo) : DEFAULT_LOCATION;
    } catch {
      return DEFAULT_LOCATION;
    }
  });

  const [dark, setDark] = useState<boolean>(() => {
    return localStorage.getItem('aerosense_theme') === 'dark';
  });

  const [refreshIntervalSec, setRefreshIntervalSec] = useState<number>(300);
  const [geoLoading, setGeoLoading] = useState<boolean>(false);

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add('dark');
      localStorage.setItem('aerosense_theme', 'dark');
    } else {
      root.classList.remove('dark');
      localStorage.setItem('aerosense_theme', 'light');
    }
  }, [dark]);

  const setLocation = useCallback((loc: LocationInfo) => {
    setLocationState(loc);
    try {
      localStorage.setItem('aerosense_location', JSON.stringify(loc));
    } catch {
      // ignore quota error
    }
  }, []);

  const toggleDark = useCallback(() => setDark((d) => !d), []);

  const geolocate = useCallback((): Promise<string | null> => {
    return new Promise((resolve) => {
      if (!navigator.geolocation) {
        resolve('Geolocation is not supported by your browser.');
        return;
      }
      setGeoLoading(true);
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const lat = Number(pos.coords.latitude.toFixed(4));
          const lon = Number(pos.coords.longitude.toFixed(4));
          setLocation({
            name: 'Your Location',
            state: `${lat.toFixed(2)}°, ${lon.toFixed(2)}°`,
            country: 'Detected via GPS',
            latitude: lat,
            longitude: lon,
          });
          setGeoLoading(false);
          resolve(null);
        },
        (err) => {
          setGeoLoading(false);
          resolve(err.message || 'Location permission denied.');
        },
        { enableHighAccuracy: true, timeout: 10000 }
      );
    });
  }, [setLocation]);

  return (
    <AppContext.Provider
      value={{
        location,
        setLocation,
        dark,
        toggleDark,
        refreshIntervalSec,
        setRefreshIntervalSec,
        geolocate,
        geoLoading,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}

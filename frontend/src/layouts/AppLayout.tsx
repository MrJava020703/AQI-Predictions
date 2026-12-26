import { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  BrainCircuit,
  GitCompare,
  HeartPulse,
  LayoutDashboard,
  Map,
  MapPin,
  Menu,
  Moon,
  Sun,
  Wind,
  X,
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import LocationSearchBar from '../components/common/LocationSearchBar';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/live', label: 'Live Monitoring', icon: Activity },
  { to: '/predictions', label: 'ML Forecast', icon: BrainCircuit },
  { to: '/analytics', label: 'Historical', icon: BarChart3 },
  { to: '/compare', label: 'Compare Cities', icon: GitCompare },
  { to: '/map', label: 'AQI Map', icon: Map },
  { to: '/health', label: 'Health Guide', icon: HeartPulse },
];

export default function AppLayout() {
  const { location, dark, toggleDark } = useApp();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-[#F5F8FA] text-slate-900 dark:bg-[#09131a] dark:text-slate-100">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-[1px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200/80 bg-white transition-transform duration-200 dark:border-slate-800/80 dark:bg-[#0c1820] lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200/80 px-5 dark:border-slate-800/80">
          <NavLink to="/" className="flex items-center gap-2.5" onClick={() => setSidebarOpen(false)}>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-primary text-white shadow-sm">
              <Wind className="h-5 w-5" />
            </div>
            <div>
              <div className="font-display text-[15px] font-extrabold tracking-tight text-slate-900 dark:text-white leading-tight">
                AeroSense <span className="text-brand-primary">AI</span>
              </div>
              <div className="text-[10px] font-medium text-slate-500 dark:text-slate-400">
                CPCB AQI Intelligence
              </div>
            </div>
          </NavLink>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 lg:hidden dark:hover:bg-slate-800"
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3 overflow-y-auto">
          <div className="px-3 pb-1.5 pt-2 eyebrow">Platform</div>
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? 'bg-brand-primary/10 text-brand-primary dark:bg-brand-primary/20 dark:text-teal-300'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100'
                }`
              }
            >
              <Icon className="h-[18px] w-[18px] shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-200/80 p-4 dark:border-slate-800/80">
          <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-900/60">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-700 dark:text-slate-300">
              <MapPin className="h-3.5 w-3.5 text-brand-primary" />
              Active Location
            </div>
            <div className="mt-1 truncate text-sm font-bold text-slate-900 dark:text-white">
              {location.name}
            </div>
            <div className="truncate text-[11px] text-slate-500 dark:text-slate-400">
              {location.latitude.toFixed(2)}°, {location.longitude.toFixed(2)}°
            </div>
          </div>
          <p className="mt-3 text-[10px] leading-relaxed text-slate-400">
            Standard: CPCB India National AQI<br />
            Data: Open-Meteo Air Quality (CAMS)
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-md dark:border-slate-800/80 dark:bg-[#0c1820]/90 lg:px-7">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>

          <div className="flex-1 min-w-0">
            <LocationSearchBar compact />
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleDark}
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-[#132530] dark:text-slate-300 dark:hover:bg-[#19303e]"
              aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}
              title={dark ? 'Switch to light mode' : 'Switch to dark mode'}
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {/* Page Container */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 lg:px-7 lg:py-7">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

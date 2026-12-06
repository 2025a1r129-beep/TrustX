import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Network,
  PackageSearch,
  Settings,
  ShieldAlert,
  UserCheck,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/reviews', label: 'Review Analysis', icon: Activity },
  { to: '/products', label: 'Product Intelligence', icon: PackageSearch },
  { to: '/reviewers', label: 'Reviewer Intelligence', icon: UserCheck },
  { to: '/network', label: 'Fraud Network Explorer', icon: Network },
  { to: '/investigations', label: 'Investigation Centre', icon: Bot },
  { to: '/analytics', label: 'Trust Score Analytics', icon: BarChart3 },
  { to: '/reports', label: 'Reports & History', icon: FileText },
  { to: '/admin', label: 'Admin Settings', icon: Settings },
];

export const AppLayout: React.FC<{ title: string; subtitle?: string; children: React.ReactNode }> = ({
  title,
  subtitle,
  children,
}) => {
  const { user, logout, demoOnly, setDemoOnly } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/auth');
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-navy-900/95 p-4 border-r border-slate-800/80">
      <div>
        <NavLink to="/" className="mb-6 flex items-center gap-2.5 px-2">
          <div className="gradient-accent flex h-9 w-9 items-center justify-center rounded-lg shadow-md shadow-purple-900/40">
            <ShieldAlert className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-wide text-white">TRUSTX AI</div>
            <div className="text-[10px] font-medium uppercase tracking-widest text-indigo-300">
              Fraud Intelligence
            </div>
          </div>
        </NavLink>

        <nav className="space-y-1">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-xs font-medium transition ${
                  isActive
                    ? 'bg-gradient-to-r from-accent-purple/25 to-accent-blue/20 text-white border border-indigo-500/40'
                    : 'text-slate-400 hover:bg-navy-800 hover:text-slate-200'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="space-y-3 border-t border-slate-800/80 pt-4">
        <label className="flex cursor-pointer items-center justify-between rounded-lg bg-navy-850 px-3 py-2 text-xs">
          <span className="text-slate-300">Demo Filter Only</span>
          <input
            type="checkbox"
            checked={demoOnly}
            onChange={(e) => setDemoOnly(e.target.checked)}
            className="h-4 w-4 accent-purple-500"
          />
        </label>

        {user && (
          <div className="rounded-lg bg-navy-850 p-3 text-xs">
            <div className="truncate font-semibold text-white">{user.full_name}</div>
            <div className="truncate text-[11px] text-slate-400">{user.email}</div>
            <div className="mt-1 inline-block rounded bg-indigo-500/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-indigo-300">
              {user.role}
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700/80 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-red-500/40 hover:bg-red-500/10 hover:text-red-300"
        >
          <LogOut className="h-3.5 w-3.5" /> Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-navy-950 text-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64">{sidebarContent}</div>
          <div className="flex-1 bg-black/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-800/80 bg-navy-950/90 px-4 py-3 backdrop-blur-md lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              className="rounded-lg border border-slate-800 p-2 text-slate-300 lg:hidden"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
            <div>
              <h1 className="text-base font-bold text-white lg:text-lg">{title}</h1>
              {subtitle && <p className="text-xs text-slate-400">{subtitle}</p>}
            </div>
          </div>
          <div className="hidden items-center gap-2 sm:flex">
            <span className="rounded-full border border-purple-500/30 bg-purple-500/10 px-2.5 py-1 text-[11px] font-medium text-purple-300">
              Explainable Multi-Signal Engine
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8">{children}</main>
      </div>
    </div>
  );
};

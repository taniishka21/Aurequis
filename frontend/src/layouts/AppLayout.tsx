import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  BookOpen,
  BrainCircuit,
  Database,
  FileSearch,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Scale,
  Settings,
  ShieldAlert,
  TrendingUp,
  Wallet,
  X,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useResearch } from '../hooks/useResearch';
import { Badge } from '../components/ui';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Research Dashboard', icon: LayoutDashboard },
  { to: '/analysis', label: 'Stock Analysis', icon: TrendingUp },
  { to: '/data', label: 'Market Data Explorer', icon: Database },
  { to: '/models', label: 'Model Comparison', icon: Scale },
  { to: '/explainability', label: 'Explainable AI', icon: BrainCircuit },
  { to: '/risk', label: 'Risk Analytics', icon: ShieldAlert },
  { to: '/backtesting', label: 'Historical Backtest', icon: History },
  { to: '/paper-trading', label: 'Paper Trading', icon: Wallet },
  { to: '/registry', label: 'Model Registry', icon: BookOpen },
  { to: '/audit', label: 'Audit Logs', icon: FileSearch },
  { to: '/settings', label: 'Settings & About', icon: Settings },
];

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const { selectedDataset, selectedSymbol, toasts, dismissToast } = useResearch();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/auth');
  };

  return (
    <div className="flex min-h-screen bg-[#070B12] text-slate-100">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Persistent Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r border-slate-800/90 bg-[#0A0F18] transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-slate-800/90 px-4">
          <NavLink to="/" className="flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded border border-emerald-500/40 bg-emerald-500/10">
              <Activity className="h-4 w-4 text-emerald-400" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-widest text-white">AUREQIS</div>
              <div className="text-[10px] tracking-wider text-slate-400">QUANT RESEARCH</div>
            </div>
          </NavLink>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="text-slate-400 hover:text-white lg:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded px-3 py-2 text-xs font-medium transition-colors ${
                  isActive
                    ? 'border border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                    : 'border border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800/90 p-3 text-[11px] text-slate-500">
          <div className="flex items-center gap-1.5 font-medium text-slate-400">
            <BarChart3 className="h-3.5 w-3.5 text-emerald-400" />
            <span>VIT Pune • CodeSmith</span>
          </div>
          <div className="mt-1 text-[10px] text-slate-500">
            Academic EDI Research Prototype
          </div>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-slate-800/90 bg-[#0A0F18]/95 px-4 backdrop-blur">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded border border-slate-800 p-1.5 text-slate-400 hover:text-white lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="warning">RESEARCH PROTOTYPE</Badge>
              {selectedSymbol ? (
                <Badge variant="info">
                  ACTIVE SYMBOL: <span className="font-mono">{selectedSymbol}</span>
                </Badge>
              ) : (
                <Badge variant="neutral">NO SYMBOL SELECTED</Badge>
              )}
              {selectedDataset?.is_sample && (
                <Badge variant="warning">SAMPLE / ILLUSTRATIVE DATA</Badge>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3">
            {user ? (
              <>
                <div className="hidden text-right sm:block">
                  <div className="text-xs font-medium text-slate-200">{user.full_name}</div>
                  <div className="text-[10px] text-slate-400">{user.email}</div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 rounded border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-700 hover:text-white"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Sign Out</span>
                </button>
              </>
            ) : (
              <NavLink
                to="/auth"
                className="rounded border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20"
              >
                Sign In
              </NavLink>
            )}
          </div>
        </header>

        {/* Toast Notifications */}
        {toasts.length > 0 && (
          <div className="fixed bottom-4 right-4 z-50 flex max-w-sm flex-col gap-2">
            {toasts.map((t) => (
              <div
                key={t.id}
                onClick={() => dismissToast(t.id)}
                className={`cursor-pointer rounded border px-3.5 py-2.5 text-xs shadow-lg ${
                  t.type === 'success'
                    ? 'border-emerald-500/40 bg-emerald-950/90 text-emerald-200'
                    : t.type === 'error'
                      ? 'border-red-500/40 bg-red-950/90 text-red-200'
                      : t.type === 'warning'
                        ? 'border-amber-500/40 bg-amber-950/90 text-amber-200'
                        : 'border-blue-500/40 bg-blue-950/90 text-blue-200'
                }`}
              >
                {t.message}
              </div>
            ))}
          </div>
        )}

        <main className="flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};

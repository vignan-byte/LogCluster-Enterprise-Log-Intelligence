import React, { useEffect, useState } from 'react';
import { X, ShieldCheck, KeyRound, UserPlus, LogIn, LogOut, Sparkles, Lock } from 'lucide-react';
import { api, AuthStatusResponse, AuthUser } from '../services/api';

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentUser: AuthUser | null;
  authStatus: AuthStatusResponse | null;
  onAuthChange: (user: AuthUser | null) => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({
  isOpen,
  onClose,
  currentUser,
  authStatus,
  onAuthChange,
}) => {
  const [tab, setTab] = useState<'login' | 'register' | 'bootstrap'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setError(null);
    setInfo(null);
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const adminNeeded = authStatus && !authStatus.admin_initialized;
  const demoEnabled = authStatus?.demo_mode_enabled ?? true;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      let res;
      if (tab === 'login') {
        res = await api.authLogin(email.trim(), password);
      } else if (tab === 'register') {
        res = await api.authRegister(email.trim(), password, fullName.trim() || 'Analyst User');
      } else {
        res = await api.authBootstrapAdmin(email.trim(), password, fullName.trim() || 'Platform Admin');
      }
      onAuthChange(res.user);
      setPassword('');
      onClose();
    } catch (err: any) {
      setError(err?.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  const handleDemoSession = async (role: 'ANALYST' | 'VIEWER') => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.authDemoSession(role);
      onAuthChange(res.user);
      onClose();
    } catch (err: any) {
      setError(err?.message || 'Demo session unavailable');
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = async () => {
    setLoading(true);
    setError(null);
    try {
      await api.authLogout();
      onAuthChange(null);
      setInfo('Signed out cleanly and revoked token.');
    } catch (err: any) {
      setError(err?.message || 'Logout failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Workspace Authentication and Access Control"
    >
      <div className="bg-slate-900 border border-slate-700 rounded-xl w-full max-w-md shadow-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between bg-slate-950/60">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="w-5 h-5 text-emerald-400" />
            <div>
              <h2 className="text-sm font-bold text-slate-100">Access Control &amp; Identity</h2>
              <p className="text-[11px] text-slate-400">JWT + Role-Based Workspace Isolation (V6.2.0)</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Authentication Modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          {currentUser && (
            <div className="p-3.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="text-xs font-semibold text-emerald-300 truncate">{currentUser.email}</div>
                <div className="text-[11px] text-slate-300 mt-0.5 flex items-center gap-2">
                  <span className="px-1.5 py-0.5 rounded bg-slate-800 border border-slate-700 text-[10px] font-mono uppercase">
                    {currentUser.role}
                  </span>
                  {currentUser.is_demo && (
                    <span className="text-[10px] text-amber-300">Academic Sandbox</span>
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                disabled={loading}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-600/20 hover:bg-rose-600/30 text-rose-300 border border-rose-500/30 text-xs font-medium shrink-0"
              >
                <LogOut className="w-3.5 h-3.5" />
                Sign Out
              </button>
            </div>
          )}

          <div className="flex gap-1 p-1 bg-slate-950 rounded-lg border border-slate-800 text-xs font-medium">
            <button
              type="button"
              onClick={() => setTab('login')}
              className={`flex-1 py-1.5 rounded-md flex items-center justify-center gap-1.5 ${
                tab === 'login' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <LogIn className="w-3.5 h-3.5" /> Sign In
            </button>
            <button
              type="button"
              onClick={() => setTab('register')}
              className={`flex-1 py-1.5 rounded-md flex items-center justify-center gap-1.5 ${
                tab === 'register' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <UserPlus className="w-3.5 h-3.5" /> Register
            </button>
            {adminNeeded && (
              <button
                type="button"
                onClick={() => setTab('bootstrap')}
                className={`flex-1 py-1.5 rounded-md flex items-center justify-center gap-1.5 ${
                  tab === 'bootstrap' ? 'bg-amber-600 text-white' : 'text-amber-400 hover:text-amber-200'
                }`}
              >
                <Lock className="w-3.5 h-3.5" /> Admin Setup
              </button>
            )}
          </div>

          {error && (
            <div className="p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
              {error}
            </div>
          )}
          {info && (
            <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300">
              {info}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3">
            {tab !== 'login' && (
              <div>
                <label className="block text-xs text-slate-300 mb-1">Full Name</label>
                <input
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Alex Rivera"
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100 focus:outline-none focus:border-indigo-500"
                />
              </div>
            )}
            <div>
              <label className="block text-xs text-slate-300 mb-1">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@example.org"
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100 focus:outline-none focus:border-indigo-500"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100 focus:outline-none focus:border-indigo-500"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
            >
              {loading
                ? 'Authenticating...'
                : tab === 'login'
                ? 'Sign In'
                : tab === 'register'
                ? 'Create Analyst Account'
                : 'Initialize Workspace Admin'}
            </button>
          </form>

          {demoEnabled && (
            <div className="pt-3 border-t border-slate-800 space-y-2">
              <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-400">
                <Sparkles className="w-3.5 h-3.5 text-amber-400" />
                Controlled Academic Demo Sandbox (Non-Admin Only)
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => handleDemoSession('ANALYST')}
                  disabled={loading}
                  className="py-2 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-200 flex items-center justify-center gap-1.5"
                >
                  <KeyRound className="w-3.5 h-3.5 text-indigo-400" />
                  Demo Analyst
                </button>
                <button
                  type="button"
                  onClick={() => handleDemoSession('VIEWER')}
                  disabled={loading}
                  className="py-2 px-3 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-300 flex items-center justify-center gap-1.5"
                >
                  <ShieldCheck className="w-3.5 h-3.5 text-slate-400" />
                  Demo Viewer
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

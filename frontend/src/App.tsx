import React, { useEffect, useState } from 'react';
import { Building2, Moon, Shield, Sun, Truck, UserCheck, Users } from 'lucide-react';
import { AdminDashboard } from './components/AdminDashboard';
import { AgentActivityDrawer } from './components/AgentActivityDrawer';
import { ResidentPortal } from './components/ResidentPortal';
import { SecurityPWA } from './components/SecurityPWA';
import { VendorPortal } from './components/VendorPortal';
import { AgentEvent, CaseBundle, MoveCase } from './types';

export default function App() {
  const [dark, setDark] = useState(false);
  const [persona, setPersona] = useState<'resident' | 'admin' | 'security' | 'vendor'>('resident');
  const [lang, setLang] = useState<'en' | 'kn' | 'hi'>('en');
  const [cases, setCases] = useState<MoveCase[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>('');
  const [bundle, setBundle] = useState<CaseBundle | null>(null);
  const [events, setEvents] = useState<AgentEvent[]>([]);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  const fetchCases = async () => {
    const res = await fetch('/api/cases');
    const list: MoveCase[] = await res.json();
    setCases(list);
    if (!selectedCaseId && list.length > 0) {
      setSelectedCaseId(list[0].id);
    }
  };

  const fetchCaseBundle = async (id: string) => {
    if (!id) return;
    const res = await fetch(`/api/cases/${id}`);
    if (res.ok) {
      setBundle(await res.json());
    }
  };

  useEffect(() => {
    fetchCases();
  }, []);

  useEffect(() => {
    if (!selectedCaseId) return;
    setEvents([]);
    fetchCaseBundle(selectedCaseId);

    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${window.location.host}/api/ws/cases/${selectedCaseId}`);
    ws.onmessage = (msg) => {
      const ev: AgentEvent = JSON.parse(msg.data);
      setEvents((prev) => [...prev, ev]);
    };
    return () => ws.close();
  }, [selectedCaseId]);

  const refreshAll = async () => {
    await fetchCases();
    if (selectedCaseId) await fetchCaseBundle(selectedCaseId);
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <header className="sticky top-0 z-30 border-b border-slate-200 dark:border-slate-800 bg-white/85 dark:bg-slate-900/85 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-indigo-600 text-white">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-display font-bold text-base leading-tight">MoveEase</h1>
              <p className="text-[11px] text-slate-500">Prestige Emerald Bay • Bengaluru (600 Units)</p>
            </div>
          </div>

          <nav className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-xl text-xs font-medium">
            <button
              onClick={() => setPersona('resident')}
              className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 ${
                persona === 'resident' ? 'bg-white dark:bg-slate-900 shadow-sm text-indigo-600' : ''
              }`}
            >
              <Users className="w-3.5 h-3.5" /> Resident
            </button>
            <button
              onClick={() => setPersona('admin')}
              className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 ${
                persona === 'admin' ? 'bg-white dark:bg-slate-900 shadow-sm text-indigo-600' : ''
              }`}
            >
              <UserCheck className="w-3.5 h-3.5" /> Estate Admin
            </button>
            <button
              onClick={() => setPersona('security')}
              className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 ${
                persona === 'security' ? 'bg-white dark:bg-slate-900 shadow-sm text-indigo-600' : ''
              }`}
            >
              <Shield className="w-3.5 h-3.5" /> Security PWA
            </button>
            <button
              onClick={() => setPersona('vendor')}
              className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 ${
                persona === 'vendor' ? 'bg-white dark:bg-slate-900 shadow-sm text-indigo-600' : ''
              }`}
            >
              <Truck className="w-3.5 h-3.5" /> Mover Link
            </button>
          </nav>

          <div className="flex items-center gap-2">
            {cases.length > 0 && (
              <select
                value={selectedCaseId}
                onChange={(e) => setSelectedCaseId(e.target.value)}
                className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-xs"
              >
                {cases.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.resident_name} ({c.unit_number} • {c.move_type})
                  </option>
                ))}
              </select>
            )}

            <select
              value={lang}
              onChange={(e) => setLang(e.target.value as any)}
              className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2 py-1.5 text-xs"
              aria-label="Language"
            >
              <option value="en">EN</option>
              <option value="kn">ಕನ್ನಡ</option>
              <option value="hi">हिंदी</option>
            </select>

            <button
              onClick={() => setDark(!dark)}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8">
          {persona === 'resident' && bundle && (
            <ResidentPortal bundle={bundle} lang={lang} onRefresh={refreshAll} />
          )}
          {persona === 'admin' && (
            <AdminDashboard
              onSelectCase={(id) => {
                setSelectedCaseId(id);
                setPersona('resident');
              }}
              onRefreshParent={refreshAll}
            />
          )}
          {persona === 'security' && (
            <SecurityPWA defaultToken={bundle?.gate_passes?.[0]?.qr_token || ''} onRefreshParent={refreshAll} />
          )}
          {persona === 'vendor' && bundle && <VendorPortal bundle={bundle} />}
        </div>

        <aside className="lg:col-span-4">
          <AgentActivityDrawer events={events} />
        </aside>
      </main>
    </div>
  );
}

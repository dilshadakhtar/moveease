import React, { useState } from 'react';
import { LogIn, LogOut, QrCode, ShieldCheck, ShieldX } from 'lucide-react';

interface Props {
  defaultToken?: string;
  onRefreshParent: () => void;
}

export const SecurityPWA: React.FC<Props> = ({ defaultToken = '', onRefreshParent }) => {
  const [token, setToken] = useState(defaultToken);
  const [scanResult, setScanResult] = useState<any>(null);

  const handleScan = async (scanAction: 'verify_only' | 'entry' | 'exit') => {
    if (!token.trim()) return;
    const res = await fetch('/api/security/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        qr_token: token.trim(),
        scan_action: scanAction,
        guard_name: 'Gate 2 Supervisor Ramesh',
      }),
    });
    setScanResult(await res.json());
    onRefreshParent();
  };

  return (
    <div className="max-w-lg mx-auto space-y-5">
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
        <div className="flex items-center gap-2.5 mb-4">
          <QrCode className="w-6 h-6 text-indigo-600" />
          <div>
            <h2 className="font-display font-bold text-lg">Gate Security Scanner (Mobile PWA)</h2>
            <p className="text-xs text-slate-500">Gate 2 Commercial & Shifting Bay Verification</p>
          </div>
        </div>

        <input
          type="text"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Scan or paste QR Token (e.g. PEB-QR-A1204-...)"
          className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-4 py-3.5 text-base font-mono mb-4"
        />

        <div className="grid grid-cols-3 gap-2.5">
          <button
            onClick={() => handleScan('verify_only')}
            className="py-3.5 rounded-xl bg-slate-800 text-white font-semibold text-sm"
          >
            Verify QR
          </button>
          <button
            onClick={() => handleScan('entry')}
            className="py-3.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm inline-flex items-center justify-center gap-1.5"
          >
            <LogIn className="w-4 h-4" /> Log Entry
          </button>
          <button
            onClick={() => handleScan('exit')}
            className="py-3.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm inline-flex items-center justify-center gap-1.5"
          >
            <LogOut className="w-4 h-4" /> Log Exit
          </button>
        </div>
      </div>

      {scanResult && (
        <div
          className={`rounded-2xl p-6 text-white shadow-lg ${
            scanResult.cleared ? 'bg-emerald-600' : 'bg-rose-600'
          }`}
        >
          <div className="flex items-center gap-3 mb-3">
            {scanResult.cleared ? <ShieldCheck className="w-9 h-9" /> : <ShieldX className="w-9 h-9" />}
            <div>
              <div className="text-xs uppercase tracking-wider opacity-85">Gate Decision</div>
              <div className="font-display text-2xl font-bold">
                {scanResult.cleared ? 'CLEARED FOR SHIFTING' : 'HOLD — DO NOT ALLOW'}
              </div>
            </div>
          </div>

          {scanResult.cleared ? (
            <div className="space-y-1.5 text-sm bg-black/15 rounded-xl p-4">
              <div><strong>Resident:</strong> {scanResult.resident_name} ({scanResult.unit})</div>
              <div><strong>Mover:</strong> {scanResult.mover_company} • {scanResult.vehicle_number}</div>
              <div><strong>Valid Window:</strong> {scanResult.valid_window}</div>
              <div><strong>Status:</strong> {scanResult.gp_status}</div>
              {scanResult.entry_logged_at && <div><strong>Entry Time:</strong> {scanResult.entry_logged_at}</div>}
              {scanResult.exit_logged_at && <div><strong>Exit Time:</strong> {scanResult.exit_logged_at}</div>}
            </div>
          ) : (
            <p className="text-sm bg-black/15 rounded-xl p-4">{scanResult.reason}</p>
          )}
        </div>
      )}
    </div>
  );
};

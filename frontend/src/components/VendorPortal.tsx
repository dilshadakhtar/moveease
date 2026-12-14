import React from 'react';
import { Truck, Users, ShieldCheck } from 'lucide-react';
import { CaseBundle } from '../types';

interface Props {
  bundle: CaseBundle;
}

export const VendorPortal: React.FC<Props> = ({ bundle }) => {
  const gp = bundle.gate_passes[0];
  const booking = bundle.bookings[0];

  return (
    <div className="max-w-2xl mx-auto rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-5">
      <div className="flex items-center gap-3">
        <div className="p-2.5 rounded-xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600">
          <Truck className="w-6 h-6" />
        </div>
        <div>
          <h2 className="font-display font-bold text-lg">Packers & Movers Limited-Access Pass</h2>
          <p className="text-xs text-slate-500">
            {bundle.case.tower} — {bundle.case.unit_number} • Prestige Emerald Bay, Bengaluru
          </p>
        </div>
      </div>

      {gp ? (
        <>
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 grid grid-cols-2 gap-3 text-xs">
            <div>
              <span className="text-slate-500 block">Gate Pass Token</span>
              <strong className="font-mono text-sm">{gp.qr_token}</strong>
            </div>
            <div>
              <span className="text-slate-500 block">Loading Bay & Lift</span>
              <strong>{booking ? `${booking.slot_label} (${booking.parking_bay})` : '09:00 AM - 06:00 PM'}</strong>
            </div>
            <div>
              <span className="text-slate-500 block">Approved Vehicle</span>
              <strong>{gp.vehicle_number}</strong>
            </div>
            <div>
              <span className="text-slate-500 block">Entry Gate</span>
              <strong>Gate 2 (Commercial Bay, Max 14ft truck)</strong>
            </div>
          </div>

          <div>
            <h3 className="font-semibold text-sm flex items-center gap-1.5 mb-2">
              <Users className="w-4 h-4 text-indigo-600" /> Pre-Cleared Mover Crew ({gp.mover_staff?.length || 0})
            </h3>
            <div className="divide-y divide-slate-100 dark:divide-slate-800 border border-slate-200 dark:border-slate-800 rounded-xl">
              {gp.mover_staff?.map((st: any, i: number) => (
                <div key={i} className="p-3 flex items-center justify-between text-xs">
                  <span className="font-medium">{st.name} ({st.role})</span>
                  <span className="font-mono text-slate-500">ID Ending: ****{st.id_last4}</span>
                </div>
              ))}
            </div>
          </div>
        </>
      ) : (
        <p className="text-sm text-slate-500">
          Vendor gate pass will appear here once Admin clearance & Service Lift slot confirmation complete.
        </p>
      )}

      <div className="p-3.5 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/30 text-xs text-slate-700 dark:text-slate-300 flex items-start gap-2">
        <ShieldCheck className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
        <span>
          <strong>Society Rules (BYLAW-4.1 & 4.3):</strong> Use padded Service Lift only. Shifting stops strictly at
          06:00 PM. Deposit crew IDs at Gate 2 Security.
        </span>
      </div>
    </div>
  );
};

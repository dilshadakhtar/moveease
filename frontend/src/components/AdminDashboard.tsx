import React, { useEffect, useState } from 'react';
import { CheckCircle, Clock, ShieldAlert, TrendingDown, XCircle } from 'lucide-react';

interface Props {
  onSelectCase: (caseId: string) => void;
  onRefreshParent: () => void;
}

export const AdminDashboard: React.FC<Props> = ({ onSelectCase, onRefreshParent }) => {
  const [data, setData] = useState<any>(null);

  const loadDashboard = async () => {
    const res = await fetch('/api/admin/dashboard');
    setData(await res.json());
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleDecision = async (approvalId: string, decision: 'approved' | 'rejected') => {
    await fetch(`/api/admin/approvals/${approvalId}/decide`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        decision,
        decided_by: 'Estate Manager Ananya Rao',
        note: decision === 'approved' ? 'Verified & cleared via Command Center' : 'Rejected due to policy discrepancy',
      }),
    });
    await loadDashboard();
    onRefreshParent();
  };

  if (!data) return <div className="p-8 text-sm text-slate-500">Loading Estate Command Center...</div>;

  const { kpis, cases, pending_approvals, lift_bookings } = data;
  const columns = ['DOCS_PENDING', 'BLOCKED', 'ESCALATED', 'APPROVAL', 'SCHEDULED', 'SETTLEMENT_APPROVAL', 'COMPLETED'];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="text-xs text-slate-500">Active Moves</div>
          <div className="text-2xl font-display font-bold mt-1">{kpis.total_active_cases}</div>
          <div className="text-xs text-indigo-600 mt-1">{kpis.moves_scheduled} scheduled / in-progress</div>
        </div>
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="text-xs text-slate-500">Pending HITL Approvals</div>
          <div className="text-2xl font-display font-bold mt-1 text-amber-600">{kpis.pending_approvals}</div>
          <div className="text-xs text-slate-500 mt-1">Mandatory human gate</div>
        </div>
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="text-xs text-slate-500">Blocked / Risk Flags</div>
          <div className="text-2xl font-display font-bold mt-1 text-rose-600">{kpis.blocked_or_escalated}</div>
          <div className="text-xs text-slate-500 mt-1">SLA timer active</div>
        </div>
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <TrendingDown className="w-3.5 h-3.5 text-emerald-600" /> Time-to-Clearance
          </div>
          <div className="text-2xl font-display font-bold mt-1 text-emerald-600">{kpis.avg_clearance_minutes} mins</div>
          <div className="text-xs text-slate-500 mt-1">Down from {kpis.manual_baseline_days} days manual</div>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
        <h3 className="font-display font-semibold text-base flex items-center gap-2 mb-4">
          <ShieldAlert className="w-5 h-5 text-amber-600" /> Human-in-the-Loop Approval Inbox ({pending_approvals.length})
        </h3>
        {pending_approvals.length === 0 ? (
          <p className="text-sm text-slate-500">All HITL approval gates are clear.</p>
        ) : (
          <div className="space-y-3">
            {pending_approvals.map((apr: any) => (
              <div
                key={apr.id}
                className="p-4 rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50/40 dark:bg-amber-950/20 flex flex-col md:flex-row md:items-center justify-between gap-4"
              >
                <div>
                  <span className="text-[11px] uppercase font-mono px-2 py-0.5 rounded bg-amber-200/70 text-amber-900">
                    {apr.gate_type}
                  </span>
                  <h4 className="font-semibold text-sm mt-1">{apr.title}</h4>
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-0.5">{apr.summary}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    onClick={() => onSelectCase(apr.case_id)}
                    className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-medium"
                  >
                    Inspect Case
                  </button>
                  <button
                    onClick={() => handleDecision(apr.id, 'approved')}
                    className="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium inline-flex items-center gap-1"
                  >
                    <CheckCircle className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    onClick={() => handleDecision(apr.id, 'rejected')}
                    className="px-3.5 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-medium inline-flex items-center gap-1"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
        <h3 className="font-display font-semibold text-base mb-4">Community Move Lifecycle Board</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {columns.map((st) => {
            const items = cases.filter((c: any) => c.state === st);
            return (
              <div key={st} className="rounded-xl bg-slate-50 dark:bg-slate-950 p-3 border border-slate-200/70 dark:border-slate-800">
                <div className="flex items-center justify-between text-xs font-semibold mb-2.5">
                  <span>{st}</span>
                  <span className="px-2 py-0.5 rounded-full bg-slate-200 dark:bg-slate-800">{items.length}</span>
                </div>
                <div className="space-y-2">
                  {items.map((c: any) => (
                    <button
                      key={c.id}
                      onClick={() => onSelectCase(c.id)}
                      className="w-full text-left p-3 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-indigo-500 transition shadow-sm"
                    >
                      <div className="font-semibold text-xs">{c.resident_name}</div>
                      <div className="text-[11px] text-slate-500">
                        {c.tower} • {c.unit_number} ({c.move_type})
                      </div>
                      <div className="text-[11px] text-indigo-600 mt-1 flex items-center gap-1">
                        <Clock className="w-3 h-3" /> {c.target_date}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
        <h3 className="font-display font-semibold text-base mb-3">Confirmed Service Lift & Loading Bay Allocations</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          {lift_bookings.map((b: any) => (
            <div key={b.id} className="p-3 rounded-xl bg-indigo-50/70 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-900">
              <div className="font-semibold">{b.booking_date} • {b.slot_label}</div>
              <div className="text-slate-600 dark:text-slate-300 mt-0.5">{b.tower} • {b.parking_bay}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

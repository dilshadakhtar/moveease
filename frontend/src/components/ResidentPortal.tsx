import React, { useState } from 'react';
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Download,
  FileUp,
  MessageSquare,
  Mic,
  QrCode,
  Send,
  Sparkles,
} from 'lucide-react';
import { TRANSLATIONS } from '../i18n/translations';
import { CaseBundle } from '../types';

interface Props {
  bundle: CaseBundle;
  lang: string;
  onRefresh: () => void;
}

const PROGRESS_MAP: Record<string, number> = {
  INITIATED: 15,
  DOCS_PENDING: 30,
  BLOCKED: 35,
  VERIFICATION: 50,
  ESCALATED: 55,
  APPROVAL: 70,
  SCHEDULED: 85,
  IN_PROGRESS: 92,
  INSPECTION_PENDING: 75,
  SETTLEMENT_APPROVAL: 88,
  COMPLETED: 100,
};

export const ResidentPortal: React.FC<Props> = ({ bundle, lang, onRefresh }) => {
  const { case: c, documents, bookings, gate_passes, financials, inspections } = bundle;
  const t = TRANSLATIONS[lang] || TRANSLATIONS.en;

  const [docType, setDocType] = useState('police_verification');
  const [ocrPreset, setOcrPreset] = useState('');
  const [uploading, setUploading] = useState(false);

  const [slotDate, setSlotDate] = useState(c.target_date);
  const [slotInfo, setSlotInfo] = useState<any>(null);

  const [chatInput, setChatInput] = useState('');
  const [chatMessages, setChatMessages] = useState<Array<{ role: string; text: string; citations?: any[] }>>([
    {
      role: 'assistant',
      text: 'Namaskara! I am your MoveEase Concierge. Ask me about Bengaluru shift timings, documents, BESCOM transfer, or Sunday rules.',
    },
  ]);
  const [chatLoading, setChatLoading] = useState(false);

  const progress = PROGRESS_MAP[c.state] ?? 25;

  const handleUploadDoc = async () => {
    setUploading(true);
    try {
      const form = new FormData();
      form.append('doc_type', docType);
      form.append(
        'simulated_ocr_text',
        ocrPreset ||
          `Verified ${docType} for ${c.resident_name}, Unit ${c.tower}-${c.unit_number}, Bengaluru. Valid Until: 2027-11-30. ID Ref: 9812-4410-7723.`
      );
      await fetch(`/api/cases/${c.id}/documents`, { method: 'POST', body: form });
      setOcrPreset('');
      onRefresh();
    } finally {
      setUploading(false);
    }
  };

  const handleCheckSlots = async () => {
    const res = await fetch(`/api/slots?tower=${encodeURIComponent(c.tower)}&target_date=${slotDate}`);
    setSlotInfo(await res.json());
  };

  const handleBookSlot = async (slotId: string) => {
    await fetch(`/api/cases/${c.id}/book-slot`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ booking_date: slotDate, slot_id: slotId }),
    });
    onRefresh();
  };

  const handleSendChat = async (overrideMsg?: string) => {
    const msg = (overrideMsg ?? chatInput).trim();
    if (!msg) return;
    setChatMessages((prev) => [...prev, { role: 'user', text: msg }]);
    setChatInput('');
    setChatLoading(true);
    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_id: c.id, message: msg, language: lang }),
      });
      const data = await res.json();
      setChatMessages((prev) => [...prev, { role: 'assistant', text: data.reply, citations: data.citations }]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleVoiceInput = () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Web Speech API is not supported in this browser.');
      return;
    }
    const recognition = new SpeechRecognition();
    recognition.lang = lang === 'kn' ? 'kn-IN' : lang === 'hi' ? 'hi-IN' : 'en-IN';
    recognition.onresult = (event: any) => {
      const transcript = event.results[0][0].transcript;
      setChatInput(transcript);
    };
    recognition.start();
  };

  const handleDispute = async (inspId: string) => {
    await fetch(`/api/inspections/${inspId}/dispute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dispute_note: 'Minor wall mark existed before move-in; requesting Estate Manager review.' }),
    });
    onRefresh();
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-700 text-white p-6 shadow-md flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div>
          <span className="inline-block text-xs uppercase tracking-wider bg-white/20 px-3 py-1 rounded-full mb-2">
            {c.move_type === 'move_in' ? 'Move-In Journey' : 'Move-Out Settlement'} • {c.tower} — {c.unit_number}
          </span>
          <h2 className="font-display text-2xl md:text-3xl font-bold">
            {c.move_type === 'move_in' ? t.welcome : t.moveOutHero}, {c.resident_name} 👋
          </h2>
          <p className="text-indigo-100 text-sm mt-1">
            Target Date: <strong>{c.target_date}</strong> • Current Stage: <strong>{c.state}</strong>
          </p>
        </div>

        <div className="flex items-center gap-4 bg-white/10 backdrop-blur rounded-2xl p-4">
          <div className="relative w-16 h-16 flex items-center justify-center">
            <svg className="w-16 h-16 -rotate-90" viewBox="0 0 36 36">
              <path
                className="text-white/25"
                strokeWidth="3.5"
                stroke="currentColor"
                fill="none"
                d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
              />
              <path
                className="text-emerald-300"
                strokeDasharray={`${progress}, 100`}
                strokeWidth="3.5"
                strokeLinecap="round"
                stroke="currentColor"
                fill="none"
                d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
              />
            </svg>
            <span className="absolute text-sm font-bold">{progress}%</span>
          </div>
          <div className="text-xs">
            <div className="font-semibold text-sm">Clearance Progress</div>
            <div className="text-indigo-100">Est. time: ~14 mins (vs 3.5 days manual)</div>
          </div>
        </div>
      </div>

      <div
        className={`rounded-2xl p-5 border ${
          c.blocking_reason
            ? 'bg-amber-50/90 dark:bg-amber-950/40 border-amber-300 dark:border-amber-800'
            : 'bg-emerald-50/80 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800'
        }`}
      >
        <div className="flex items-start gap-3">
          {c.blocking_reason ? (
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          ) : (
            <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
          )}
          <div>
            <h3 className="font-display font-semibold text-sm">{t.blockingTitle}</h3>
            <p className="text-sm mt-1 text-slate-700 dark:text-slate-200">
              {c.blocking_reason || t.noBlockers}
            </p>
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h3 className="font-display font-semibold text-base flex items-center gap-2">
            <FileUp className="w-5 h-5 text-indigo-600" /> Smart Document Vault (Vision + PII Masking)
          </h3>
          <a
            href={`/api/cases/${c.id}/export-dpdp`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300 hover:text-indigo-600 border border-slate-200 dark:border-slate-700 px-3 py-1.5 rounded-xl"
          >
            <Download className="w-3.5 h-3.5" /> DPDP Data Export
          </a>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
          >
            <option value="rental_agreement">e-Stamped Rental Agreement</option>
            <option value="owner_noc">Owner NOC</option>
            <option value="govt_id">Govt Photo ID (Masked)</option>
            <option value="police_verification">BLR Police Verification Ack</option>
            <option value="aoa_undertaking">Signed AOA Bye-Laws Undertaking</option>
          </select>
          <input
            type="text"
            value={ocrPreset}
            onChange={(e) => setOcrPreset(e.target.value)}
            placeholder="Optional simulated OCR text (leave blank for valid doc)"
            className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
          />
          <button
            onClick={handleUploadDoc}
            disabled={uploading}
            className="rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-sm px-4 py-2 transition disabled:opacity-50"
          >
            {uploading ? 'Agents Verifying...' : t.uploadCta}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {documents.map((doc) => (
            <div
              key={doc.id}
              className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40"
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm capitalize">{doc.doc_type.replace('_', ' ')}</span>
                <span
                  className={`text-xs px-2.5 py-0.5 rounded-full font-medium ${
                    doc.status === 'verified'
                      ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                      : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                  }`}
                >
                  {doc.status} ({Math.round(doc.confidence * 100)}%)
                </span>
              </div>
              <p className="text-xs text-slate-500 mt-1">{doc.extracted_fields?.masked_excerpt}</p>
              {doc.flags?.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {doc.flags.map((f: string) => (
                    <span key={f} className="text-[11px] bg-rose-100 text-rose-800 px-2 py-0.5 rounded">
                      {f}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
          <h3 className="font-display font-semibold text-base flex items-center gap-2 mb-3">
            <Calendar className="w-5 h-5 text-indigo-600" /> Service Lift & Loading Bay Picker
          </h3>
          <div className="flex gap-2 mb-4">
            <input
              type="date"
              value={slotDate}
              onChange={(e) => setSlotDate(e.target.value)}
              className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm flex-1"
            />
            <button
              onClick={handleCheckSlots}
              className="rounded-xl bg-slate-900 dark:bg-slate-700 text-white text-sm px-4 py-2 font-medium"
            >
              Check AI Slots
            </button>
          </div>

          {slotInfo && !slotInfo.available && (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-800 dark:text-rose-200 mb-3">
              {slotInfo.reason}
              {slotInfo.suggested_alternative_date && (
                <button
                  onClick={() => setSlotDate(slotInfo.suggested_alternative_date)}
                  className="block mt-1.5 underline font-semibold"
                >
                  Switch to {slotInfo.suggested_alternative_date}
                </button>
              )}
            </div>
          )}

          {slotInfo?.slots?.map((s: any) => (
            <div
              key={s.slot_id}
              className="flex items-center justify-between p-3 rounded-xl border border-indigo-100 dark:border-indigo-900 bg-indigo-50/50 dark:bg-indigo-950/30 mb-2"
            >
              <div>
                <div className="font-semibold text-sm">{s.slot_label}</div>
                <div className="text-xs text-slate-500">
                  {s.parking_bay} • {s.reason}
                </div>
              </div>
              <button
                onClick={() => handleBookSlot(s.slot_id)}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium"
              >
                Book
              </button>
            </div>
          ))}

          {bookings.map((b) => (
            <div key={b.id} className="mt-3 p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 text-xs">
              <strong>Confirmed Slot:</strong> {b.booking_date} • {b.slot_label} ({b.parking_bay})
            </div>
          ))}
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-4">
          <h3 className="font-display font-semibold text-base flex items-center gap-2">
            <QrCode className="w-5 h-5 text-indigo-600" /> Digital QR Gate Pass & Ledger
          </h3>

          {gate_passes.length > 0 ? (
            gate_passes.map((gp) => (
              <div key={gp.id} className="p-4 rounded-xl bg-slate-900 text-white flex items-center justify-between">
                <div>
                  <div className="text-[11px] uppercase text-indigo-300">Active Security Token</div>
                  <div className="font-mono text-lg font-bold tracking-wider mt-0.5">{gp.qr_token}</div>
                  <div className="text-xs text-slate-300 mt-1">
                    {gp.mover_company} • {gp.vehicle_number}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Window: {gp.valid_from} → {gp.valid_until}
                  </div>
                </div>
                <QrCode className="w-14 h-14 text-indigo-400 shrink-0" />
              </div>
            ))
          ) : (
            <p className="text-xs text-slate-500">QR Gate Pass is issued automatically once Admin clearance completes.</p>
          )}

          {financials.map((fin) => (
            <div key={fin.id} className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-1.5">
              <div className="font-semibold text-sm flex justify-between">
                <span>{fin.ledger_type === 'move_in_invoice' ? 'Move-In Invoice' : 'Deposit Settlement'}</span>
                <span className="text-indigo-600">
                  {fin.ledger_type === 'move_in_invoice'
                    ? `INR ${fin.total_payable_inr.toLocaleString()}`
                    : `Net Refund: INR ${fin.net_refund_inr.toLocaleString()}`}
                </span>
              </div>
              {fin.line_items?.map((li: any, idx: number) => (
                <div key={idx} className="flex justify-between text-slate-600 dark:text-slate-300">
                  <span>{li.item}</span>
                  <span>INR {li.amount_inr.toLocaleString()}</span>
                </div>
              ))}
            </div>
          ))}

          {inspections.map((insp) => (
            <div key={insp.id} className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs">
              <div className="font-semibold">Exit Inspection: {insp.room}</div>
              <p className="mt-1">{insp.photo_caption} — Est. INR {insp.estimated_deduction_inr}</p>
              {!insp.disputed ? (
                <button
                  onClick={() => handleDispute(insp.id)}
                  className="mt-2 px-3 py-1 rounded-lg bg-amber-600 text-white font-medium"
                >
                  Dispute Deduction (Escalate to Admin)
                </button>
              ) : (
                <span className="inline-block mt-1.5 text-amber-700 font-semibold">Dispute logged for Admin review</span>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-display font-semibold text-base flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-indigo-600" /> {t.conciergeTitle}
          </h3>
          <span className="text-xs text-slate-500 flex items-center gap-1">
            <Sparkles className="w-3.5 h-3.5 text-indigo-500" /> Grounded in Community YAML Bylaws
          </span>
        </div>

        <div className="space-y-3 max-h-60 overflow-y-auto mb-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-950">
          {chatMessages.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm ${
                  m.role === 'user'
                    ? 'bg-indigo-600 text-white'
                    : 'bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700'
                }`}
              >
                <p className="whitespace-pre-line">{m.text}</p>
                {m.citations && m.citations.length > 0 && (
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {m.citations.map((cit: any) => (
                      <span
                        key={cit.clause_id}
                        className="text-[10px] px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 font-mono"
                      >
                        {cit.clause_id}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap gap-1.5 mb-3">
          {['Can I move on Sunday?', 'What documents do tenants need?', 'Tell me about caution deposit'].map((chip) => (
            <button
              key={chip}
              onClick={() => handleSendChat(chip)}
              className="text-xs px-3 py-1 rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-indigo-50 dark:hover:bg-indigo-950 text-slate-700 dark:text-slate-300"
            >
              {chip}
            </button>
          ))}
        </div>

        <div className="flex gap-2">
          <button
            onClick={handleVoiceInput}
            className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="Voice Input (Web Speech API)"
          >
            <Mic className="w-4 h-4 text-indigo-600" />
          </button>
          <input
            type="text"
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSendChat()}
            placeholder={t.askPlaceholder}
            className="flex-1 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3.5 py-2 text-sm"
          />
          <button
            onClick={() => handleSendChat()}
            disabled={chatLoading}
            className="rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 text-sm font-medium inline-flex items-center gap-1.5"
          >
            <Send className="w-4 h-4" /> Send
          </button>
        </div>
      </div>
    </div>
  );
};

import React, { useState } from 'react';
import { Bot, ChevronDown, ChevronUp, Cpu, ShieldCheck, Wrench } from 'lucide-react';
import { AgentEvent } from '../types';

interface Props {
  events: AgentEvent[];
}

export const AgentActivityDrawer: React.FC<Props> = ({ events }) => {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);

  return (
    <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur p-5 shadow-sm">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-display font-semibold text-sm">Live Agent Activity</h3>
            <p className="text-xs text-slate-500">AutoGen 0.4 GraphFlow + Local Ollama</p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
          <ShieldCheck className="w-3.5 h-3.5" /> 100% Local
        </span>
      </div>

      {events.length === 0 ? (
        <div className="text-center py-8 text-xs text-slate-500 border border-dashed border-slate-200 dark:border-slate-800 rounded-xl">
          Upload a document or trigger verification to watch specialist agents collaborate in real time.
        </div>
      ) : (
        <div className="space-y-3 max-h-[460px] overflow-y-auto pr-1">
          {events.map((ev, idx) => (
            <div
              key={idx}
              className="rounded-xl border border-slate-100 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-3 text-xs"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-semibold text-indigo-600 dark:text-indigo-400">{ev.agent_name}</span>
                  {ev.tool_name && (
                    <span className="ml-2 inline-flex items-center gap-1 px-2 py-0.5 rounded bg-slate-200/70 dark:bg-slate-700 text-[11px] font-mono">
                      <Wrench className="w-3 h-3" /> {ev.tool_name}
                    </span>
                  )}
                  <p className="mt-1 text-slate-700 dark:text-slate-200 leading-relaxed">{ev.summary}</p>
                </div>
                {ev.details && Object.keys(ev.details).length > 0 && (
                  <button
                    onClick={() => setExpandedIdx(expandedIdx === idx ? null : idx)}
                    className="text-slate-400 hover:text-slate-600 p-1"
                    aria-label="Toggle technical details"
                  >
                    {expandedIdx === idx ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                  </button>
                )}
              </div>
              {expandedIdx === idx && ev.details && (
                <pre className="mt-2 p-2 rounded-lg bg-slate-900 text-slate-200 text-[11px] overflow-x-auto">
                  {JSON.stringify(ev.details, null, 2)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
      <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-[11px] text-slate-500">
        <span className="flex items-center gap-1">
          <Cpu className="w-3.5 h-3.5" /> No external LLM APIs
        </span>
        <span>DPDP Act 2023 Compliant</span>
      </div>
    </div>
  );
};

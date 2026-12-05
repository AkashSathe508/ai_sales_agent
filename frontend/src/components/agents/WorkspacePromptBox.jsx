import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  Send,
  Loader2,
  SlidersHorizontal,
  Bot,
  Building2,
} from 'lucide-react';
import { Button } from '@/components/ui/button';

export function WorkspacePromptBox({
  onSubmit,
  isLoading = false,
  initialPrompt = '',
  leads = [],
}) {
  const [prompt, setPrompt] = useState(initialPrompt);
  const [autoApprove, setAutoApprove] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [selectedLead, setSelectedLead] = useState('');
  const [requestedSeats, setRequestedSeats] = useState('');
  const [hourlyRate, setHourlyRate] = useState('');
  const [hoursSaved, setHoursSaved] = useState('');

  useEffect(() => {
    if (initialPrompt) setPrompt(initialPrompt);
  }, [initialPrompt]);

  const samplePrompts = [
    'Qualify LEAD-001.',
    'Analyze Meridian Financial Group.',
    'What competitive advantages do we have for financial sector clients?',
    'Prepare a proposal for LEAD-001 for 50 seats using the Tata case study.',
  ];

  const buildPayload = (queryText) => {
    const payload = {
      query: queryText,
      autoApprove,
    };
    const seatsNum = Number(requestedSeats);
    if (requestedSeats !== '' && !Number.isNaN(seatsNum) && seatsNum > 0) {
      payload.requested_seats = seatsNum;
    }
    const rateNum = Number(hourlyRate);
    const hrsNum = Number(hoursSaved);
    const assumptions = {};
    if (hourlyRate !== '' && !Number.isNaN(rateNum) && rateNum > 0) {
      assumptions.hourly_rate = rateNum;
    }
    if (hoursSaved !== '' && !Number.isNaN(hrsNum) && hrsNum > 0) {
      assumptions.hours_saved_per_month = hrsNum;
    }
    if (Object.keys(assumptions).length > 0) {
      payload.roi_assumptions = assumptions;
    }
    return payload;
  };

  const handleLeadChange = (leadId) => {
    setSelectedLead(leadId);
    if (!leadId) return;
    if (!prompt.trim()) {
      setPrompt(`Prepare a proposal for ${leadId}`);
    } else if (!prompt.toUpperCase().includes(leadId.toUpperCase())) {
      setPrompt((prev) => `${prev.trim()} for ${leadId}`);
    }
  };

  const handleSubmit = (e) => {
    e?.preventDefault();
    if (!prompt.trim() || isLoading) return;
    onSubmit(buildPayload(prompt.trim()));
  };

  const handleSelectSample = (sampleText) => {
    setPrompt(sampleText);
    onSubmit(buildPayload(sampleText));
  };

  return (
    <div className="w-full rounded-2xl border border-indigo-200/90 bg-white p-4 sm:p-5 shadow-premium dark:border-indigo-900/70 dark:bg-slate-900/80 space-y-3.5">
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="text-xs font-semibold text-slate-800 dark:text-slate-200 flex items-center gap-2">
            <span className="flex h-5 w-5 items-center justify-center rounded-md bg-indigo-600 text-white">
              <Bot className="h-3 w-3" />
            </span>
            Sales Intelligence Instruction
          </label>

          <div className="flex flex-wrap items-center gap-2">
            {leads.length > 0 && (
              <div className="flex items-center gap-1.5">
                <Building2 className="h-3.5 w-3.5 text-slate-400" />
                <select
                  aria-label="Target CRM Lead"
                  value={selectedLead}
                  onChange={(e) => handleLeadChange(e.target.value)}
                  className="h-7 rounded-lg border border-slate-200 bg-slate-50 px-2 text-[11px] text-slate-700 transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300 dark:focus-visible:border-indigo-400"
                >
                  <option value="">Target lead (auto-detect)</option>
                  {leads.map((l) => (
                    <option key={l.lead_id} value={l.lead_id}>
                      {l.lead_id} — {l.company_name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <button
              type="button"
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="rounded px-1.5 py-0.5 text-[11px] text-slate-500 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:text-slate-200 flex items-center gap-1 transition-colors"
            >
              <SlidersHorizontal className="h-3 w-3" />
              {showAdvanced ? 'Hide Options' : 'ROI & Seat Options'}
            </button>
          </div>
        </div>

        {/* Text Input area */}
        <div className="relative">
          <textarea
            rows={2}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSubmit();
              }
            }}
            placeholder="e.g. Qualify LEAD-001 or Prepare a proposal for LEAD-001 for 50 seats..."
            disabled={isLoading}
            className="w-full resize-none rounded-xl border border-slate-200 bg-slate-50/70 p-3 pr-24 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100 dark:focus:bg-slate-900"
          />

          <div className="absolute right-2.5 bottom-2.5">
            <Button
              type="submit"
              size="sm"
              disabled={!prompt.trim() || isLoading}
              className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 shadow-sm text-xs font-semibold"
            >
              {isLoading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Routing...
                </>
              ) : (
                <>
                  <Send className="h-3.5 w-3.5" />
                  Dispatch
                </>
              )}
            </Button>
          </div>
        </div>

        {/* Advanced Options Pane */}
        {showAdvanced && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200/80 dark:border-slate-800 text-xs">
            <label className="flex flex-col gap-1 text-[11px] text-slate-600 dark:text-slate-400">
              <span>Seats Override</span>
              <input
                type="number"
                min="1"
                placeholder="e.g. 50"
                value={requestedSeats}
                onChange={(e) => setRequestedSeats(e.target.value)}
                className="h-8 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-900 transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 dark:focus-visible:border-indigo-400"
              />
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-slate-600 dark:text-slate-400">
              <span>Hourly Rate ($/hr)</span>
              <input
                type="number"
                min="1"
                placeholder="Default: 75"
                value={hourlyRate}
                onChange={(e) => setHourlyRate(e.target.value)}
                className="h-8 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-900 transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 dark:focus-visible:border-indigo-400"
              />
            </label>
            <label className="flex flex-col gap-1 text-[11px] text-slate-600 dark:text-slate-400">
              <span>Hours Saved / Month</span>
              <input
                type="number"
                min="1"
                placeholder="Auto from seats"
                value={hoursSaved}
                onChange={(e) => setHoursSaved(e.target.value)}
                className="h-8 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-900 transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-100 dark:focus-visible:border-indigo-400"
              />
            </label>
            <div className="flex items-end pb-1.5">
              <label className="flex items-center gap-2 text-[11px] text-slate-700 dark:text-slate-300 select-none cursor-pointer">
                <input
                  type="checkbox"
                  id="auto-approve-check"
                  checked={autoApprove}
                  onChange={(e) => setAutoApprove(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                Auto-approve proposal
              </label>
            </div>
          </div>
        )}

        {/* Quick Prompts Pills */}
        <div className="flex flex-wrap items-center gap-1.5 pt-1">
          <span className="text-[11px] text-slate-400 mr-1 flex items-center gap-1">
            <Sparkles className="h-3 w-3 text-indigo-500" />
            Suggestions:
          </span>
          {samplePrompts.map((sp, idx) => (
            <button
              key={idx}
              type="button"
              disabled={isLoading}
              onClick={() => handleSelectSample(sp)}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-left text-[11px] text-slate-600 hover:border-indigo-400 hover:bg-indigo-50 hover:text-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400 dark:hover:border-indigo-500/60 dark:hover:bg-indigo-950/40 dark:hover:text-indigo-300 transition-colors disabled:opacity-50"
            >
              {sp}
            </button>
          ))}
        </div>
      </form>
    </div>
  );
}

export default WorkspacePromptBox;

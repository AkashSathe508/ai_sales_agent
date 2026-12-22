import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, FileText, Users, FileCheck, ArrowRight, X, FolderOpen } from 'lucide-react';
import { NAVIGATION_ITEMS } from '@/constants/navigation';
import { agentService } from '@/services/agentService';

export function CommandPalette({ open, onClose }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [results, setResults] = useState({ leads: [], proposals: [], documents: [] });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open) {
      setQuery('');
      return;
    }
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = await agentService.globalSearch(query);
        setResults({
          leads: res?.leads || [],
          proposals: res?.proposals || [],
          documents: res?.documents || [],
        });
      } catch {
        setResults({ leads: [], proposals: [], documents: [] });
      } finally {
        setLoading(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [open, query]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const qLower = query.trim().toLowerCase();
  const matchingPages = NAVIGATION_ITEMS.filter(
    (item) => !qLower || item.name.toLowerCase().includes(qLower)
  );

  const go = (path, state) => {
    onClose();
    navigate(path, state ? { state } : undefined);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-slate-950/60 p-4 pt-16 sm:pt-24 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Global Command Search"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-950"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-3 dark:border-slate-800">
          <Search className="h-4 w-4 shrink-0 text-slate-400" />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search leads, proposals, knowledge documents, or pages..."
            className="w-full bg-transparent text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none dark:text-slate-100"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close search"
            className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-900 dark:hover:text-slate-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-96 overflow-y-auto p-3 space-y-4">
          {matchingPages.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Pages
              </div>
              <div className="space-y-1">
                {matchingPages.slice(0, 5).map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.path}
                      type="button"
                      onClick={() => go(item.path)}
                      className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-900"
                    >
                      <span className="flex items-center gap-2.5 font-medium">
                        <Icon className="h-3.5 w-3.5 text-indigo-500" />
                        {item.name}
                      </span>
                      <ArrowRight className="h-3 w-3 text-slate-400" />
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {results.leads.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Leads
              </div>
              <div className="space-y-1">
                {results.leads.map((lead) => (
                  <button
                    key={lead.lead_id}
                    type="button"
                    onClick={() => go('/leads')}
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-900"
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <Users className="h-3.5 w-3.5 shrink-0 text-sky-500" />
                      <span className="truncate font-medium">{lead.company_name}</span>
                      <span className="text-[11px] font-mono text-slate-400">{lead.lead_id}</span>
                    </span>
                    <span className="text-[10px] text-slate-400 shrink-0">{lead.industry}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {results.proposals.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Proposals
              </div>
              <div className="space-y-1">
                {results.proposals.map((prop) => (
                  <button
                    key={prop.proposal_id}
                    type="button"
                    onClick={() => go(`/proposals/${prop.proposal_id}`)}
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-900"
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <FileCheck className="h-3.5 w-3.5 shrink-0 text-emerald-500" />
                      <span className="truncate font-medium">{prop.company_name}</span>
                      <span className="text-[11px] font-mono text-slate-400">
                        {prop.proposal_id}
                      </span>
                    </span>
                    <span className="text-[10px] text-slate-400 shrink-0">{prop.status}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {results.documents.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Knowledge Base
              </div>
              <div className="space-y-1">
                {results.documents.map((doc) => (
                  <button
                    key={doc.id}
                    type="button"
                    onClick={() => go('/knowledge')}
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-900"
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <FileText className="h-3.5 w-3.5 shrink-0 text-amber-500" />
                      <span className="truncate font-medium">{doc.title}</span>
                    </span>
                    <span className="flex items-center gap-1 text-[10px] text-slate-400 shrink-0">
                      <FolderOpen className="h-3 w-3" />
                      {doc.folder}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {loading && <p className="px-2 py-2 text-xs text-slate-400">Searching workspace...</p>}
          {!loading &&
            matchingPages.length === 0 &&
            results.leads.length === 0 &&
            results.proposals.length === 0 &&
            results.documents.length === 0 && (
              <p className="px-2 py-4 text-center text-xs text-slate-400">
                No matching records found for &ldquo;{query}&rdquo;.
              </p>
            )}
        </div>

        <div className="flex items-center justify-between border-t border-slate-200 px-4 py-2 text-[10px] text-slate-400 dark:border-slate-800">
          <span>Click any item to navigate</span>
          <span>Esc to close</span>
        </div>
      </div>
    </div>
  );
}

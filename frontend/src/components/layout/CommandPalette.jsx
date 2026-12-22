import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Search,
  FileText,
  Users,
  FileCheck,
  ArrowRight,
  FolderOpen,
} from "lucide-react";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { NAVIGATION_ITEMS } from "@/constants/navigation";
import { agentService } from "@/services/agentService";
import { useAuth } from "@/context/AuthContext";

export function CommandPalette({ open, onClose }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState({
    leads: [],
    proposals: [],
    documents: [],
  });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open) {
      setQuery("");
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

  const qLower = query.trim().toLowerCase();
  const userRole = (user?.role || "").toLowerCase();
  const matchingPages = NAVIGATION_ITEMS.filter(
    (item) =>
      (!item.roles || item.roles.includes(userRole)) &&
      (!qLower || item.name.toLowerCase().includes(qLower)),
  );

  const go = (path, state) => {
    onClose();
    navigate(path, state ? { state } : undefined);
  };

  return (
    <Dialog open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <DialogContent
        aria-label="Global Command Search"
        className="max-w-xl p-0 overflow-hidden gap-0 top-24 translate-y-0"
      >
        <DialogTitle className="sr-only">Global Command Search</DialogTitle>
        <div className="flex items-center gap-3 border-b border-[var(--glass-border-subtle)] px-4 py-3 pr-12">
          <Search
            className="h-4 w-4 shrink-0 text-[var(--text-muted)]"
            aria-hidden="true"
          />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search leads, proposals, knowledge documents, or pages"
            placeholder="Search leads, proposals, knowledge documents, or pages..."
            className="w-full bg-transparent text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
          />
        </div>

        <div className="max-h-96 overflow-y-auto p-3 space-y-4">
          {matchingPages.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Pages
              </div>
              <div className="space-y-1">
                {matchingPages.slice(0, 6).map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.path}
                      type="button"
                      onClick={() => go(item.path)}
                      className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm text-[var(--text-primary)] hover:bg-[var(--brand-soft)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <span className="flex items-center gap-2.5 font-medium">
                        <Icon
                          className="h-4 w-4 text-indigo-500"
                          aria-hidden="true"
                        />
                        {item.name}
                      </span>
                      <ArrowRight
                        className="h-3.5 w-3.5 text-[var(--text-muted)]"
                        aria-hidden="true"
                      />
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {results.leads.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Leads
              </div>
              <div className="space-y-1">
                {results.leads.map((lead) => (
                  <button
                    key={lead.lead_id}
                    type="button"
                    onClick={() => go("/leads")}
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm text-[var(--text-primary)] hover:bg-[var(--brand-soft)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <Users
                        className="h-4 w-4 shrink-0 text-sky-500"
                        aria-hidden="true"
                      />
                      <span className="truncate font-medium">
                        {lead.company_name}
                      </span>
                      <span className="text-xs font-mono text-[var(--text-muted)]">
                        {lead.lead_id}
                      </span>
                    </span>
                    <span className="text-xs text-[var(--text-muted)] shrink-0">
                      {lead.industry}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {results.proposals.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Proposals
              </div>
              <div className="space-y-1">
                {results.proposals.map((prop) => (
                  <button
                    key={prop.proposal_id}
                    type="button"
                    onClick={() => go(`/proposals/${prop.proposal_id}`)}
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm text-[var(--text-primary)] hover:bg-[var(--brand-soft)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <FileCheck
                        className="h-4 w-4 shrink-0 text-emerald-500"
                        aria-hidden="true"
                      />
                      <span className="truncate font-medium">
                        {prop.company_name}
                      </span>
                      <span className="text-xs font-mono text-[var(--text-muted)]">
                        {prop.proposal_id}
                      </span>
                    </span>
                    <span className="text-xs text-[var(--text-muted)] shrink-0">
                      {prop.status}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {results.documents.length > 0 && (
            <div>
              <div className="px-2 pb-1 text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Knowledge Base
              </div>
              <div className="space-y-1">
                {results.documents.map((doc) => (
                  <button
                    key={doc.id}
                    type="button"
                    onClick={() => go("/knowledge")}
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm text-[var(--text-primary)] hover:bg-[var(--brand-soft)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <FileText
                        className="h-4 w-4 shrink-0 text-amber-500"
                        aria-hidden="true"
                      />
                      <span className="truncate font-medium">{doc.title}</span>
                    </span>
                    <span className="flex items-center gap-1 text-xs text-[var(--text-muted)] shrink-0">
                      <FolderOpen className="h-3.5 w-3.5" aria-hidden="true" />
                      {doc.folder}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {loading && (
            <p className="px-2 py-2 text-sm text-[var(--text-muted)]">
              Searching workspace...
            </p>
          )}
          {!loading &&
            matchingPages.length === 0 &&
            results.leads.length === 0 &&
            results.proposals.length === 0 &&
            results.documents.length === 0 && (
              <p className="px-2 py-4 text-center text-sm text-[var(--text-muted)]">
                No matching records found for &ldquo;{query}&rdquo;.
              </p>
            )}
        </div>

        <div className="flex items-center justify-between border-t border-[var(--glass-border-subtle)] px-4 py-2.5 text-xs text-[var(--text-muted)]">
          <span>Click any item to navigate</span>
          <span>Esc to close</span>
        </div>
      </DialogContent>
    </Dialog>
  );
}

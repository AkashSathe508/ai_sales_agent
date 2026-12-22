import React, { useState, useMemo, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  Target,
  Sparkles,
  X,
  FileSpreadsheet,
  CheckCircle2,
  AlertCircle,
  MessageSquare,
  Trash2,
} from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';

import { LeadFilterBar } from '@/components/leads/LeadFilterBar';
import { LeadTable } from '@/components/leads/LeadTable';
import { leadService } from '@/services/leadService';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';

export function Leads() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDelete = ['admin', 'manager'].includes((user?.role || '').toLowerCase());

  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [industryFilter, setIndustryFilter] = useState('all');
  const [priorityFilter, setPriorityFilter] = useState('all');
  const [selectedLeadId, setSelectedLeadId] = useState(null);
  const [confirmDrawerDelete, setConfirmDrawerDelete] = useState(false);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['leads'],
    queryFn: () => leadService.getLeads(),
  });

  const {
    data: detailData,
    isLoading: detailLoading,
    error: detailError,
  } = useQuery({
    queryKey: ['lead-detail', selectedLeadId],
    queryFn: () => leadService.getLeadById(selectedLeadId),
    enabled: Boolean(selectedLeadId),
  });

  useEffect(() => {
    setConfirmDrawerDelete(false);
    if (!selectedLeadId) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setSelectedLeadId(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [selectedLeadId]);

  const deleteLeadMutation = useMutation({
    mutationFn: (leadId) => leadService.deleteLead(leadId),
    onSuccess: (_res, leadId) => {
      setConfirmDrawerDelete(false);
      if (selectedLeadId === leadId) setSelectedLeadId(null);
      queryClient.invalidateQueries({ queryKey: ['leads'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      addToast(`Deleted lead ${leadId}.`);
    },
    onError: (err) => {
      addToast(err.message || 'Unable to delete lead', 'error');
    },
  });

  const leads = useMemo(
    () =>
      (data?.leads || []).map((lead) => ({
        id: lead.lead_id,
        company: lead.company_name,
        industry: lead.industry || 'Not available',
        budget: lead.budget_range || 'Not available',
        timeline: lead.timeline || 'Not available',
        source: lead.metadata?.source || 'CRM',
        status: lead.status ? lead.status[0].toUpperCase() + lead.status.slice(1) : 'New',
        priority: (lead.score ?? 0) >= 70 ? 'High' : (lead.score ?? 0) >= 40 ? 'Medium' : 'Low',
        score: lead.score ?? 0,
        rep: lead.metadata?.assigned_rep || 'Unassigned',
      })),
    [data]
  );

  const filteredLeads = useMemo(() => {
    return leads.filter((lead) => {
      const matchSearch =
        !searchTerm ||
        lead.company.toLowerCase().includes(searchTerm.toLowerCase()) ||
        lead.id.toLowerCase().includes(searchTerm.toLowerCase()) ||
        lead.rep.toLowerCase().includes(searchTerm.toLowerCase());

      const matchStatus = statusFilter === 'all' || lead.status === statusFilter;
      const matchIndustry = industryFilter === 'all' || lead.industry === industryFilter;
      const matchPriority = priorityFilter === 'all' || lead.priority === priorityFilter;

      return matchSearch && matchStatus && matchIndustry && matchPriority;
    });
  }, [leads, searchTerm, statusFilter, industryFilter, priorityFilter]);

  const handleReset = () => {
    setSearchTerm('');
    setStatusFilter('all');
    setIndustryFilter('all');
    setPriorityFilter('all');
  };

  const handleQualifyWithAI = (leadId) => {
    navigate('/workspace', {
      state: { initialPrompt: `Qualify ${leadId} for our enterprise solution` },
    });
  };

  const handleOpenLeadDetails = (leadId) => {
    navigate(`/leads/${encodeURIComponent(leadId)}`);
  };

  const handleDraftProposal = (leadId) => {
    navigate('/workspace', {
      state: { initialPrompt: `Prepare a proposal for ${leadId}` },
    });
  };

  const avgScore =
    leads.length > 0
      ? Math.round(leads.reduce((sum, l) => sum + (l.score || 0), 0) / leads.length)
      : null;

  const selectedLead = detailData?.lead;
  const selectedInteractions = detailData?.interactions || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
            <Target className="h-5 w-5 text-indigo-500" />
            Leads
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
            CRM-backed lead registry. Select a lead to inspect its BANT scorecard and launch qualification or proposal workflows.
          </p>
        </div>

        <Button
          size="sm"
          onClick={() => handleQualifyWithAI(leads[0]?.id || 'LEAD-001')}
          className="gap-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold self-start sm:self-auto"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Qualify in Workspace
        </Button>
      </div>

      {/* Real Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-subtle dark:border-slate-800/80 dark:bg-slate-900/90">
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400 block">Total Leads</span>
          <span className="text-xl font-bold tabular-nums text-slate-900 dark:text-slate-100 mt-1 block">
            {isLoading ? '—' : leads.length}
          </span>
        </div>

        <div className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-subtle dark:border-slate-800/80 dark:bg-slate-900/90">
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400 block">Qualified Leads</span>
          <span className="text-xl font-bold tabular-nums text-emerald-600 dark:text-emerald-400 mt-1 block">
            {isLoading ? '—' : leads.filter((l) => l.status.toLowerCase() === 'qualified').length}
          </span>
        </div>

        <div className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-subtle dark:border-slate-800/80 dark:bg-slate-900/90">
          <span className="text-xs font-medium text-slate-500 dark:text-slate-400 block">Average CRM Score</span>
          <span className="text-xl font-bold tabular-nums text-slate-900 dark:text-slate-100 mt-1 block">
            {avgScore == null ? 'Not available' : `${avgScore} / 100`}
          </span>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>Unable to load leads: {error.message}</span>
          </div>
          <Button size="xs" variant="outline" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      )}

      <LeadFilterBar
        searchTerm={searchTerm}
        setSearchTerm={setSearchTerm}
        statusFilter={statusFilter}
        setStatusFilter={setStatusFilter}
        industryFilter={industryFilter}
        setIndustryFilter={setIndustryFilter}
        priorityFilter={priorityFilter}
        setPriorityFilter={setPriorityFilter}
        onReset={handleReset}
      />

      <Card className="overflow-hidden">
        {isLoading ? (
          <div className="p-6 space-y-3">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : (
          <LeadTable
            leads={filteredLeads}
            onQualifyWithAI={handleQualifyWithAI}
            onSelectLead={handleOpenLeadDetails}
            onDeleteLead={(id) => deleteLeadMutation.mutate(id)}
            canDelete={canDelete}
            deletingLeadId={deleteLeadMutation.isPending ? deleteLeadMutation.variables : null}
          />
        )}
      </Card>

      {/* Right-Side Lead Details & BANT Drawer */}
      {selectedLeadId && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/50 backdrop-blur-sm">
          <div
            role="dialog"
            aria-modal="true"
            aria-label={`Lead details for ${selectedLeadId}`}
            className="w-full max-w-lg bg-white dark:bg-slate-950 border-l border-slate-200 dark:border-slate-800 h-full flex flex-col shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 p-4">
              <div className="flex items-center gap-2">
                <Badge variant="outline" className="font-mono text-xs">
                  {selectedLeadId}
                </Badge>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                  {selectedLead?.company_name || 'Lead Details'}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedLeadId(null)}
                aria-label="Close lead drawer"
                className="rounded-md p-1 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:bg-slate-900 dark:hover:text-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-5 space-y-5 text-xs">
              {detailLoading && (
                <div className="space-y-3">
                  <Skeleton className="h-20 w-full" />
                  <Skeleton className="h-32 w-full" />
                </div>
              )}
              {detailError && (
                <div role="alert" className="text-rose-600">
                  Unable to load lead details: {detailError.message}
                </div>
              )}
              {selectedLead && (
                <>
                  {/* Quick Actions */}
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      onClick={() => handleQualifyWithAI(selectedLead.lead_id)}
                      className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      Run qualification
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleDraftProposal(selectedLead.lead_id)}
                      className="gap-1.5 text-xs"
                    >
                      <FileSpreadsheet className="h-3.5 w-3.5" />
                      Draft proposal
                    </Button>
                    {canDelete && (
                      confirmDrawerDelete ? (
                        <div className="flex items-center gap-1.5">
                          <Button
                            size="sm"
                            variant="destructive"
                            disabled={deleteLeadMutation.isPending}
                            onClick={() => deleteLeadMutation.mutate(selectedLead.lead_id)}
                            className="gap-1 text-xs"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            {deleteLeadMutation.isPending ? 'Deleting...' : 'Confirm Delete'}
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={deleteLeadMutation.isPending}
                            onClick={() => setConfirmDrawerDelete(false)}
                            className="text-xs"
                          >
                            Cancel
                          </Button>
                        </div>
                      ) : (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => setConfirmDrawerDelete(true)}
                          className="gap-1.5 text-xs text-rose-600 border-rose-200 hover:bg-rose-50 hover:text-rose-700 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/40"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Delete
                        </Button>
                      )
                    )}
                  </div>

                  {/* Contact & Company */}
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-4 space-y-2.5">
                    <div className="flex items-start justify-between gap-4">
                      <span className="text-slate-500 shrink-0">Contact</span>
                      <span className="font-medium text-right text-slate-900 dark:text-slate-100">
                        {selectedLead.contact_name || 'Not available'}
                        {selectedLead.contact_title ? ` (${selectedLead.contact_title})` : ''}
                      </span>
                    </div>
                    <div className="flex items-start justify-between gap-4">
                      <span className="text-slate-500 shrink-0">Email</span>
                      <span className="text-right break-all text-slate-700 dark:text-slate-300">
                        {selectedLead.contact_email || 'Not available'}
                      </span>
                    </div>
                    <div className="flex items-start justify-between gap-4">
                      <span className="text-slate-500 shrink-0">Company Size</span>
                      <span className="text-right text-slate-700 dark:text-slate-300">
                        {selectedLead.company_size || 'Not available'}
                      </span>
                    </div>
                    <div className="flex items-start justify-between gap-4">
                      <span className="text-slate-500 shrink-0">Current Solution</span>
                      <span className="text-right text-slate-700 dark:text-slate-300">
                        {selectedLead.current_solution || 'Not available'}
                      </span>
                    </div>
                  </div>

                  {/* BANT Scorecard */}
                  <div className="space-y-2">
                    <h4 className="font-semibold text-slate-900 dark:text-white">
                      BANT Scorecard
                    </h4>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                        <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                          Budget
                        </span>
                        <span className="font-medium text-slate-800 dark:text-slate-200 mt-1 block">
                          {selectedLead.budget_range || 'Not available'}
                        </span>
                      </div>
                      <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                        <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                          Authority
                        </span>
                        <span className="font-medium text-slate-800 dark:text-slate-200 mt-1 block">
                          {selectedLead.contact_title || 'Not available'}
                        </span>
                      </div>
                      <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                        <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                          Need
                        </span>
                        <span className="font-medium text-slate-800 dark:text-slate-200 mt-1 block">
                          {selectedLead.pain_points?.length
                            ? `${selectedLead.pain_points.length} documented pain points`
                            : 'Not available'}
                        </span>
                      </div>
                      <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                        <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                          Timeline
                        </span>
                        <span className="font-medium text-slate-800 dark:text-slate-200 mt-1 block">
                          {selectedLead.timeline || 'Not available'}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Pain Points */}
                  {selectedLead.pain_points?.length > 0 && (
                    <div className="space-y-2">
                      <h4 className="font-semibold text-slate-900 dark:text-white">
                        Pain Points
                      </h4>
                      <ul className="space-y-1.5">
                        {selectedLead.pain_points.map((pt, idx) => (
                          <li
                            key={idx}
                            className="flex items-start gap-2 rounded-lg bg-slate-50 dark:bg-slate-900 p-2.5 border border-slate-200/80 dark:border-slate-800"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5 text-indigo-500 shrink-0 mt-0.5" />
                            <span>{pt}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* CRM Interactions */}
                  <div className="space-y-2">
                    <h4 className="font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
                      <MessageSquare className="h-3.5 w-3.5 text-indigo-500" />
                      CRM Interactions ({selectedInteractions.length})
                    </h4>
                    {selectedInteractions.length === 0 ? (
                      <p className="text-slate-500">No interactions recorded.</p>
                    ) : (
                      <div className="space-y-2">
                        {selectedInteractions.map((item, idx) => (
                          <div
                            key={idx}
                            className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1"
                          >
                            <div className="flex items-center justify-between">
                              <span className="font-semibold text-slate-800 dark:text-slate-200">
                                {item.subject || item.type}
                              </span>
                              <span className="text-[10px] text-slate-400">
                                {item.occurred_at || 'Not available'}
                              </span>
                            </div>
                            <p className="text-slate-600 dark:text-slate-400">{item.notes}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Leads;

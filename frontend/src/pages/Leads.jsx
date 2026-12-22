import React, { useState, useMemo, useEffect } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import {
  Target,
  Sparkles,
  FileSpreadsheet,
  FileText,
  CheckCircle2,
  MessageSquare,
  Trash2,
} from "lucide-react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert } from "@/components/ui/alert";
import {
  Drawer,
  DrawerContent,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";

import { LeadFilterBar } from "@/components/leads/LeadFilterBar";
import { LeadTable } from "@/components/leads/LeadTable";
import { leadService } from "@/services/leadService";
import { useToast } from "@/context/ToastContext";
import { useAuth } from "@/context/AuthContext";

export function Leads() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDelete = ["admin", "manager"].includes(
    (user?.role || "").toLowerCase(),
  );

  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [industryFilter, setIndustryFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [selectedLeadId, setSelectedLeadId] = useState(null);
  const [confirmDrawerDelete, setConfirmDrawerDelete] = useState(false);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["leads"],
    queryFn: () => leadService.getLeads(),
  });

  const {
    data: detailData,
    isLoading: detailLoading,
    error: detailError,
  } = useQuery({
    queryKey: ["lead-detail", selectedLeadId],
    queryFn: () => leadService.getLeadById(selectedLeadId),
    enabled: Boolean(selectedLeadId),
  });

  const { data: leadDocsData } = useQuery({
    queryKey: ["lead-documents", selectedLeadId],
    queryFn: () => leadService.getLeadDocuments(selectedLeadId),
    enabled: Boolean(selectedLeadId),
  });
  const linkedDocs = leadDocsData?.documents || [];

  useEffect(() => {
    setConfirmDrawerDelete(false);
  }, [selectedLeadId]);

  const deleteLeadMutation = useMutation({
    mutationFn: (leadId) => leadService.deleteLead(leadId),
    onSuccess: (_res, leadId) => {
      setConfirmDrawerDelete(false);
      if (selectedLeadId === leadId) setSelectedLeadId(null);
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast(`Deleted lead ${leadId}.`);
    },
    onError: (err) => {
      addToast(err.message || "Unable to delete lead", "error");
    },
  });

  const leads = useMemo(
    () =>
      (data?.leads || []).map((lead) => ({
        id: lead.lead_id,
        company: lead.company_name,
        contactName: lead.contact_name || "",
        contactEmail: lead.contact_email || "",
        industry: lead.industry || "Not available",
        budget: lead.budget_range || "Not available",
        timeline: lead.timeline || "Not available",
        source: lead.source || lead.metadata?.source || "CRM",
        status: lead.status
          ? lead.status[0].toUpperCase() + lead.status.slice(1)
          : "New",
        priority:
          (lead.score ?? 0) >= 70
            ? "High"
            : (lead.score ?? 0) >= 40
              ? "Medium"
              : "Low",
        score: lead.score ?? 0,
        rep: lead.metadata?.assigned_rep || "Unassigned",
      })),
    [data],
  );

  const filteredLeads = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return leads.filter((lead) => {
      const matchSearch =
        !q ||
        lead.company.toLowerCase().includes(q) ||
        lead.id.toLowerCase().includes(q) ||
        lead.contactName.toLowerCase().includes(q) ||
        lead.contactEmail.toLowerCase().includes(q) ||
        lead.rep.toLowerCase().includes(q);

      const matchStatus =
        statusFilter === "all" || lead.status === statusFilter;
      const matchIndustry =
        industryFilter === "all" || lead.industry === industryFilter;
      const matchPriority =
        priorityFilter === "all" || lead.priority === priorityFilter;

      return matchSearch && matchStatus && matchIndustry && matchPriority;
    });
  }, [leads, searchTerm, statusFilter, industryFilter, priorityFilter]);

  const handleReset = () => {
    setSearchTerm("");
    setStatusFilter("all");
    setIndustryFilter("all");
    setPriorityFilter("all");
  };

  const handleQualifyWithAI = (leadId) => {
    navigate("/workspace", {
      state: {
        selectedLeadId: leadId,
        initialPrompt: `Qualify ${leadId} for our enterprise solution`,
      },
    });
  };

  const handleDraftProposal = (leadId) => {
    navigate("/workspace", {
      state: {
        selectedLeadId: leadId,
        initialPrompt: `Prepare a proposal for ${leadId}`,
      },
    });
  };

  const avgScore =
    leads.length > 0
      ? Math.round(
          leads.reduce((sum, l) => sum + (l.score || 0), 0) / leads.length,
        )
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
          <p className="text-sm text-[color:var(--text-muted)] mt-1 max-w-2xl">
            CRM-backed lead registry. Select a lead to inspect its BANT
            scorecard and launch qualification or proposal workflows.
          </p>
        </div>

        <Button
          size="sm"
          onClick={() => handleQualifyWithAI(leads[0]?.id || "LEAD-001")}
          className="gap-2 font-semibold self-start sm:self-auto"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Qualify in Workspace
        </Button>
      </div>

      {/* Real Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <Card className="p-4">
          <span className="text-xs font-medium text-[color:var(--text-muted)] block">
            Total Leads
          </span>
          <span className="text-xl font-bold tabular-nums text-[color:var(--text-primary)] mt-1 block">
            {isLoading ? "—" : leads.length}
          </span>
        </Card>

        <Card className="p-4">
          <span className="text-xs font-medium text-[color:var(--text-muted)] block">
            Qualified Leads
          </span>
          <span className="text-xl font-bold tabular-nums text-emerald-600 dark:text-emerald-400 mt-1 block">
            {isLoading
              ? "—"
              : leads.filter((l) => l.status.toLowerCase() === "qualified")
                  .length}
          </span>
        </Card>

        <Card className="p-4">
          <span className="text-xs font-medium text-[color:var(--text-muted)] block">
            Average CRM Score
          </span>
          <span className="text-xl font-bold tabular-nums text-[color:var(--text-primary)] mt-1 block">
            {avgScore == null ? "Not available" : `${avgScore} / 100`}
          </span>
        </Card>
      </div>

      {error && (
        <Alert
          variant="danger"
          title="Unable to load leads"
          action={
            <Button size="sm" variant="outline" onClick={() => refetch()}>
              Retry
            </Button>
          }
        >
          {error.message}
        </Alert>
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
            onSelectLead={(id) => setSelectedLeadId(id)}
            onDeleteLead={(id) => deleteLeadMutation.mutate(id)}
            canDelete={canDelete}
            deletingLeadId={
              deleteLeadMutation.isPending ? deleteLeadMutation.variables : null
            }
          />
        )}
      </Card>

      {/* Right-Side Lead Details & BANT Drawer (Focus-trapped Radix Drawer) */}
      <Drawer
        open={Boolean(selectedLeadId)}
        onOpenChange={(open) => {
          if (!open) setSelectedLeadId(null);
        }}
      >
        <DrawerContent
          side="right"
          aria-label={
            selectedLeadId
              ? `Lead details for ${selectedLeadId}`
              : "Lead details"
          }
          className="max-w-lg"
        >
          <DrawerHeader>
            <div className="flex items-center gap-2 pr-6">
              <Badge variant="outline" className="font-mono text-xs">
                {selectedLeadId}
              </Badge>
              <DrawerTitle className="truncate">
                {selectedLead?.company_name || "Lead Details"}
              </DrawerTitle>
            </div>
          </DrawerHeader>

          <div className="flex-1 overflow-y-auto pt-4 space-y-5 text-sm">
            {detailLoading && (
              <div className="space-y-3">
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-32 w-full" />
              </div>
            )}
            {detailError && (
              <Alert variant="danger">
                Unable to load lead details: {detailError.message}
              </Alert>
            )}
            {selectedLead && (
              <>
                {/* Quick Actions */}
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    onClick={() => handleQualifyWithAI(selectedLead.lead_id)}
                    className="gap-1.5"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Run qualification
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleDraftProposal(selectedLead.lead_id)}
                    className="gap-1.5"
                  >
                    <FileSpreadsheet className="h-3.5 w-3.5" />
                    Draft proposal
                  </Button>
                  {canDelete &&
                    (confirmDrawerDelete ? (
                      <div className="flex items-center gap-1.5">
                        <Button
                          size="sm"
                          variant="destructive"
                          disabled={deleteLeadMutation.isPending}
                          onClick={() =>
                            deleteLeadMutation.mutate(selectedLead.lead_id)
                          }
                          className="gap-1"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          {deleteLeadMutation.isPending
                            ? "Deleting..."
                            : "Confirm Delete"}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={deleteLeadMutation.isPending}
                          onClick={() => setConfirmDrawerDelete(false)}
                        >
                          Cancel
                        </Button>
                      </div>
                    ) : (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setConfirmDrawerDelete(true)}
                        className="gap-1.5 text-rose-600 border-rose-200 hover:bg-rose-50 hover:text-rose-700 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/40"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </Button>
                    ))}
                </div>

                {/* Contact & Company */}
                <div className="rounded-lg border border-[color:var(--border-subtle)] p-4 space-y-2.5">
                  <div className="flex items-start justify-between gap-4">
                    <span className="text-[color:var(--text-muted)] shrink-0">
                      Contact
                    </span>
                    <span className="font-medium text-right text-[color:var(--text-primary)]">
                      {selectedLead.contact_name || "Not available"}
                      {selectedLead.contact_title
                        ? ` (${selectedLead.contact_title})`
                        : ""}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-4">
                    <span className="text-[color:var(--text-muted)] shrink-0">
                      Email
                    </span>
                    <span className="text-right break-all text-[color:var(--text-secondary)]">
                      {selectedLead.contact_email || "Not available"}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-4">
                    <span className="text-[color:var(--text-muted)] shrink-0">
                      Company Size
                    </span>
                    <span className="text-right text-[color:var(--text-secondary)]">
                      {selectedLead.company_size || "Not available"}
                    </span>
                  </div>
                  <div className="flex items-start justify-between gap-4">
                    <span className="text-[color:var(--text-muted)] shrink-0">
                      Current Solution
                    </span>
                    <span className="text-right text-[color:var(--text-secondary)]">
                      {selectedLead.current_solution || "Not available"}
                    </span>
                  </div>
                </div>

                {/* BANT Scorecard */}
                <div className="space-y-2">
                  <h4 className="font-semibold text-[color:var(--text-primary)]">
                    BANT Scorecard
                  </h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <div className="rounded-lg border border-[color:var(--border-subtle)] p-3">
                      <span className="text-xs font-semibold uppercase text-[color:var(--text-muted)] block">
                        Budget
                      </span>
                      <span className="font-medium text-[color:var(--text-primary)] mt-1 block">
                        {selectedLead.budget_range || "Not available"}
                      </span>
                    </div>
                    <div className="rounded-lg border border-[color:var(--border-subtle)] p-3">
                      <span className="text-xs font-semibold uppercase text-[color:var(--text-muted)] block">
                        Authority
                      </span>
                      <span className="font-medium text-[color:var(--text-primary)] mt-1 block">
                        {selectedLead.contact_title || "Not available"}
                      </span>
                    </div>
                    <div className="rounded-lg border border-[color:var(--border-subtle)] p-3">
                      <span className="text-xs font-semibold uppercase text-[color:var(--text-muted)] block">
                        Need
                      </span>
                      <span className="font-medium text-[color:var(--text-primary)] mt-1 block">
                        {selectedLead.pain_points?.length
                          ? `${selectedLead.pain_points.length} documented pain points`
                          : "Not available"}
                      </span>
                    </div>
                    <div className="rounded-lg border border-[color:var(--border-subtle)] p-3">
                      <span className="text-xs font-semibold uppercase text-[color:var(--text-muted)] block">
                        Timeline
                      </span>
                      <span className="font-medium text-[color:var(--text-primary)] mt-1 block">
                        {selectedLead.timeline || "Not available"}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Pain Points */}
                {selectedLead.pain_points?.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="font-semibold text-[color:var(--text-primary)]">
                      Pain Points
                    </h4>
                    <ul className="space-y-1.5">
                      {selectedLead.pain_points.map((pt, idx) => (
                        <li
                          key={idx}
                          className="flex items-start gap-2 rounded-lg bg-slate-50 dark:bg-slate-900 p-2.5 border border-[color:var(--border-subtle)]"
                        >
                          <CheckCircle2 className="h-4 w-4 text-indigo-500 shrink-0 mt-0.5" />
                          <span>{pt}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Linked Knowledge Documents */}
                {linkedDocs.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="font-semibold text-[color:var(--text-primary)] flex items-center gap-1.5">
                      <FileText className="h-4 w-4 text-indigo-500" />
                      Linked Knowledge Documents ({linkedDocs.length})
                    </h4>
                    <div className="space-y-1.5">
                      {linkedDocs.map((doc) => (
                        <div
                          key={doc.id || doc.filename}
                          className="flex items-center justify-between rounded-lg border border-[color:var(--border-subtle)] px-3 py-2 text-xs"
                        >
                          <span className="truncate font-medium text-[color:var(--text-primary)]">
                            {doc.filename}
                          </span>
                          <Badge
                            variant="outline"
                            className="text-[11px] shrink-0"
                          >
                            {doc.folder_name || "General"}
                          </Badge>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* CRM Interactions */}
                <div className="space-y-2">
                  <h4 className="font-semibold text-[color:var(--text-primary)] flex items-center gap-1.5">
                    <MessageSquare className="h-4 w-4 text-indigo-500" />
                    CRM Interactions ({selectedInteractions.length})
                  </h4>
                  {selectedInteractions.length === 0 ? (
                    <p className="text-[color:var(--text-muted)]">
                      No interactions recorded.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {selectedInteractions.map((item, idx) => (
                        <div
                          key={idx}
                          className="rounded-lg border border-[color:var(--border-subtle)] p-3 space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-[color:var(--text-primary)]">
                              {item.subject || item.type}
                            </span>
                            <span className="text-xs text-[color:var(--text-muted)]">
                              {item.occurred_at || "Not available"}
                            </span>
                          </div>
                          <p className="text-[color:var(--text-secondary)]">
                            {item.notes}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </DrawerContent>
      </Drawer>
    </div>
  );
}

export default Leads;

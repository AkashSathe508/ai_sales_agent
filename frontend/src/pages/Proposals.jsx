import React, { useState, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { FileSpreadsheet, Sparkles } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert } from "@/components/ui/alert";
import { EmptyState } from "@/components/ui/empty-state";

import { ProposalTable } from "@/components/proposals/ProposalTable";
import { proposalService } from "@/services/proposalService";
import { useToast } from "@/context/ToastContext";

const STATUS_TABS = [
  { id: "all", label: "All" },
  { id: "Pending", label: "Pending approval" },
  { id: "Approved", label: "Approved" },
  { id: "Rejected", label: "Rejected" },
];

export function Proposals() {
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [searchTerm, setSearchTerm] = useState("");
  const [statusTab, setStatusTab] = useState("all");

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["proposals"],
    queryFn: () => proposalService.getProposals(),
  });

  const proposals = useMemo(
    () =>
      (data?.proposals || []).map((p) => {
        const rawValue =
          p.annualValue ??
          p.total_investment ??
          p.pricing?.reduce((sum, item) => sum + (item.total_price || 0), 0) ??
          null;
        const approvalStatus = p.approvalStatus || p.status || "Pending";
        const roi = p.roi?.roi_percentage;
        return {
          id: p.id || p.proposal_id,
          customer:
            p.customer ||
            p.customer_information?.company_name ||
            "Not available",
          leadId: p.leadId || p.lead_id || "Not available",
          rawValue: rawValue || 0,
          value:
            rawValue == null
              ? "Not available"
              : `$${rawValue.toLocaleString()}`,
          rawRoi: roi,
          roi: roi == null ? "Not available" : `${roi}%`,
          status: p.status || approvalStatus,
          approvalStatus,
          createdAt: p.created_at ? p.created_at.slice(0, 10) : "Not available",
        };
      }),
    [data],
  );

  const filteredProposals = useMemo(() => {
    return proposals.filter((prop) => {
      const matchSearch =
        !searchTerm ||
        prop.customer.toLowerCase().includes(searchTerm.toLowerCase()) ||
        prop.id.toLowerCase().includes(searchTerm.toLowerCase()) ||
        prop.leadId.toLowerCase().includes(searchTerm.toLowerCase());
      const matchStatus =
        statusTab === "all" ||
        prop.approvalStatus.toLowerCase() === statusTab.toLowerCase();
      return matchSearch && matchStatus;
    });
  }, [proposals, searchTerm, statusTab]);

  const handleGenerateProposal = () => {
    navigate("/workspace", {
      state: { initialPrompt: "Prepare a proposal for LEAD-001" },
    });
  };

  const handleDownloadPPTX = async (proposalId) => {
    try {
      await proposalService.downloadPresentation(proposalId);
      addToast(`Downloaded ${proposalId}.pptx`);
    } catch (err) {
      addToast(err.message || "Presentation download failed", "error");
    }
  };

  const pendingCount = proposals.filter(
    (p) => p.approvalStatus.toLowerCase() === "pending",
  ).length;
  const approvedCount = proposals.filter(
    (p) => p.approvalStatus.toLowerCase() === "approved",
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
            <FileSpreadsheet className="h-5 w-5 text-indigo-500" />
            Proposals
          </h2>
          <p className="text-sm text-[color:var(--text-muted)] mt-1">
            Review generated proposals, approve or reject pending drafts, and
            download PowerPoint decks.
          </p>
        </div>

        <Button
          size="sm"
          onClick={handleGenerateProposal}
          className="gap-2 font-semibold self-start sm:self-auto"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Draft Proposal in Workspace
        </Button>
      </div>

      {/* Status Tabs & Search */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="Filter proposals by status"
          className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[color:var(--border-subtle)] bg-[color:var(--bg-surface)] p-1 shadow-subtle"
        >
          {STATUS_TABS.map((tab) => {
            const count =
              tab.id === "all"
                ? proposals.length
                : tab.id === "Pending"
                  ? pendingCount
                  : tab.id === "Approved"
                    ? approvedCount
                    : proposals.length - pendingCount - approvedCount;
            const active = statusTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setStatusTab(tab.id)}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-[color:var(--text-secondary)] hover:bg-slate-100 hover:text-[color:var(--text-primary)] dark:hover:bg-slate-800"
                }`}
              >
                {tab.label} ({count})
              </button>
            );
          })}
        </div>

        <div className="w-full sm:w-72">
          <Input
            aria-label="Search proposals"
            placeholder="Search by ID, customer, or lead..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="h-9"
          />
        </div>
      </div>

      {error && (
        <Alert
          variant="danger"
          title="Unable to load proposals"
          action={
            <Button size="sm" variant="outline" onClick={() => refetch()}>
              Retry
            </Button>
          }
        >
          {error.message}
        </Alert>
      )}

      <Card className="overflow-hidden">
        {isLoading ? (
          <div className="p-6 space-y-3">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : proposals.length === 0 ? (
          <EmptyState
            icon={FileSpreadsheet}
            title="No proposals yet"
            description="Generate your first enterprise proposal in the AI Workspace to review ROI, pricing, and approval status."
            actionLabel="Draft Proposal"
            onAction={handleGenerateProposal}
          />
        ) : (
          <ProposalTable
            proposals={filteredProposals}
            onRequestApproval={(id) => navigate(`/proposals/${id}`)}
            onDownloadPPTX={handleDownloadPPTX}
          />
        )}
      </Card>
    </div>
  );
}

export default Proposals;

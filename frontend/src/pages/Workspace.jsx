import React, { useState, useEffect } from "react";
import { useLocation } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Sparkles,
  Bot,
  AlertCircle,
  History,
  X,
  Clock,
  Copy,
  FileDown,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

import { ExecutionTimeline } from "@/components/agents/ExecutionTimeline";
import { SupervisorRoutingCard } from "@/components/agents/SupervisorRoutingCard";
import { ToolExecutionTelemetry } from "@/components/agents/ToolExecutionTelemetry";
import { EvidenceSourcesViewer } from "@/components/agents/EvidenceSourcesViewer";
import { StructuredResultCard } from "@/components/agents/StructuredResultCard";
import { WorkspacePromptBox } from "@/components/agents/WorkspacePromptBox";
import { agentService } from "@/services/agentService";
import { leadService } from "@/services/leadService";
import { proposalService } from "@/services/proposalService";
import { useToast } from "@/context/ToastContext";
import { useAuth } from "@/context/AuthContext";

function mapStageToTimeline(stageName) {
  if (
    stageName === "qualification" ||
    stageName === "intelligence" ||
    stageName === "proposal"
  ) {
    return "specialized";
  }
  if (stageName === "presentation") {
    return "approval_checkpoint";
  }
  return stageName;
}

export function Workspace() {
  const location = useLocation();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDecide = ["admin", "manager"].includes(
    (user?.role || "").toLowerCase(),
  );

  const [activeRun, setActiveRun] = useState(null);
  const [activeTab, setActiveTab] = useState("summary");
  const [proposalStatusOverride, setProposalStatusOverride] = useState(null);
  const [executionStage, setExecutionStage] = useState("idle");
  const [executionStatus, setExecutionStatus] = useState("idle");
  const [errorMessage, setErrorMessage] = useState(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);

  const initialPrompt = location.state?.initialPrompt || "Qualify LEAD-001.";

  const { data: healthData, isError: healthError } = useQuery({
    queryKey: ["api-health"],
    queryFn: () => agentService.getHealth(),
    retry: false,
  });
  const backendOnline = Boolean(healthData && !healthError);

  const { data: leadsData } = useQuery({
    queryKey: ["leads"],
    queryFn: () => leadService.getLeads(),
  });
  const leads = leadsData?.leads || [];

  const {
    data: runsData,
    isLoading: runsLoading,
    error: runsError,
  } = useQuery({
    queryKey: ["agent-runs"],
    queryFn: () => agentService.listRuns(),
  });
  const runs = runsData?.runs || [];

  useEffect(() => {
    const targetRunId = location.state?.runId;
    if (!targetRunId) return;
    let cancelled = false;
    agentService
      .getRunStatus(targetRunId)
      .then((res) => {
        if (cancelled) return;
        const resultData = res?.result || res;
        setActiveRun(resultData);
        setActiveTab("summary");
        setProposalStatusOverride(null);
        setExecutionStatus("completed");
        setExecutionStage("output_guardrails");
      })
      .catch((err) => {
        if (!cancelled)
          setErrorMessage(err.message || "Unable to load agent run");
      });
    return () => {
      cancelled = true;
    };
  }, [location.state?.runId]);

  useEffect(() => {
    if (!historyOpen) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") setHistoryOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [historyOpen]);

  const approveMutation = useMutation({
    mutationFn: (proposalId) =>
      proposalService.approveProposal(proposalId, {
        reason: "Approved from AI Workspace",
      }),
    onSuccess: (data) => {
      setProposalStatusOverride(data?.proposal?.status || "Approved");
      queryClient.invalidateQueries({ queryKey: ["proposals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast("Proposal approved and presentation deck generated.");
    },
    onError: (err) => {
      addToast(err.message || "Failed to approve proposal", "error");
    },
  });

  const handleDownloadPptx = async (proposalId) => {
    setIsDownloading(true);
    try {
      await proposalService.downloadPresentation(proposalId);
      addToast(`Downloaded ${proposalId}.pptx`);
    } catch (err) {
      addToast(err.message || "Failed to download presentation", "error");
    } finally {
      setIsDownloading(false);
    }
  };

  const handleSelectRun = async (runId) => {
    setErrorMessage(null);
    try {
      const res = await agentService.getRunStatus(runId);
      setActiveRun(res?.result || res);
      setActiveTab("summary");
      setProposalStatusOverride(null);
      setExecutionStatus("completed");
      setExecutionStage("output_guardrails");
      setHistoryOpen(false);
    } catch (err) {
      addToast(err.message || "Unable to load run details", "error");
    }
  };

  const handleExecute = async ({
    query,
    autoApprove,
    requested_seats,
    roi_assumptions,
  }) => {
    setErrorMessage(null);
    setProposalStatusOverride(null);
    setExecutionStatus("running");
    setExecutionStage("request");

    try {
      const response = await agentService.runWorkflowStream(
        { query, auto_approve: autoApprove, requested_seats, roi_assumptions },
        (stageEvent) => {
          if (stageEvent?.stage) {
            setExecutionStage(mapStageToTimeline(stageEvent.stage));
          }
        },
      );
      const finalData = response?.result || response;
      setActiveRun(finalData);
      setActiveTab("summary");
      setExecutionStage("output_guardrails");
      setExecutionStatus("completed");
      queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
      queryClient.invalidateQueries({ queryKey: ["proposals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
    } catch (err) {
      setExecutionStatus("error");
      setErrorMessage(err.message || "Agent execution failed");
      setExecutionStage("idle");
    }
  };

  const handleCopySummary = async () => {
    if (!activeRun) return;
    const text =
      activeRun.proposal?.executive_summary ||
      activeRun.final_response ||
      JSON.stringify(activeRun, null, 2);
    try {
      await navigator.clipboard.writeText(text);
      addToast("Copied run summary to clipboard.");
    } catch {
      addToast("Clipboard copy failed.", "error");
    }
  };

  const handleExportJson = () => {
    if (!activeRun) return;
    const blob = new Blob([JSON.stringify(activeRun, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${activeRun.request_id || "agent_run"}.json`;
    a.click();
    URL.revokeObjectURL(url);
    addToast("Exported run output as JSON.");
  };

  const evidenceCount = activeRun?.retrieved_evidence?.length || 0;
  const toolCount = activeRun?.tool_results?.length || 0;
  const tabs = [
    { id: "summary", label: "Summary" },
    { id: "evidence", label: `Evidence (${evidenceCount})` },
    { id: "telemetry", label: `Tool Telemetry (${toolCount})` },
    { id: "raw", label: "Raw JSON" },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-indigo-500" />
            AI Workspace
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
            Dispatch prompts to the LangGraph Supervisor. Real-time SSE stage
            trace, routing decision, evidence citations, and inline proposal
            approval.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
          <Button
            size="sm"
            variant="outline"
            onClick={() => setHistoryOpen(true)}
            className="gap-1.5 text-xs"
          >
            <History className="h-3.5 w-3.5" />
            Run History ({runs.length})
          </Button>
          {backendOnline ? (
            <Badge variant="success" dot className="text-xs">
              API Connected
            </Badge>
          ) : (
            <Badge variant="warning" dot className="text-xs">
              API Offline
            </Badge>
          )}
        </div>
      </div>

      <WorkspacePromptBox
        onSubmit={handleExecute}
        isLoading={executionStatus === "running"}
        initialPrompt={initialPrompt}
        leads={leads}
      />

      <ExecutionTimeline
        currentStage={executionStage}
        status={executionStatus}
      />

      {errorMessage && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200 flex items-center gap-2.5"
        >
          <AlertCircle className="h-4 w-4 text-rose-600 dark:text-rose-400 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {activeRun ? (
        <div className="space-y-5">
          {/* Result Tabs & Export Actions */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3 dark:border-slate-800">
            <div className="flex flex-wrap items-center gap-1.5" role="tablist">
              {tabs.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={activeTab === tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                    activeTab === tab.id
                      ? "bg-indigo-600 text-white shadow-sm"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-900 dark:hover:text-slate-100"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2">
              <Button
                size="xs"
                variant="outline"
                onClick={handleCopySummary}
                className="gap-1.5"
              >
                <Copy className="h-3 w-3" />
                Copy
              </Button>
              <Button
                size="xs"
                variant="outline"
                onClick={handleExportJson}
                className="gap-1.5"
              >
                <FileDown className="h-3 w-3" />
                Export JSON
              </Button>
            </div>
          </div>

          {activeTab === "summary" && (
            <div className="space-y-6">
              <SupervisorRoutingCard
                decision={activeRun.supervisor_decision}
                intent={activeRun.intent}
              />

              <StructuredResultCard
                result={activeRun}
                proposalStatus={proposalStatusOverride}
                onApprove={
                  canDecide ? (id) => approveMutation.mutate(id) : undefined
                }
                onDownloadPptx={handleDownloadPptx}
                isApproving={approveMutation.isPending}
                isDownloading={isDownloading}
              />

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <ToolExecutionTelemetry
                  toolResults={activeRun.tool_results || []}
                />
                <EvidenceSourcesViewer
                  evidence={activeRun.retrieved_evidence || []}
                />
              </div>
            </div>
          )}

          {activeTab === "evidence" && (
            <EvidenceSourcesViewer
              evidence={activeRun.retrieved_evidence || []}
            />
          )}

          {activeTab === "telemetry" && (
            <ToolExecutionTelemetry
              toolResults={activeRun.tool_results || []}
            />
          )}

          {activeTab === "raw" && (
            <Card>
              <CardContent className="p-4">
                <pre className="max-h-[32rem] overflow-auto rounded-lg bg-slate-950 p-4 font-mono text-[11px] text-slate-100">
                  {JSON.stringify(activeRun, null, 2)}
                </pre>
              </CardContent>
            </Card>
          )}
        </div>
      ) : (
        <Card className="border-dashed border-2 border-slate-200 dark:border-slate-800 bg-slate-50/40 dark:bg-slate-900/20">
          <CardContent className="p-10 text-center flex flex-col items-center justify-center space-y-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-400">
              <Bot className="h-6 w-6" />
            </div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
              Ready to Execute Multi-Agent Sales Workflow
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md">
              Submit a prompt above or open Run History to inspect a previous
              execution.
            </p>
          </CardContent>
        </Card>
      )}

      {/* Run History Drawer */}
      {historyOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/50 backdrop-blur-sm">
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Agent Run History"
            className="w-full max-w-md bg-white dark:bg-slate-950 border-l border-slate-200 dark:border-slate-800 h-full flex flex-col shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 p-4">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-indigo-500" />
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Run History
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setHistoryOpen(false)}
                aria-label="Close run history"
                className="rounded-md p-1 text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:bg-slate-900 dark:hover:text-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-2.5">
              {runsLoading && (
                <p className="text-xs text-slate-500">Loading past runs...</p>
              )}
              {runsError && (
                <p className="text-xs text-rose-600">
                  Unable to load run history.
                </p>
              )}
              {!runsLoading && !runsError && runs.length === 0 && (
                <p className="text-xs text-slate-500">No persisted runs yet.</p>
              )}
              {runs.map((run) => (
                <button
                  key={run.run_id}
                  type="button"
                  onClick={() => handleSelectRun(run.run_id)}
                  className="w-full text-left rounded-lg border border-slate-200 p-3 hover:border-indigo-400 hover:bg-slate-50/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:hover:border-indigo-700 dark:hover:bg-slate-900/60 transition-colors space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate">
                      {run.query}
                    </span>
                    <Badge
                      variant={
                        run.status === "completed"
                          ? "success"
                          : run.status === "failed" || run.status === "error"
                            ? "destructive"
                            : "secondary"
                      }
                      className="text-[10px] shrink-0"
                    >
                      {run.status}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-2 text-[11px] text-slate-500">
                    <span>{run.intent || "unknown"}</span>
                    <span>•</span>
                    <span className="flex items-center gap-1 tabular-nums">
                      <Clock className="h-3 w-3" />
                      {run.latency_ms != null
                        ? `${Math.round(run.latency_ms)}ms`
                        : "Not available"}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Workspace;

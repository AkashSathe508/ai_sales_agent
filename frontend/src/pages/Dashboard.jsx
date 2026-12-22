import React from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import {
  Sparkles,
  Target,
  FileSpreadsheet,
  Clock,
  TrendingUp,
  ArrowRight,
  AlertCircle,
  CheckCircle2,
  Play,
  Upload,
  Activity,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip as RechartsTooltip,
  CartesianGrid,
} from "recharts";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Alert } from "@/components/ui/alert";
import { agentService } from "@/services/agentService";
import { useAuth } from "@/context/AuthContext";
import { FollowUpsWidget } from "@/components/reminders/FollowUpsWidget";

function getGreetingPrefix() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function formatTodayDate() {
  return new Date().toLocaleDateString(undefined, {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

function formatCurrency(val) {
  if (val == null || Number.isNaN(Number(val))) return "Not available";
  return `$${Number(val).toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

export function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const reduceMotion = useReducedMotion();

  const {
    data: summary,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => agentService.getDashboardSummary(),
  });

  const firstName = String(user?.full_name || "there")
    .trim()
    .split(/\s+/)[0];
  const greeting = `${getGreetingPrefix()}, ${firstName}`;

  const pendingCount = summary?.pending_approvals ?? 0;
  const openLeads = summary?.open_leads ?? 0;
  const totalPipeline = summary?.total_pipeline_value ?? 0;

  const summaryLine = isLoading
    ? "Loading live workspace telemetry..."
    : `${pendingCount} proposal${pendingCount === 1 ? "" : "s"} awaiting approval • ${openLeads} open lead${openLeads === 1 ? "" : "s"} • ${formatCurrency(totalPipeline)} active proposal value`;

  const quickActions = [
    {
      label: "Qualify a lead",
      icon: Target,
      onClick: () =>
        navigate("/workspace", {
          state: {
            initialPrompt: "Qualify LEAD-001 for our enterprise solution",
          },
        }),
    },
    {
      label: "Draft a proposal",
      icon: FileSpreadsheet,
      onClick: () =>
        navigate("/workspace", {
          state: { initialPrompt: "Prepare a proposal for LEAD-001" },
        }),
    },
    {
      label: "Upload knowledge",
      icon: Upload,
      onClick: () => navigate("/documents"),
    },
    {
      label: "Open AI Workspace",
      icon: Sparkles,
      primary: true,
      onClick: () => navigate("/workspace"),
    },
  ];

  const kpis = [
    {
      label: "Open Leads",
      value: summary?.open_leads ?? "Not available",
      sub:
        summary?.qualified_leads != null
          ? `${summary.qualified_leads} qualified`
          : undefined,
      icon: Target,
      color: "text-indigo-600 dark:text-indigo-400",
      bg: "bg-indigo-50 dark:bg-indigo-950/50",
    },
    {
      label: "Proposals",
      value: summary?.proposals ?? "Not available",
      sub:
        summary?.total_pipeline_value != null
          ? `${formatCurrency(summary.total_pipeline_value)} active value`
          : undefined,
      icon: FileSpreadsheet,
      color: "text-sky-600 dark:text-sky-400",
      bg: "bg-sky-50 dark:bg-sky-950/50",
    },
    {
      label: "Pending Approvals",
      value: summary?.pending_approvals ?? "Not available",
      sub:
        summary?.approved_proposals != null
          ? `${summary.approved_proposals} approved`
          : undefined,
      icon: Clock,
      color: "text-amber-600 dark:text-amber-400",
      bg: "bg-amber-50 dark:bg-amber-950/50",
    },
    {
      label: "Avg Verified ROI",
      value:
        summary?.average_roi_percentage != null
          ? `${summary.average_roi_percentage.toFixed(1)}%`
          : "Not available",
      sub:
        summary?.roi_sample_count > 0
          ? `Across ${summary.roi_sample_count} proposal${summary.roi_sample_count === 1 ? "" : "s"}`
          : "No ROI calculations yet",
      icon: TrendingUp,
      color: "text-emerald-600 dark:text-emerald-400",
      bg: "bg-emerald-50 dark:bg-emerald-950/50",
    },
  ];

  const awaiting = summary?.awaiting_approval || [];
  const recentRuns = summary?.recent_runs || [];
  const recentActivities = summary?.recent_activities || [];
  const statusData = summary?.proposals_by_status || [];
  const industryData = summary?.leads_by_industry || [];
  const hasProposalChartData = statusData.some((d) => d.count > 0);
  const hasIndustryChartData = industryData.length > 0;

  const chartTooltipProps = {
    cursor: { fill: "rgba(99, 102, 241, 0.08)" },
    contentStyle: {
      backgroundColor: "hsl(var(--popover))",
      borderColor: "hsl(var(--border))",
      borderRadius: "0.5rem",
      color: "hsl(var(--popover-foreground))",
      fontSize: "12px",
      boxShadow: "0 4px 12px rgba(0, 0, 0, 0.12)",
    },
    itemStyle: { color: "hsl(var(--popover-foreground))" },
  };

  return (
    <div className="space-y-6">
      {/* Greeting Header & Quick Actions */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-[var(--glass-border-subtle)] pb-5">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            {formatTodayDate()}
          </p>
          <h2
            data-testid="dashboard-greeting"
            className="text-2xl font-bold tracking-tight text-[var(--text-primary)] mt-1"
          >
            {greeting}
          </h2>
          <p className="text-sm text-[var(--text-muted)] mt-1">{summaryLine}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {quickActions.map((act) => {
            const Icon = act.icon;
            return (
              <Button
                key={act.label}
                size="sm"
                variant={act.primary ? "default" : "outline"}
                onClick={act.onClick}
                className="gap-1.5"
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {act.label}
              </Button>
            );
          })}
        </div>
      </div>

      {error && (
        <Alert
          variant="danger"
          title="Unable to load Command Center summary"
          action={
            <Button size="sm" variant="outline" onClick={() => refetch()}>
              Retry
            </Button>
          }
        >
          Check that the API server is running and try again.
        </Alert>
      )}

      {/* 4 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((kpi, idx) => {
          const Icon = kpi.icon;
          const motionProps = reduceMotion
            ? {}
            : {
                initial: { opacity: 0, y: 8 },
                animate: { opacity: 1, y: 0 },
                transition: { duration: 0.22, delay: idx * 0.04 },
              };
          return (
            <motion.div key={kpi.label} {...motionProps}>
              <Card className="h-full">
                <CardContent className="p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-[var(--text-muted)]">
                      {kpi.label}
                    </span>
                    <div
                      className={`flex h-8 w-8 items-center justify-center rounded-lg ${kpi.bg}`}
                    >
                      <Icon
                        className={`h-4 w-4 ${kpi.color}`}
                        aria-hidden="true"
                      />
                    </div>
                  </div>
                  {isLoading ? (
                    <Skeleton className="h-8 w-24 mt-3" />
                  ) : (
                    <div className="mt-2">
                      <div className="text-2xl font-bold tabular-nums text-[var(--text-primary)]">
                        {kpi.value}
                      </div>
                      {kpi.sub && (
                        <p className="text-xs text-[var(--text-muted)] mt-1">
                          {kpi.sub}
                        </p>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            </motion.div>
          );
        })}
      </div>

      {/* Real-Data Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-semibold">
              Proposals by Approval Status
            </CardTitle>
            <CardDescription>
              Live database distribution across your organization
            </CardDescription>
          </CardHeader>
          <CardContent className="h-56 text-[var(--text-muted)]">
            {isLoading ? (
              <Skeleton className="h-full w-full" />
            ) : !hasProposalChartData ? (
              <div className="flex h-full flex-col items-center justify-center rounded-lg border border-dashed border-[var(--glass-border-subtle)] text-center px-4">
                <p className="text-sm font-medium text-[var(--text-primary)]">
                  No proposals created yet
                </p>
                <p className="text-sm text-[var(--text-muted)] mt-1">
                  Run a proposal prompt in AI Workspace to populate status
                  analytics.
                </p>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={statusData}
                  margin={{ top: 10, right: 12, left: -16, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                  <XAxis
                    dataKey="status"
                    tick={{ fontSize: 12, fill: "currentColor" }}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 12, fill: "currentColor" }}
                  />
                  <RechartsTooltip {...chartTooltipProps} />
                  <Bar
                    dataKey="count"
                    fill="#6366f1"
                    maxBarSize={48}
                    radius={[6, 6, 0, 0]}
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-semibold">
              Pipeline Leads by Industry
            </CardTitle>
            <CardDescription>
              Active CRM accounts segmented by industry vertical
            </CardDescription>
          </CardHeader>
          <CardContent className="h-56 text-[var(--text-muted)]">
            {isLoading ? (
              <Skeleton className="h-full w-full" />
            ) : !hasIndustryChartData ? (
              <div className="flex h-full flex-col items-center justify-center rounded-lg border border-dashed border-[var(--glass-border-subtle)] text-center px-4">
                <p className="text-sm font-medium text-[var(--text-primary)]">
                  No CRM leads found
                </p>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={industryData}
                  margin={{ top: 10, right: 12, left: -16, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                  <XAxis
                    dataKey="industry"
                    tick={{ fontSize: 12, fill: "currentColor" }}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 12, fill: "currentColor" }}
                  />
                  <RechartsTooltip {...chartTooltipProps} />
                  <Bar
                    dataKey="count"
                    fill="#38bdf8"
                    maxBarSize={48}
                    radius={[6, 6, 0, 0]}
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Follow-ups Widget */}
      <FollowUpsWidget />

      {/* Awaiting Approval + Recent Runs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="pb-3 flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base font-semibold">
                Awaiting Your Approval
              </CardTitle>
              <CardDescription>
                Proposals pending human review before PPTX generation
              </CardDescription>
            </div>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => navigate("/proposals")}
              className="gap-1"
            >
              View all <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {isLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
              </div>
            ) : awaiting.length === 0 ? (
              <div className="rounded-lg border border-dashed border-[var(--glass-border-subtle)] p-6 text-center">
                <CheckCircle2
                  className="h-6 w-6 text-emerald-500 mx-auto mb-2"
                  aria-hidden="true"
                />
                <p className="text-sm font-medium text-[var(--text-primary)]">
                  No proposals awaiting approval
                </p>
                <p className="text-sm text-[var(--text-muted)] mt-1">
                  Generate a proposal in AI Workspace to review and approve it
                  here.
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  className="mt-3"
                  onClick={() =>
                    navigate("/workspace", {
                      state: {
                        initialPrompt: "Prepare a proposal for LEAD-001",
                      },
                    })
                  }
                >
                  Draft Proposal
                </Button>
              </div>
            ) : (
              awaiting.map((prop) => (
                <button
                  key={prop.proposal_id}
                  type="button"
                  onClick={() => navigate(`/proposals/${prop.proposal_id}`)}
                  className="w-full text-left flex items-center justify-between gap-3 rounded-lg border border-[var(--glass-border-subtle)] p-3.5 hover:border-[var(--brand-primary)] hover:bg-[var(--brand-soft)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring transition-colors"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-[var(--text-primary)] truncate">
                        {prop.customer || "Not available"}
                      </span>
                      <Badge variant="outline" className="font-mono text-xs">
                        {prop.proposal_id}
                      </Badge>
                    </div>
                    <p className="text-xs text-[var(--text-muted)] mt-0.5">
                      Lead: {prop.lead_id || "Not available"} •{" "}
                      {prop.roi?.roi_percentage != null
                        ? `ROI ${prop.roi.roi_percentage}%`
                        : "ROI Not available"}
                    </p>
                  </div>
                  <Badge variant="warning" className="shrink-0">
                    Pending
                  </Badge>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3 flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base font-semibold">
                Recent Runs
              </CardTitle>
              <CardDescription>
                Persisted LangGraph executions for this organization
              </CardDescription>
            </div>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => navigate("/workspace")}
              className="gap-1"
            >
              Workspace{" "}
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {isLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-14 w-full" />
                <Skeleton className="h-14 w-full" />
              </div>
            ) : recentRuns.length === 0 ? (
              <div className="rounded-lg border border-dashed border-[var(--glass-border-subtle)] p-6 text-center">
                <Sparkles
                  className="h-6 w-6 text-indigo-500 mx-auto mb-2"
                  aria-hidden="true"
                />
                <p className="text-sm font-medium text-[var(--text-primary)]">
                  No agent runs recorded yet
                </p>
                <p className="text-sm text-[var(--text-muted)] mt-1">
                  Run your first qualification, intelligence, or proposal
                  prompt.
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  className="mt-3"
                  onClick={() => navigate("/workspace")}
                >
                  Launch AI Workspace
                </Button>
              </div>
            ) : (
              recentRuns.slice(0, 6).map((run) => (
                <button
                  key={run.run_id}
                  type="button"
                  onClick={() =>
                    navigate("/workspace", { state: { runId: run.run_id } })
                  }
                  className="w-full text-left flex items-center justify-between gap-3 rounded-lg border border-[var(--glass-border-subtle)] p-3.5 hover:border-[var(--brand-primary)] hover:bg-[var(--brand-soft)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring transition-colors"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-[var(--text-primary)] truncate">
                      {run.query || "Agent run"}
                    </p>
                    <p className="text-xs text-[var(--text-muted)] mt-0.5">
                      Intent: {run.intent || "Not available"} • {run.run_id}
                    </p>
                  </div>
                  <Badge
                    variant={
                      run.status === "completed"
                        ? "success"
                        : run.status === "failed" || run.status === "error"
                          ? "destructive"
                          : "secondary"
                    }
                    className="shrink-0"
                  >
                    {run.status}
                  </Badge>
                </button>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Activities */}
      <Card>
        <CardHeader className="pb-3 flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-base font-semibold">
              Recent Activities
            </CardTitle>
            <CardDescription>
              Latest tool calls, approvals, and workflow audit events
            </CardDescription>
          </div>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => navigate("/workspace")}
            className="gap-1"
          >
            Workspace History{" "}
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : recentActivities.length === 0 ? (
            <div className="flex items-center justify-center gap-2 rounded-lg border border-dashed border-[var(--glass-border-subtle)] p-5 text-sm text-[var(--text-muted)]">
              <Activity
                className="h-4 w-4 text-[var(--text-muted)]"
                aria-hidden="true"
              />
              <span>No audit events recorded yet.</span>
            </div>
          ) : (
            <div className="divide-y divide-[var(--glass-border-subtle)]">
              {recentActivities.slice(0, 6).map((act) => (
                <div
                  key={act.id}
                  className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <Play
                      className="h-3.5 w-3.5 shrink-0 text-indigo-500"
                      aria-hidden="true"
                    />
                    <span className="font-medium text-[var(--text-primary)]">
                      {act.agent}
                    </span>
                    <span className="text-[var(--text-muted)] truncate">
                      {act.action}
                    </span>
                    <span className="font-mono text-xs text-[var(--text-muted)]">
                      {act.entity}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-xs tabular-nums text-[var(--text-muted)]">
                      {act.duration}
                    </span>
                    <Badge
                      variant={
                        act.status === "success" ? "success" : "secondary"
                      }
                    >
                      {act.status}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

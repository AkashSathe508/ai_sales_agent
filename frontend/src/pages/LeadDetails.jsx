import React, { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Pencil,
  Save,
  X,
  Sparkles,
  FileSpreadsheet,
  Trash2,
  CheckCircle2,
  MessageSquare,
  AlertCircle,
  Loader2,
  Building2,
  Target,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { leadService } from "@/services/leadService";
import { useToast } from "@/context/ToastContext";
import { useAuth } from "@/context/AuthContext";

const LEAD_STATUSES = [
  "new",
  "evaluating",
  "qualified",
  "converted",
  "disqualified",
];

const toText = (val) => (val === null || val === undefined ? "" : String(val));

const toTrimmedOrNull = (val) => {
  const cleaned = toText(val).trim();
  return cleaned || null;
};

function buildFormState(lead) {
  return {
    company_name: toText(lead?.company_name),
    industry: toText(lead?.industry),
    company_size: toText(lead?.company_size),
    annual_revenue: toText(lead?.annual_revenue),
    contact_name: toText(lead?.contact_name),
    contact_title: toText(lead?.contact_title),
    contact_email: toText(lead?.contact_email),
    current_solution: toText(lead?.current_solution),
    status: toText(lead?.status || "new").toLowerCase(),
    score: lead?.score ?? "",
    budget_range: toText(lead?.budget_range),
    timeline: toText(lead?.timeline),
    assigned_rep: toText(lead?.metadata?.assigned_rep),
    source: toText(lead?.metadata?.source),
    pain_points_text: Array.isArray(lead?.pain_points)
      ? lead.pain_points.join("\n")
      : "",
  };
}

export function LeadDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDelete = ["admin", "manager"].includes(
    (user?.role || "").toLowerCase(),
  );

  const [isEditing, setIsEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [formState, setFormState] = useState(() => buildFormState(null));

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["lead-detail", id],
    queryFn: () => leadService.getLeadById(id),
    enabled: Boolean(id),
  });

  const lead = data?.lead;
  const interactions = data?.interactions || [];

  useEffect(() => {
    if (lead && !isEditing) {
      setFormState(buildFormState(lead));
    }
  }, [lead, isEditing]);

  const updateMutation = useMutation({
    mutationFn: (payload) => leadService.updateLead(id, payload),
    onSuccess: (res) => {
      queryClient.setQueryData(["lead-detail", id], (prev) => ({
        ...(prev || {}),
        lead: res?.lead || prev?.lead,
      }));
      queryClient.invalidateQueries({ queryKey: ["lead-detail", id] });
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setIsEditing(false);
      addToast("Lead information updated.");
    },
    onError: (err) => {
      addToast(err.message || "Unable to update lead information", "error");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => leadService.deleteLead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast(`Deleted lead ${id}.`);
      navigate("/leads");
    },
    onError: (err) => {
      addToast(err.message || "Unable to delete lead", "error");
    },
  });

  const handleFieldChange = (field, value) => {
    setFormState((prev) => ({ ...prev, [field]: value }));
  };

  const handleStartEdit = () => {
    setFormState(buildFormState(lead));
    setIsEditing(true);
  };

  const handleCancelEdit = () => {
    setFormState(buildFormState(lead));
    setIsEditing(false);
  };

  const handleSaveSubmit = (e) => {
    e.preventDefault();
    const companyName = toText(formState.company_name).trim();
    if (companyName.length < 2) {
      addToast("Company name must be at least 2 characters.", "error");
      return;
    }

    const parsedScore =
      formState.score === "" ||
      formState.score === null ||
      formState.score === undefined
        ? null
        : Math.max(0, Math.min(100, Number(formState.score)));
    if (parsedScore !== null && Number.isNaN(parsedScore)) {
      addToast("BANT score must be a valid number between 0 and 100.", "error");
      return;
    }

    const painPoints = toText(formState.pain_points_text)
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);

    updateMutation.mutate({
      company_name: companyName,
      industry: toTrimmedOrNull(formState.industry),
      company_size: toTrimmedOrNull(formState.company_size),
      annual_revenue: toTrimmedOrNull(formState.annual_revenue),
      contact_name: toTrimmedOrNull(formState.contact_name),
      contact_title: toTrimmedOrNull(formState.contact_title),
      contact_email: toTrimmedOrNull(formState.contact_email),
      current_solution: toTrimmedOrNull(formState.current_solution),
      status: formState.status,
      score: parsedScore,
      budget_range: toTrimmedOrNull(formState.budget_range),
      timeline: toTrimmedOrNull(formState.timeline),
      assigned_rep: toTrimmedOrNull(formState.assigned_rep),
      source: toTrimmedOrNull(formState.source),
      pain_points: painPoints,
    });
  };

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-44 w-full" />
        <Skeleton className="h-44 w-full" />
      </div>
    );
  }

  if (error || !lead) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => navigate("/leads")}
          className="gap-1.5 text-xs"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Leads
        </Button>
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error?.message || "Lead not found"}</span>
          </div>
          <Button size="xs" variant="outline" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      </div>
    );
  }

  const score = lead.score ?? 0;
  const priority = score >= 70 ? "High" : score >= 40 ? "Medium" : "Low";
  const statusLabel = lead.status
    ? lead.status[0].toUpperCase() + lead.status.slice(1)
    : "New";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div className="space-y-1">
          <button
            type="button"
            onClick={() => navigate("/leads")}
            className="inline-flex items-center gap-1 rounded text-xs text-slate-500 transition-colors hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:text-slate-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            All Leads
          </button>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {lead.company_name || "Lead Details"}
            </h2>
            <Badge variant="outline" className="font-mono text-xs">
              {lead.lead_id}
            </Badge>
            <Badge
              variant={
                statusLabel.toLowerCase() === "qualified"
                  ? "success"
                  : statusLabel.toLowerCase() === "evaluating"
                    ? "warning"
                    : "default"
              }
              className="text-xs"
            >
              {statusLabel}
            </Badge>
            <Badge
              variant={
                priority === "High"
                  ? "destructive"
                  : priority === "Medium"
                    ? "warning"
                    : "secondary"
              }
              className="text-xs"
            >
              {priority} Priority ({score}/100)
            </Badge>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {lead.industry || "Industry not specified"} • Assigned Rep:{" "}
            {lead.metadata?.assigned_rep || "Unassigned"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
          {!isEditing ? (
            <Button
              size="sm"
              variant="outline"
              onClick={handleStartEdit}
              className="gap-1.5 text-xs"
            >
              <Pencil className="h-3.5 w-3.5" />
              Edit Info
            </Button>
          ) : (
            <Button
              size="sm"
              variant="ghost"
              disabled={updateMutation.isPending}
              onClick={handleCancelEdit}
              className="gap-1.5 text-xs"
            >
              <X className="h-3.5 w-3.5" />
              Cancel
            </Button>
          )}
          <Button
            size="sm"
            onClick={() =>
              navigate("/workspace", {
                state: {
                  initialPrompt: `Qualify ${lead.lead_id} for our enterprise solution`,
                },
              })
            }
            className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Qualify in Workspace
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() =>
              navigate("/workspace", {
                state: {
                  initialPrompt: `Prepare a proposal for ${lead.lead_id}`,
                },
              })
            }
            className="gap-1.5 text-xs"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" />
            Draft Proposal
          </Button>
          {canDelete &&
            (confirmDelete ? (
              <div className="flex items-center gap-1.5">
                <Button
                  size="sm"
                  variant="destructive"
                  disabled={deleteMutation.isPending}
                  onClick={() => deleteMutation.mutate()}
                  className="gap-1 text-xs"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  {deleteMutation.isPending ? "Deleting..." : "Confirm Delete"}
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={deleteMutation.isPending}
                  onClick={() => setConfirmDelete(false)}
                  className="text-xs"
                >
                  Keep
                </Button>
              </div>
            ) : (
              <Button
                size="sm"
                variant="outline"
                onClick={() => setConfirmDelete(true)}
                className="gap-1.5 text-xs text-rose-600 border-rose-200 hover:bg-rose-50 hover:text-rose-700 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/40"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </Button>
            ))}
        </div>
      </div>

      {isEditing ? (
        <form onSubmit={handleSaveSubmit} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm flex items-center gap-2">
                <Pencil className="h-4 w-4 text-indigo-500" />
                Edit Company &amp; Lead Details
              </CardTitle>
              <CardDescription className="text-xs">
                Update company profile, contact details, BANT attributes, and
                documented pain points.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-company-name"
                  >
                    Company Name *
                  </label>
                  <Input
                    id="lead-company-name"
                    value={formState.company_name}
                    onChange={(e) =>
                      handleFieldChange("company_name", e.target.value)
                    }
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-industry"
                  >
                    Industry
                  </label>
                  <Input
                    id="lead-industry"
                    value={formState.industry}
                    onChange={(e) =>
                      handleFieldChange("industry", e.target.value)
                    }
                    placeholder="e.g. Healthcare SaaS"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-company-size"
                  >
                    Company Size
                  </label>
                  <Input
                    id="lead-company-size"
                    value={formState.company_size}
                    onChange={(e) =>
                      handleFieldChange("company_size", e.target.value)
                    }
                    placeholder="e.g. 250 employees"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-revenue"
                  >
                    Annual Revenue
                  </label>
                  <Input
                    id="lead-revenue"
                    value={formState.annual_revenue}
                    onChange={(e) =>
                      handleFieldChange("annual_revenue", e.target.value)
                    }
                    placeholder="e.g. $25M"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-current-solution"
                  >
                    Current Solution
                  </label>
                  <Input
                    id="lead-current-solution"
                    value={formState.current_solution}
                    onChange={(e) =>
                      handleFieldChange("current_solution", e.target.value)
                    }
                    placeholder="e.g. Spreadsheets & Legacy CRM"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-source"
                  >
                    Lead Source
                  </label>
                  <Input
                    id="lead-source"
                    value={formState.source}
                    onChange={(e) =>
                      handleFieldChange("source", e.target.value)
                    }
                    placeholder="e.g. Knowledge Base, CRM"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-contact-name"
                  >
                    Primary Contact Name
                  </label>
                  <Input
                    id="lead-contact-name"
                    value={formState.contact_name}
                    onChange={(e) =>
                      handleFieldChange("contact_name", e.target.value)
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-contact-title"
                  >
                    Contact Role / Authority
                  </label>
                  <Input
                    id="lead-contact-title"
                    value={formState.contact_title}
                    onChange={(e) =>
                      handleFieldChange("contact_title", e.target.value)
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-contact-email"
                  >
                    Contact Email
                  </label>
                  <Input
                    id="lead-contact-email"
                    type="email"
                    value={formState.contact_email}
                    onChange={(e) =>
                      handleFieldChange("contact_email", e.target.value)
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-budget"
                  >
                    Budget Range
                  </label>
                  <Input
                    id="lead-budget"
                    value={formState.budget_range}
                    onChange={(e) =>
                      handleFieldChange("budget_range", e.target.value)
                    }
                    placeholder="e.g. $95,000 - $150,000"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-timeline"
                  >
                    Timeline
                  </label>
                  <Input
                    id="lead-timeline"
                    value={formState.timeline}
                    onChange={(e) =>
                      handleFieldChange("timeline", e.target.value)
                    }
                    placeholder="e.g. Q1 rollout (6 weeks)"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-rep"
                  >
                    Assigned Rep
                  </label>
                  <Input
                    id="lead-rep"
                    value={formState.assigned_rep}
                    onChange={(e) =>
                      handleFieldChange("assigned_rep", e.target.value)
                    }
                    placeholder="e.g. Unassigned"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-status"
                  >
                    Status
                  </label>
                  <Select
                    id="lead-status"
                    value={formState.status}
                    onChange={(e) =>
                      handleFieldChange("status", e.target.value)
                    }
                    className="w-full"
                  >
                    {LEAD_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st[0].toUpperCase() + st.slice(1)}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="lead-score"
                  >
                    BANT Score (0–100)
                  </label>
                  <Input
                    id="lead-score"
                    type="number"
                    min={0}
                    max={100}
                    value={formState.score}
                    onChange={(e) => handleFieldChange("score", e.target.value)}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="lead-pain-points"
                >
                  Documented Pain Points (one per line)
                </label>
                <textarea
                  id="lead-pain-points"
                  rows={4}
                  value={formState.pain_points_text}
                  onChange={(e) =>
                    handleFieldChange("pain_points_text", e.target.value)
                  }
                  placeholder="Enter each business pain point on its own line..."
                  className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleCancelEdit}
                  disabled={updateMutation.isPending}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  disabled={updateMutation.isPending}
                  className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                >
                  {updateMutation.isPending ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Save className="h-3.5 w-3.5" />
                  )}
                  Save Changes
                </Button>
              </div>
            </CardContent>
          </Card>
        </form>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left 2 columns: Profile, BANT Scorecard, Pain Points */}
          <div className="lg:col-span-2 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="text-sm flex items-center gap-2">
                  <Building2 className="h-4 w-4 text-indigo-500" />
                  Company &amp; Contact Overview
                </CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Primary Contact
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-slate-100 block">
                    {lead.contact_name || "Not available"}
                  </span>
                  <span className="text-slate-500 block">
                    {lead.contact_title || "Title not available"}
                  </span>
                </div>
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Contact Email
                  </span>
                  <span className="font-medium break-all text-slate-900 dark:text-slate-100 block">
                    {lead.contact_email || "Not available"}
                  </span>
                </div>
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Company Profile
                  </span>
                  <span className="text-slate-800 dark:text-slate-200 block">
                    Size: {lead.company_size || "Not available"}
                  </span>
                  <span className="text-slate-500 block">
                    Annual Revenue:{" "}
                    {lead.annual_revenue !== null &&
                    lead.annual_revenue !== undefined &&
                    lead.annual_revenue !== ""
                      ? typeof lead.annual_revenue === "number"
                        ? `$${lead.annual_revenue.toLocaleString()}`
                        : lead.annual_revenue
                      : "Not available"}
                  </span>
                </div>
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Current Solution &amp; Source
                  </span>
                  <span className="text-slate-800 dark:text-slate-200 block">
                    {lead.current_solution || "Not available"}
                  </span>
                  <span className="text-slate-500 block">
                    Source: {lead.metadata?.source || "CRM"}
                  </span>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm flex items-center gap-2">
                  <Target className="h-4 w-4 text-emerald-500" />
                  BANT Scorecard
                </CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3.5">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Budget
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-slate-100 mt-1 block">
                    {lead.budget_range || "Not available"}
                  </span>
                </div>
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3.5">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Authority
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-slate-100 mt-1 block">
                    {lead.contact_title || "Not available"}
                  </span>
                </div>
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3.5">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Need
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-slate-100 mt-1 block">
                    {lead.pain_points?.length
                      ? `${lead.pain_points.length} documented pain points`
                      : "Not available"}
                  </span>
                </div>
                <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3.5">
                  <span className="text-[10px] font-semibold uppercase text-slate-400 block">
                    Timeline
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-slate-100 mt-1 block">
                    {lead.timeline || "Not available"}
                  </span>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">
                  Documented Pain Points
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs">
                {!lead.pain_points || lead.pain_points.length === 0 ? (
                  <p className="text-slate-500">
                    No pain points recorded yet. Click Edit Info to add details.
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {lead.pain_points.map((pt, idx) => (
                      <li
                        key={idx}
                        className="flex items-start gap-2 rounded-lg bg-slate-50 dark:bg-slate-900 p-3 border border-slate-200/80 dark:border-slate-800"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5 text-indigo-500 shrink-0 mt-0.5" />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Right column: CRM Interactions */}
          <Card className="h-fit">
            <CardHeader>
              <CardTitle className="text-sm flex items-center gap-2">
                <MessageSquare className="h-4 w-4 text-indigo-500" />
                CRM Interactions ({interactions.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs">
              {interactions.length === 0 ? (
                <p className="text-slate-500">No interactions recorded.</p>
              ) : (
                <div className="space-y-3">
                  {interactions.map((item, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-800 dark:text-slate-200">
                          {item.subject || item.type}
                        </span>
                        <span className="text-[10px] text-slate-400 shrink-0">
                          {item.occurred_at || "Not available"}
                        </span>
                      </div>
                      <p className="text-slate-600 dark:text-slate-400">
                        {item.notes}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

export default LeadDetails;

import React from "react";
import { useNavigate } from "react-router-dom";
import {
  FileCheck,
  Target,
  BrainCircuit,
  DollarSign,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  Download,
  ArrowRight,
  HelpCircle,
  Loader2,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ReminderConfirmationCard } from "@/components/reminders/ReminderConfirmationCard";

export function StructuredResultCard({
  result,
  proposalStatus,
  onApprove,
  onDownloadPptx,
  isApproving = false,
  isDownloading = false,
}) {
  const navigate = useNavigate();

  if (!result) return null;

  const {
    intent,
    proposal,
    qualification_result,
    intelligence_result,
    reminder_result,
    roi_result,
    pricing_result,
    approval_state,
    final_response,
  } = result;

  // 0. Reminder Confirmation Card
  if (reminder_result || intent === "reminder") {
    if (reminder_result) {
      return (
        <ReminderConfirmationCard
          reminderResult={reminder_result}
          entityLabel={reminder_result.entity_label}
        />
      );
    }
  }

  // 1. Enterprise Proposal Result
  if (proposal || intent === "proposal_generation" || intent === "proposal") {
    const propId = proposal?.proposal_id;
    const summary = proposal?.executive_summary || "Not available";
    const annualSavings = roi_result?.annual_savings;
    const roiPct = roi_result?.roi_percentage;
    const payback =
      roi_result?.payback_period_years != null
        ? `${(roi_result.payback_period_years * 12).toFixed(1)} months`
        : "Not available";
    const rawStatus =
      proposalStatus ||
      approval_state?.status ||
      proposal?.approval_status ||
      "pending";
    const normalizedStatus = String(rawStatus).toLowerCase();
    const isApproved = normalizedStatus === "approved";
    const isRejected = normalizedStatus === "rejected";

    return (
      <Card className="overflow-hidden border-indigo-200 dark:border-indigo-900/80 shadow-premium">
        <div className="border-b border-indigo-100 bg-gradient-to-r from-indigo-50/80 via-white to-transparent p-4 dark:border-indigo-950 dark:from-indigo-950/40 dark:via-slate-900">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
                <FileCheck className="h-4 w-4" />
              </div>
              <div>
                <CardTitle className="text-sm font-bold flex items-center gap-2">
                  Generated Proposal
                  {propId && (
                    <Badge variant="outline" className="font-mono text-xs">
                      {propId}
                    </Badge>
                  )}
                </CardTitle>
                <CardDescription className="text-xs">
                  Deterministic ROI Engine • Catalog Pricing
                </CardDescription>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <Badge
                variant={
                  isApproved
                    ? "success"
                    : isRejected
                      ? "destructive"
                      : "warning"
                }
                className="text-xs capitalize"
              >
                {normalizedStatus}
              </Badge>
              {propId && (
                <Button
                  size="xs"
                  variant="outline"
                  onClick={() => navigate(`/proposals/${propId}`)}
                  className="gap-1 text-xs"
                >
                  Open Detail <ArrowRight className="h-3 w-3" />
                </Button>
              )}
            </div>
          </div>
        </div>

        <CardContent className="p-5 space-y-5 text-xs">
          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
              Executive Summary
            </h4>
            <p className="text-[13px] text-slate-700 dark:text-slate-200 leading-relaxed bg-slate-50 dark:bg-slate-900/50 p-3.5 rounded-lg border border-slate-200/80 dark:border-slate-800">
              {summary}
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="p-3.5 rounded-lg bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200/80 dark:border-emerald-900/40">
              <span className="text-[10px] uppercase tracking-wider text-emerald-800 dark:text-emerald-300 font-semibold block">
                Deterministic ROI
              </span>
              <span className="text-2xl font-bold tabular-nums text-emerald-600 dark:text-emerald-400 mt-1 block">
                {roiPct == null ? "Not available" : `${roiPct}%`}
              </span>
            </div>

            <div className="p-3.5 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <span className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold block">
                Annual Cost Savings
              </span>
              <span className="text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-100 mt-1 block">
                {annualSavings == null
                  ? "Not available"
                  : `$${annualSavings.toLocaleString()}`}
              </span>
            </div>

            <div className="p-3.5 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <span className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold block">
                Payback Period
              </span>
              <span className="text-2xl font-bold tabular-nums text-slate-900 dark:text-slate-100 mt-1 block">
                {payback}
              </span>
            </div>
          </div>

          {pricing_result && (
            <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
              <h4 className="font-semibold text-slate-800 dark:text-slate-200 mb-2 flex items-center gap-1.5">
                <DollarSign className="h-3.5 w-3.5 text-indigo-500" />
                Verified Catalog Pricing
              </h4>
              <div className="space-y-1.5">
                {(Array.isArray(pricing_result)
                  ? pricing_result
                  : [pricing_result]
                ).map((item, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between p-2 rounded bg-slate-50 dark:bg-slate-900/60 border border-slate-200/80 dark:border-slate-800"
                  >
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {item.product_name || item.name || "Not available"}
                    </span>
                    <span className="font-bold tabular-nums text-slate-900 dark:text-slate-100 font-mono">
                      {item.total_price == null && item.price == null
                        ? "Not available"
                        : `$${(item.total_price ?? item.price).toLocaleString()}`}{" "}
                      {item.currency || "USD"}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Inline Approval & PPTX Action Bar */}
          {propId && (
            <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-200 dark:border-slate-800">
              <div className="text-[11px] text-slate-500 flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-emerald-500" />
                {isApproved
                  ? "Approved — presentation deck ready for download."
                  : isRejected
                    ? "Proposal was rejected."
                    : "Pending approval before presentation generation."}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => navigate(`/proposals/${propId}`)}
                  className="text-xs"
                >
                  {isApproved || isRejected
                    ? "View Proposal"
                    : "Send for Approval"}
                </Button>
                {!isApproved && !isRejected && onApprove && (
                  <Button
                    size="sm"
                    disabled={isApproving}
                    onClick={() => onApprove(propId)}
                    className="gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                  >
                    {isApproving ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    )}
                    Approve & Generate PPTX
                  </Button>
                )}
                {isApproved && onDownloadPptx && (
                  <Button
                    size="sm"
                    disabled={isDownloading}
                    onClick={() => onDownloadPptx(propId)}
                    className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                  >
                    {isDownloading ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Download className="h-3.5 w-3.5" />
                    )}
                    Download PPTX
                  </Button>
                )}
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  // 2. Lead Qualification Result
  if (
    qualification_result ||
    intent === "lead_qualification" ||
    intent === "qualification"
  ) {
    const qual = qualification_result || {};
    const leadId = qual.lead_id || result.lead_id || "Not available";
    const score =
      qual.qualification_score ??
      qual.score ??
      (qual.confidence != null ? Math.round(qual.confidence * 100) : null);
    const recommendation = qual.recommendation || "Not available";
    const risks = qual.risks || [];
    const missingInfo = qual.missing_information || [];

    return (
      <Card className="overflow-hidden border-amber-200 dark:border-amber-900/60 shadow-premium">
        <div className="border-b border-amber-100 bg-gradient-to-r from-amber-50/80 via-white to-transparent p-4 dark:border-amber-950 dark:from-amber-950/40 dark:via-slate-900">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-500 text-white shadow-sm">
                <Target className="h-4 w-4" />
              </div>
              <div>
                <CardTitle className="text-sm font-bold flex items-center gap-2">
                  Lead Qualification Assessment
                  <Badge variant="outline" className="font-mono text-xs">
                    {leadId}
                  </Badge>
                </CardTitle>
                <CardDescription className="text-xs">
                  CRM Grounded • BANT Framework Audit
                </CardDescription>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <Badge variant="success" className="text-xs">
                Score: {score == null ? "Not available" : `${score} / 100`}
              </Badge>
              <Button
                size="xs"
                variant="outline"
                onClick={() => navigate("/leads")}
                className="gap-1 text-xs"
              >
                View Leads <ArrowRight className="h-3 w-3" />
              </Button>
            </div>
          </div>
        </div>

        <CardContent className="p-5 space-y-5 text-xs">
          <div className="p-3.5 rounded-lg bg-amber-50/60 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/40">
            <span className="text-[10px] tracking-wider text-amber-800 dark:text-amber-300 font-semibold block uppercase">
              Recommendation
            </span>
            <span className="text-[14px] font-bold text-slate-900 dark:text-slate-100 mt-1 block leading-snug">
              {recommendation}
            </span>
          </div>

          {qual.pain_points && qual.pain_points.length > 0 && (
            <div>
              <h4 className="font-semibold text-slate-800 dark:text-slate-200 mb-2 flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                Verified CRM Pain Points
              </h4>
              <ul className="space-y-1.5">
                {qual.pain_points.map((pt, i) => (
                  <li
                    key={i}
                    className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 text-slate-700 dark:text-slate-300 leading-relaxed"
                  >
                    {pt}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
            <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800">
              <span className="font-semibold text-rose-600 dark:text-rose-400 mb-1 flex items-center gap-1">
                <AlertTriangle className="h-3.5 w-3.5" />
                Identified Risk Factors
              </span>
              {risks.length === 0 ? (
                <p className="text-[11px] text-slate-500">None reported</p>
              ) : (
                <ul className="space-y-1 text-slate-600 dark:text-slate-400 text-[11px]">
                  {risks.map((risk, idx) => (
                    <li key={idx}>• {risk}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800">
              <span className="font-semibold text-slate-700 dark:text-slate-300 mb-1 flex items-center gap-1">
                <HelpCircle className="h-3.5 w-3.5 text-amber-500" />
                Information Gaps
              </span>
              {missingInfo.length === 0 ? (
                <p className="text-[11px] text-slate-500">None reported</p>
              ) : (
                <ul className="space-y-1 text-slate-600 dark:text-slate-400 text-[11px]">
                  {missingInfo.map((info, idx) => (
                    <li key={idx}>• {info}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  // 3. Sales Intelligence Result (needs matching, objection playbook, discovery questions, next actions)
  if (
    intelligence_result ||
    intent === "sales_intelligence" ||
    intent === "intelligence"
  ) {
    const intel = intelligence_result || {};
    const insights = intel.insights || [];
    const actions = intel.recommended_actions || [];
    const docFacts = intel.document_facts || [];

    return (
      <Card className="overflow-hidden border-sky-200 dark:border-sky-900/60 shadow-premium">
        <div className="border-b border-sky-100 bg-gradient-to-r from-sky-50/80 via-white to-transparent p-4 dark:border-sky-950 dark:from-sky-950/40 dark:via-slate-900">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-600 text-white shadow-sm">
                <BrainCircuit className="h-4 w-4" />
              </div>
              <div>
                <CardTitle className="text-sm font-bold">
                  Sales Intelligence Synthesis
                </CardTitle>
                <CardDescription className="text-xs">
                  Needs matching, objections, discovery & next actions from CRM
                  + Hybrid RAG
                </CardDescription>
              </div>
            </div>
            {(intel.lead_id || intel.customer_id) && (
              <Badge variant="outline" className="font-mono text-xs">
                {intel.lead_id || intel.customer_id}
              </Badge>
            )}
          </div>
        </div>

        <CardContent className="p-5 space-y-5 text-xs">
          {intel.summary && (
            <div className="p-3.5 rounded-lg bg-sky-50/60 dark:bg-sky-950/20 border border-sky-200 dark:border-sky-900/40">
              <span className="text-[10px] tracking-wider text-sky-800 dark:text-sky-300 font-semibold block uppercase mb-1.5">
                Executive Synthesis
              </span>
              <p className="text-[13px] text-slate-800 dark:text-slate-200 leading-relaxed">
                {intel.summary}
              </p>
            </div>
          )}

          {insights.length > 0 && (
            <div>
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
                Needs Matching & Playbook Insights
              </h4>
              <div className="space-y-2.5">
                {insights.map((item, idx) => (
                  <div
                    key={idx}
                    className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/50 space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        <Badge
                          variant="outline"
                          className="text-[10px] font-mono uppercase"
                        >
                          {item.source_type || "source"}
                        </Badge>
                        {item.category && (
                          <Badge variant="secondary" className="text-[10px]">
                            {item.category}
                          </Badge>
                        )}
                      </div>
                      {item.confidence != null && (
                        <span className="text-[10px] font-mono tabular-nums text-slate-500">
                          {Math.round(item.confidence * 100)}% confidence
                        </span>
                      )}
                    </div>
                    <p className="text-[13px] text-slate-800 dark:text-slate-200 font-medium leading-relaxed">
                      {item.insight || item.text || String(item)}
                    </p>
                    {item.reasoning && (
                      <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
                        {item.reasoning}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {docFacts.length > 0 && (
            <div>
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
                Grounded Document Facts
              </h4>
              <ul className="space-y-1.5 text-slate-700 dark:text-slate-300">
                {docFacts.map((fact, idx) => (
                  <li
                    key={idx}
                    className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 leading-relaxed"
                  >
                    {fact}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {actions.length > 0 && (
            <div>
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
                Recommended Next Actions & Discovery
              </h4>
              <ul className="space-y-1.5">
                {actions.map((act, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-2 px-3 py-2 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200/70 dark:border-emerald-900/40 text-slate-800 dark:text-slate-200 leading-relaxed"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 shrink-0 mt-0.5" />
                    <span>{act}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  // 4. Default / Raw Response
  if (final_response) {
    return (
      <Card className="overflow-hidden">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Agent Response</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="p-4 sm:p-5 rounded-lg bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-[13px] text-slate-800 dark:text-slate-200 whitespace-pre-wrap font-sans leading-relaxed">
            {final_response}
          </div>
        </CardContent>
      </Card>
    );
  }

  return null;
}

export default StructuredResultCard;

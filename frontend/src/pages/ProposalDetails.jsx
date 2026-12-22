import React, { useEffect, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Download,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  FileText,
  Clock,
  DollarSign,
  TrendingUp,
  Loader2,
  AlertCircle,
  Presentation,
  MessageSquareWarning,
  Mail,
  Send,
  Paperclip,
  Pencil,
  Save,
  X,
  Plus,
  Trash2,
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
import { Skeleton } from "@/components/ui/skeleton";
import { proposalService } from "@/services/proposalService";
import { useToast } from "@/context/ToastContext";
import { useAuth } from "@/context/AuthContext";

const toText = (val) => (val === null || val === undefined ? "" : String(val));

const toTrimmedOrNull = (val) => {
  const cleaned = toText(val).trim();
  return cleaned || null;
};

function buildProposalFormState(proposal) {
  const cust = proposal?.customer_information || {};
  const roiInputs = proposal?.roi?.inputs || {};
  const rawPricing = Array.isArray(proposal?.pricing) ? proposal.pricing : [];
  const rawPlan = Array.isArray(proposal?.implementation_plan)
    ? proposal.implementation_plan
    : [];

  return {
    company_name: toText(cust.company_name || proposal?.customer),
    industry: toText(cust.industry),
    company_size: toText(cust.company_size),
    contact_name: toText(cust.contact_name),
    contact_title: toText(cust.contact_title),
    contact_email: toText(cust.contact_email),
    executive_summary: toText(proposal?.executive_summary),
    customer_problem: toText(proposal?.customer_problem),
    proposed_solution: toText(proposal?.proposed_solution),
    expected_benefits_text: Array.isArray(proposal?.expected_benefits)
      ? proposal.expected_benefits.join("\n")
      : "",
    pricing: rawPricing.map((item) => ({
      product_id: item?.product_id || null,
      product_name: toText(item?.product_name || item?.name),
      quantity: item?.quantity ?? 1,
      unit_price: item?.unit_price ?? 0,
    })),
    implementation_plan: rawPlan.map((step, idx) =>
      typeof step === "string"
        ? { phase: step, duration: "2 weeks", description: "" }
        : {
            phase: toText(step?.phase || step?.title || `Phase ${idx + 1}`),
            duration: toText(step?.duration || "2 weeks"),
            description: toText(step?.description),
          },
    ),
    current_cost: toText(roiInputs.current_cost),
    expected_savings_pct:
      roiInputs.expected_savings_pct != null &&
      roiInputs.expected_savings_pct !== ""
        ? String(Math.round(Number(roiInputs.expected_savings_pct) * 1000) / 10)
        : "",
    ongoing_cost: toText(roiInputs.ongoing_cost),
  };
}

export function ProposalDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDecide = ["admin", "manager"].includes(
    (user?.role || "").toLowerCase(),
  );

  const [reason, setReason] = useState("");
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadingFormat, setDownloadingFormat] = useState(null);
  const [docMeta, setDocMeta] = useState(null);
  const [emailOpen, setEmailOpen] = useState(false);
  const [toEmail, setToEmail] = useState("");
  const [ccEmails, setCcEmails] = useState("");
  const [emailSubject, setEmailSubject] = useState("");
  const [emailMessage, setEmailMessage] = useState("");
  const [attachPresentation, setAttachPresentation] = useState(true);
  const [attachPdf, setAttachPdf] = useState(false);
  const [attachDocx, setAttachDocx] = useState(false);
  const [lastEmailResult, setLastEmailResult] = useState(null);
  const [isEditing, setIsEditing] = useState(false);
  const [formState, setFormState] = useState(() =>
    buildProposalFormState(null),
  );
  const emailSubmitGuardRef = useRef(false);

  useEffect(() => {
    setReason("");
    setEmailOpen(false);
    setToEmail("");
    setCcEmails("");
    setEmailSubject("");
    setEmailMessage("");
    setAttachPresentation(true);
    setAttachPdf(false);
    setAttachDocx(false);
    setLastEmailResult(null);
    setIsEditing(false);
    setDocMeta(null);
    emailSubmitGuardRef.current = false;
  }, [id]);

  const {
    data: proposal,
    isLoading,
    error,
    refetch,
  } = useQuery({
    queryKey: ["proposal", id],
    queryFn: () => proposalService.getProposalById(id),
    enabled: Boolean(id),
  });

  useEffect(() => {
    if (proposal && !isEditing) {
      setFormState(buildProposalFormState(proposal));
    }
  }, [proposal, isEditing]);

  const updateProposalMutation = useMutation({
    mutationFn: (payload) => proposalService.updateProposal(id, payload),
    onSuccess: (res) => {
      const updated = res?.proposal || res;
      queryClient.setQueryData(["proposal", id], updated);
      queryClient.invalidateQueries({ queryKey: ["proposal", id] });
      queryClient.invalidateQueries({ queryKey: ["proposals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setDocMeta(null);
      setIsEditing(false);
      addToast("Proposal information updated.");
    },
    onError: (err) => {
      addToast(err.message || "Unable to update proposal information", "error");
    },
  });

  const handleStartEdit = () => {
    setFormState(buildProposalFormState(proposal));
    setIsEditing(true);
  };

  const handleCancelEdit = () => {
    setFormState(buildProposalFormState(proposal));
    setIsEditing(false);
  };

  const handleSaveProposalSubmit = (e) => {
    e.preventDefault();
    const companyName = toText(formState.company_name).trim();
    if (companyName.length < 2) {
      addToast("Company name must be at least 2 characters.", "error");
      return;
    }

    const cleanedPricing = (formState.pricing || [])
      .map((item) => ({
        product_id: item.product_id || null,
        product_name: toText(item.product_name).trim(),
        quantity: Math.max(1, Number(item.quantity) || 1),
        unit_price: Math.max(0, Number(item.unit_price) || 0),
      }))
      .filter((item) => item.product_name.length > 0);

    const cleanedPlan = (formState.implementation_plan || [])
      .map((step) => ({
        phase: toText(step.phase).trim(),
        duration: toTrimmedOrNull(step.duration),
        description: toTrimmedOrNull(step.description),
      }))
      .filter((step) => step.phase.length > 0);

    const benefits = toText(formState.expected_benefits_text)
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);

    const roiInputsPayload = {};
    if (toText(formState.current_cost).trim() !== "") {
      const val = Number(formState.current_cost);
      if (Number.isNaN(val) || val <= 0) {
        addToast("Current annual cost must be a positive number.", "error");
        return;
      }
      roiInputsPayload.current_cost = val;
    }
    if (toText(formState.expected_savings_pct).trim() !== "") {
      const pctVal = Number(formState.expected_savings_pct);
      if (Number.isNaN(pctVal) || pctVal < 0 || pctVal > 100) {
        addToast("Expected savings % must be between 0 and 100.", "error");
        return;
      }
      roiInputsPayload.expected_savings_pct = pctVal / 100;
    }
    if (toText(formState.ongoing_cost).trim() !== "") {
      const val = Number(formState.ongoing_cost);
      if (Number.isNaN(val) || val < 0) {
        addToast("Ongoing annual cost must be 0 or greater.", "error");
        return;
      }
      roiInputsPayload.ongoing_cost = val;
    }

    updateProposalMutation.mutate({
      company_name: companyName,
      industry: toTrimmedOrNull(formState.industry),
      company_size: toTrimmedOrNull(formState.company_size),
      contact_name: toTrimmedOrNull(formState.contact_name),
      contact_title: toTrimmedOrNull(formState.contact_title),
      contact_email: toTrimmedOrNull(formState.contact_email),
      executive_summary: toTrimmedOrNull(formState.executive_summary),
      customer_problem: toTrimmedOrNull(formState.customer_problem),
      proposed_solution: toTrimmedOrNull(formState.proposed_solution),
      expected_benefits: benefits,
      pricing: cleanedPricing,
      implementation_plan: cleanedPlan,
      ...(Object.keys(roiInputsPayload).length > 0
        ? { roi_inputs: roiInputsPayload }
        : {}),
    });
  };

  const { data: presMeta } = useQuery({
    queryKey: ["proposal-presentation", id],
    queryFn: () => proposalService.getPresentationMetadata(id),
    enabled:
      Boolean(id) && (proposal?.status || "").toLowerCase() === "approved",
    retry: false,
  });

  const approveMutation = useMutation({
    mutationFn: () =>
      proposalService.approveProposal(id, {
        reason: reason.trim() || "Approved",
      }),
    onSuccess: () => {
      setReason("");
      queryClient.invalidateQueries({ queryKey: ["proposal", id] });
      queryClient.invalidateQueries({
        queryKey: ["proposal-presentation", id],
      });
      queryClient.invalidateQueries({ queryKey: ["proposals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast("Proposal approved and 12-slide PPTX presentation generated.");
    },
    onError: (err) => {
      addToast(err.message || "Approval failed", "error");
    },
  });

  const rejectMutation = useMutation({
    mutationFn: () =>
      proposalService.rejectProposal(
        id,
        reason.trim() || "Rejected by reviewer",
      ),
    onSuccess: () => {
      setReason("");
      queryClient.invalidateQueries({ queryKey: ["proposal", id] });
      queryClient.invalidateQueries({ queryKey: ["proposals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast("Proposal rejected and recorded in approval history.");
    },
    onError: (err) => {
      addToast(err.message || "Rejection failed", "error");
    },
  });

  const requestChangesMutation = useMutation({
    mutationFn: () =>
      proposalService.requestChanges(id, reason.trim() || "Changes requested"),
    onSuccess: () => {
      setReason("");
      queryClient.invalidateQueries({ queryKey: ["proposal", id] });
      queryClient.invalidateQueries({ queryKey: ["proposals"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      addToast("Changes requested and logged in approval history.");
    },
    onError: (err) => {
      addToast(err.message || "Request changes failed", "error");
    },
  });

  const generateDeckMutation = useMutation({
    mutationFn: () => proposalService.generatePresentation(id),
    onSuccess: (res) => {
      queryClient.invalidateQueries({
        queryKey: ["proposal-presentation", id],
      });
      queryClient.invalidateQueries({ queryKey: ["proposal", id] });
      addToast(
        `Generated presentation v${res?.presentation?.version || 1} (${res?.presentation?.slide_count || 12} slides).`,
      );
    },
    onError: (err) => {
      addToast(err.message || "Presentation generation failed", "error");
    },
  });

  const generateDocsMutation = useMutation({
    mutationFn: () => proposalService.generateDocuments(id),
    onSuccess: (res) => {
      setDocMeta(res);
      addToast(
        `Generated DOCX & PDF v${res?.version || 1} (${res?.page_count || "-"} pages, QA ${res?.qa_report?.passed ? "Passed" : "Checked"}).`,
      );
    },
    onError: (err) => {
      addToast(err.message || "Document generation failed", "error");
    },
  });

  const handleDownloadDocument = async (format) => {
    setDownloadingFormat(format);
    try {
      let targetVersion = docMeta?.version || null;
      if (!docMeta) {
        const res = await proposalService.generateDocuments(id);
        setDocMeta(res);
        targetVersion = res?.version || null;
      }
      const fname = await proposalService.downloadDocument(
        id,
        format,
        targetVersion,
      );
      addToast(`Downloaded ${fname}`);
    } catch (err) {
      addToast(
        err.message || `Unable to download ${format.toUpperCase()}`,
        "error",
      );
    } finally {
      setDownloadingFormat(null);
    }
  };

  const handleDownload = async () => {
    setIsDownloading(true);
    try {
      await proposalService.downloadPresentation(id);
      addToast(`Downloaded ${id}.pptx`);
    } catch (err) {
      addToast(err.message || "Unable to download presentation", "error");
    } finally {
      setIsDownloading(false);
    }
  };

  const sendEmailMutation = useMutation({
    mutationFn: (payload) => proposalService.sendProposalEmail(id, payload),
    onSuccess: (res) => {
      setLastEmailResult(res);
      setEmailOpen(false);
      queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      if (res?.mock) {
        addToast(
          `Mock email recorded for ${res.recipient} (not sent to a real inbox).`,
        );
      } else {
        addToast(
          `Email accepted by SMTP for ${res.recipient} (relay accepted; inbox delivery is asynchronous).`,
        );
      }
      if (res?.audit_warning) {
        addToast(res.audit_warning, "error");
      }
    },
    onError: (err) => {
      addToast(err.message || "Failed to dispatch proposal email", "error");
    },
    onSettled: () => {
      emailSubmitGuardRef.current = false;
    },
  });

  const handleOpenEmailPanel = () => {
    const defaultContact = proposal?.customer_information?.contact_email || "";
    setToEmail((prev) => prev || defaultContact);
    setEmailOpen((prev) => !prev);
  };

  const handleSendEmailSubmit = (e) => {
    e.preventDefault();
    if (emailSubmitGuardRef.current || sendEmailMutation.isPending) return;
    emailSubmitGuardRef.current = true;
    const ccList = ccEmails
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
    const idempotencyKey =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `${id}-${Date.now()}`;
    sendEmailMutation.mutate({
      to_email: toEmail.trim() || null,
      cc: ccList,
      subject: emailSubject.trim() || null,
      message: emailMessage.trim() || null,
      attach_presentation: attachPresentation,
      attach_pdf: attachPdf,
      attach_docx: attachDocx,
      document_version: docMeta?.version || null,
      idempotency_key: idempotencyKey,
    });
  };

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (error || !proposal) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => navigate("/proposals")}
          className="gap-1.5 text-xs"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Proposals
        </Button>
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error?.message || "Proposal not found"}</span>
          </div>
          <Button size="xs" variant="outline" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      </div>
    );
  }

  const status = proposal.status || "Pending";
  const isApproved = status.toLowerCase() === "approved";
  const isRejected = status.toLowerCase() === "rejected";
  const roi = proposal.roi;
  const pricing = proposal.pricing || [];
  const timeline = proposal.implementation_plan || [];
  const evidence = proposal.evidence || [];
  const history = proposal.approvalHistory || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div className="space-y-1">
          <button
            type="button"
            onClick={() => navigate("/proposals")}
            className="inline-flex items-center gap-1 rounded text-xs text-slate-500 transition-colors hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:text-slate-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Proposals
          </button>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {proposal.customer || "Not available"}
            </h2>
            <Badge variant="outline" className="font-mono text-xs">
              {proposal.proposal_id}
            </Badge>
            <Badge
              variant={
                isApproved ? "success" : isRejected ? "destructive" : "warning"
              }
              className="text-xs"
            >
              {status}
            </Badge>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Lead: {proposal.lead_id || "Not available"} • Run:{" "}
            {proposal.run_id || "Not available"}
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
              disabled={updateProposalMutation.isPending}
              onClick={handleCancelEdit}
              className="gap-1.5 text-xs"
            >
              <X className="h-3.5 w-3.5" />
              Cancel Edit
            </Button>
          )}
          {isApproved && (
            <Button
              size="sm"
              variant="outline"
              disabled={generateDeckMutation.isPending}
              onClick={() => generateDeckMutation.mutate()}
              className="gap-1.5 text-xs"
            >
              {generateDeckMutation.isPending ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Presentation className="h-3.5 w-3.5" />
              )}
              {presMeta?.latest
                ? `Regenerate (v${presMeta.latest.version + 1})`
                : "Generate Deck"}
            </Button>
          )}
          {isApproved && (
            <Button
              size="sm"
              variant="outline"
              onClick={handleOpenEmailPanel}
              className="gap-1.5 text-xs"
            >
              <Mail className="h-3.5 w-3.5" />
              Send Email
            </Button>
          )}
          <Button
            size="sm"
            disabled={!isApproved || isDownloading}
            onClick={handleDownload}
            className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
          >
            {isDownloading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Download className="h-3.5 w-3.5" />
            )}
            Download PPTX
          </Button>
          {isApproved && (
            <Button
              size="sm"
              variant="outline"
              disabled={generateDocsMutation.isPending}
              onClick={() => generateDocsMutation.mutate()}
              className="gap-1.5 text-xs"
            >
              {generateDocsMutation.isPending ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FileText className="h-3.5 w-3.5" />
              )}
              {docMeta?.version
                ? `Regen Docs (v${docMeta.version + 1})`
                : "Generate Docs"}
            </Button>
          )}
          <Button
            size="sm"
            variant="outline"
            disabled={
              !isApproved ||
              downloadingFormat !== null ||
              generateDocsMutation.isPending
            }
            onClick={() => handleDownloadDocument("docx")}
            className="gap-1.5 text-xs"
          >
            {downloadingFormat === "docx" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Download className="h-3.5 w-3.5" />
            )}
            DOCX
          </Button>
          <Button
            size="sm"
            disabled={
              !isApproved ||
              downloadingFormat !== null ||
              generateDocsMutation.isPending
            }
            onClick={() => handleDownloadDocument("pdf")}
            className="gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
          >
            {downloadingFormat === "pdf" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Download className="h-3.5 w-3.5" />
            )}
            Download PDF
          </Button>
        </div>
      </div>

      {/* Send Proposal Email Panel */}
      {isApproved && emailOpen && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Mail className="h-4 w-4 text-indigo-500" />
              Send Approved Proposal by Email
            </CardTitle>
            <CardDescription className="text-xs">
              Dispatches this approved proposal summary and optional PPTX deck
              via configured SMTP or mock mode.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={handleSendEmailSubmit}
              className="space-y-3 text-xs"
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label
                    htmlFor="proposal-email-to"
                    className="block text-slate-500 mb-1"
                  >
                    Recipient Email
                  </label>
                  <Input
                    id="proposal-email-to"
                    type="email"
                    placeholder="contact@company.com"
                    value={toEmail}
                    onChange={(e) => setToEmail(e.target.value)}
                    required={!proposal?.customer_information?.contact_email}
                    className="text-xs h-9"
                  />
                </div>
                <div>
                  <label
                    htmlFor="proposal-email-cc"
                    className="block text-slate-500 mb-1"
                  >
                    CC (optional, comma-separated)
                  </label>
                  <Input
                    id="proposal-email-cc"
                    placeholder="stakeholder@company.com"
                    value={ccEmails}
                    onChange={(e) => setCcEmails(e.target.value)}
                    className="text-xs h-9"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="proposal-email-subject"
                  className="block text-slate-500 mb-1"
                >
                  Subject (optional — defaults to proposal title)
                </label>
                <Input
                  id="proposal-email-subject"
                  placeholder="Leave blank to use default subject"
                  value={emailSubject}
                  onChange={(e) => setEmailSubject(e.target.value)}
                  className="text-xs h-9"
                />
              </div>

              <div>
                <label
                  htmlFor="proposal-email-message"
                  className="block text-slate-500 mb-1"
                >
                  Personal Note (optional)
                </label>
                <textarea
                  id="proposal-email-message"
                  rows={3}
                  placeholder="Optional cover note included above the executive summary and ROI highlights..."
                  value={emailMessage}
                  onChange={(e) => setEmailMessage(e.target.value)}
                  className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <div className="flex flex-wrap items-center gap-4">
                  <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={attachPresentation}
                      onChange={(e) => setAttachPresentation(e.target.checked)}
                      className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    />
                    <Paperclip className="h-3.5 w-3.5 text-slate-400" />
                    <span>
                      Attach PPTX deck
                      {presMeta?.latest ? ` (v${presMeta.latest.version})` : ""}
                    </span>
                  </label>

                  <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={attachPdf}
                      onChange={(e) => setAttachPdf(e.target.checked)}
                      className="rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                    />
                    <Paperclip className="h-3.5 w-3.5 text-emerald-500" />
                    <span>
                      Attach PDF
                      {docMeta?.version ? ` (v${docMeta.version})` : ""}
                    </span>
                  </label>

                  <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={attachDocx}
                      onChange={(e) => setAttachDocx(e.target.checked)}
                      className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    />
                    <Paperclip className="h-3.5 w-3.5 text-indigo-500" />
                    <span>
                      Attach Word (DOCX)
                      {docMeta?.version ? ` (v${docMeta.version})` : ""}
                    </span>
                  </label>
                </div>

                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={sendEmailMutation.isPending}
                    onClick={() => setEmailOpen(false)}
                    className="text-xs"
                  >
                    Cancel
                  </Button>
                  <Button
                    type="submit"
                    size="sm"
                    disabled={sendEmailMutation.isPending}
                    className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                  >
                    {sendEmailMutation.isPending ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Send className="h-3.5 w-3.5" />
                    )}
                    {sendEmailMutation.isPending
                      ? "Sending..."
                      : "Send Proposal Email"}
                  </Button>
                </div>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Last Email Dispatch Status */}
      {isApproved && lastEmailResult && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs dark:border-slate-800 dark:bg-slate-900/50"
        >
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant={lastEmailResult.mock ? "warning" : "success"}
              className="text-[10px]"
            >
              {lastEmailResult.mock
                ? "Mocked (Not Delivered)"
                : "Accepted by SMTP"}
            </Badge>
            <span className="text-slate-700 dark:text-slate-200">
              Recipient: <strong>{lastEmailResult.recipient}</strong>
            </span>
            {(lastEmailResult.attachment_filenames?.length > 0 ||
              lastEmailResult.attachment_filename) && (
              <span className="text-slate-500">
                • Attachments:{" "}
                {lastEmailResult.attachment_filenames?.length > 0
                  ? lastEmailResult.attachment_filenames.join(", ")
                  : lastEmailResult.attachment_filename}
              </span>
            )}
          </div>
          <span className="text-[11px] text-slate-500 dark:text-slate-400">
            {lastEmailResult.detail}
          </span>
        </div>
      )}

      {/* Presentation Deck Outline */}
      {isApproved && presMeta?.latest && (
        <Card>
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-sm font-semibold flex items-center gap-2">
                <Presentation className="h-4 w-4 text-indigo-500" />
                Presentation Deck Outline
              </CardTitle>
              <Badge variant="outline" className="text-[11px] font-mono">
                v{presMeta.latest.version} • {presMeta.latest.slide_count}{" "}
                slides • {Math.round((presMeta.latest.size_bytes || 0) / 1024)}{" "}
                KB
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
              {(presMeta.latest.slide_titles || []).map((title, idx) => (
                <div
                  key={idx}
                  className="flex items-center gap-2 rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 bg-slate-50/60 dark:bg-slate-900/40"
                >
                  <span className="font-mono text-[10px] font-bold text-indigo-600 dark:text-indigo-400">
                    {String(idx + 1).padStart(2, "0")}
                  </span>
                  <span className="truncate text-slate-700 dark:text-slate-200">
                    {title}
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Approve / Reject / Request Changes Panel */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm font-semibold">Approval Gate</CardTitle>
          <CardDescription className="text-xs">
            Approving records an audit entry and generates the PowerPoint
            presentation deck.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {!isApproved && !isRejected && canDecide && (
            <div className="flex flex-col sm:flex-row gap-2.5">
              <Input
                placeholder="Optional review notes or rejection reason..."
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="text-xs h-9 flex-1"
              />
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  size="sm"
                  disabled={
                    approveMutation.isPending ||
                    rejectMutation.isPending ||
                    requestChangesMutation.isPending
                  }
                  onClick={() => approveMutation.mutate()}
                  className="gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve &amp; Generate PPTX
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={
                    approveMutation.isPending ||
                    rejectMutation.isPending ||
                    requestChangesMutation.isPending
                  }
                  onClick={() => requestChangesMutation.mutate()}
                  className="gap-1.5 text-xs"
                >
                  <MessageSquareWarning className="h-3.5 w-3.5" />
                  Request Changes
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  disabled={
                    approveMutation.isPending ||
                    rejectMutation.isPending ||
                    requestChangesMutation.isPending
                  }
                  onClick={() => rejectMutation.mutate()}
                  className="gap-1.5 text-xs"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Reject
                </Button>
              </div>
            </div>
          )}

          {history.length === 0 ? (
            <p className="text-xs text-slate-500">
              No approval decisions recorded yet.
            </p>
          ) : (
            <div className="space-y-2">
              {history.map((h, idx) => (
                <div
                  key={idx}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <Badge
                      variant={
                        h.action === "approved"
                          ? "success"
                          : h.action === "changes_requested"
                            ? "warning"
                            : "destructive"
                      }
                      className="text-[10px] capitalize"
                    >
                      {String(h.action || "").replace(/_/g, " ")}
                    </Badge>
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {h.reviewer}
                    </span>
                    {h.reason && (
                      <span className="text-slate-500">— {h.reason}</span>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-400">
                    {h.timestamp
                      ? new Date(h.timestamp).toLocaleString()
                      : "Not available"}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Inline Proposal Editor */}
      {isEditing ? (
        <form onSubmit={handleSaveProposalSubmit} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm flex items-center gap-2">
                <Pencil className="h-4 w-4 text-indigo-500" />
                Edit Client &amp; Contact Information
              </CardTitle>
              <CardDescription className="text-xs">
                Changes save to the proposal record and recalculate totals and
                ROI deterministically.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-company-name"
                >
                  Company Name *
                </label>
                <Input
                  id="prop-company-name"
                  value={formState.company_name}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      company_name: e.target.value,
                    }))
                  }
                  required
                />
              </div>
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-industry"
                >
                  Industry
                </label>
                <Input
                  id="prop-industry"
                  value={formState.industry}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      industry: e.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-company-size"
                >
                  Company Size
                </label>
                <Input
                  id="prop-company-size"
                  value={formState.company_size}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      company_size: e.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-contact-name"
                >
                  Contact Name
                </label>
                <Input
                  id="prop-contact-name"
                  value={formState.contact_name}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      contact_name: e.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-contact-title"
                >
                  Contact Role / Title
                </label>
                <Input
                  id="prop-contact-title"
                  value={formState.contact_title}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      contact_title: e.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-contact-email"
                >
                  Contact Email
                </label>
                <Input
                  id="prop-contact-email"
                  type="email"
                  value={formState.contact_email}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      contact_email: e.target.value,
                    }))
                  }
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-sm">
                Executive Narrative &amp; Benefits
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-exec-summary"
                >
                  Executive Summary
                </label>
                <textarea
                  id="prop-exec-summary"
                  rows={3}
                  value={formState.executive_summary}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      executive_summary: e.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
                />
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="prop-customer-problem"
                  >
                    Customer Problem
                  </label>
                  <textarea
                    id="prop-customer-problem"
                    rows={3}
                    value={formState.customer_problem}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        customer_problem: e.target.value,
                      }))
                    }
                    className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="prop-proposed-solution"
                  >
                    Proposed Solution
                  </label>
                  <textarea
                    id="prop-proposed-solution"
                    rows={3}
                    value={formState.proposed_solution}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        proposed_solution: e.target.value,
                      }))
                    }
                    className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
                  />
                </div>
              </div>
              <div className="space-y-1.5">
                <label
                  className="font-medium text-slate-700 dark:text-slate-300"
                  htmlFor="prop-benefits"
                >
                  Expected Benefits (one per line)
                </label>
                <textarea
                  id="prop-benefits"
                  rows={3}
                  value={formState.expected_benefits_text}
                  onChange={(e) =>
                    setFormState((prev) => ({
                      ...prev,
                      expected_benefits_text: e.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle className="text-sm flex items-center gap-1.5">
                  <DollarSign className="h-4 w-4 text-indigo-500" />
                  Catalog Pricing &amp; ROI Assumptions
                </CardTitle>
                <CardDescription className="text-xs">
                  Line totals and ROI metrics recompute automatically when
                  saved.
                </CardDescription>
              </div>
              <Button
                type="button"
                size="xs"
                variant="outline"
                onClick={() =>
                  setFormState((prev) => ({
                    ...prev,
                    pricing: [
                      ...prev.pricing,
                      {
                        product_id: null,
                        product_name: "",
                        quantity: 1,
                        unit_price: 0,
                      },
                    ],
                  }))
                }
                className="gap-1 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Item
              </Button>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <div className="space-y-2.5">
                {formState.pricing.map((row, idx) => (
                  <div
                    key={idx}
                    className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-center"
                  >
                    <div className="sm:col-span-6">
                      <Input
                        placeholder="Product or package name"
                        value={row.product_name}
                        onChange={(e) => {
                          const next = [...formState.pricing];
                          next[idx] = {
                            ...next[idx],
                            product_name: e.target.value,
                          };
                          setFormState((prev) => ({ ...prev, pricing: next }));
                        }}
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <Input
                        type="number"
                        min={1}
                        placeholder="Qty"
                        value={row.quantity}
                        onChange={(e) => {
                          const next = [...formState.pricing];
                          next[idx] = {
                            ...next[idx],
                            quantity: e.target.value,
                          };
                          setFormState((prev) => ({ ...prev, pricing: next }));
                        }}
                      />
                    </div>
                    <div className="sm:col-span-3">
                      <Input
                        type="number"
                        min={0}
                        step="0.01"
                        placeholder="Unit Price"
                        value={row.unit_price}
                        onChange={(e) => {
                          const next = [...formState.pricing];
                          next[idx] = {
                            ...next[idx],
                            unit_price: e.target.value,
                          };
                          setFormState((prev) => ({ ...prev, pricing: next }));
                        }}
                      />
                    </div>
                    <div className="sm:col-span-1 flex justify-end">
                      <Button
                        type="button"
                        size="xs"
                        variant="ghost"
                        onClick={() =>
                          setFormState((prev) => ({
                            ...prev,
                            pricing: prev.pricing.filter((_, i) => i !== idx),
                          }))
                        }
                        className="text-rose-500 hover:text-rose-600"
                        title="Remove line item"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-3 border-t border-slate-200 dark:border-slate-800">
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="prop-current-cost"
                  >
                    ROI Baseline Current Cost ($)
                  </label>
                  <Input
                    id="prop-current-cost"
                    type="number"
                    min={1}
                    value={formState.current_cost}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        current_cost: e.target.value,
                      }))
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="prop-savings-pct"
                  >
                    Expected Savings (%)
                  </label>
                  <Input
                    id="prop-savings-pct"
                    type="number"
                    min={0}
                    max={100}
                    step="0.1"
                    value={formState.expected_savings_pct}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        expected_savings_pct: e.target.value,
                      }))
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    className="font-medium text-slate-700 dark:text-slate-300"
                    htmlFor="prop-ongoing-cost"
                  >
                    Ongoing Annual Cost ($)
                  </label>
                  <Input
                    id="prop-ongoing-cost"
                    type="number"
                    min={0}
                    value={formState.ongoing_cost}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        ongoing_cost: e.target.value,
                      }))
                    }
                  />
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <CardTitle className="text-sm flex items-center gap-1.5">
                <Clock className="h-4 w-4 text-indigo-500" />
                Implementation Timeline Phases
              </CardTitle>
              <Button
                type="button"
                size="xs"
                variant="outline"
                onClick={() =>
                  setFormState((prev) => ({
                    ...prev,
                    implementation_plan: [
                      ...prev.implementation_plan,
                      {
                        phase: `Phase ${prev.implementation_plan.length + 1}`,
                        duration: "2 weeks",
                        description: "",
                      },
                    ],
                  }))
                }
                className="gap-1 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Phase
              </Button>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {formState.implementation_plan.map((step, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-center"
                >
                  <div className="sm:col-span-4">
                    <Input
                      placeholder="Phase title"
                      value={step.phase}
                      onChange={(e) => {
                        const next = [...formState.implementation_plan];
                        next[idx] = { ...next[idx], phase: e.target.value };
                        setFormState((prev) => ({
                          ...prev,
                          implementation_plan: next,
                        }));
                      }}
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <Input
                      placeholder="Duration"
                      value={step.duration}
                      onChange={(e) => {
                        const next = [...formState.implementation_plan];
                        next[idx] = { ...next[idx], duration: e.target.value };
                        setFormState((prev) => ({
                          ...prev,
                          implementation_plan: next,
                        }));
                      }}
                    />
                  </div>
                  <div className="sm:col-span-5">
                    <Input
                      placeholder="Deliverables / description"
                      value={step.description}
                      onChange={(e) => {
                        const next = [...formState.implementation_plan];
                        next[idx] = {
                          ...next[idx],
                          description: e.target.value,
                        };
                        setFormState((prev) => ({
                          ...prev,
                          implementation_plan: next,
                        }));
                      }}
                    />
                  </div>
                  <div className="sm:col-span-1 flex justify-end">
                    <Button
                      type="button"
                      size="xs"
                      variant="ghost"
                      onClick={() =>
                        setFormState((prev) => ({
                          ...prev,
                          implementation_plan: prev.implementation_plan.filter(
                            (_, i) => i !== idx,
                          ),
                        }))
                      }
                      className="text-rose-500 hover:text-rose-600"
                      title="Remove phase"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              ))}
              <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={handleCancelEdit}
                  disabled={updateProposalMutation.isPending}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  disabled={updateProposalMutation.isPending}
                  className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                >
                  {updateProposalMutation.isPending ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Save className="h-3.5 w-3.5" />
                  )}
                  Save Proposal Changes
                </Button>
              </div>
            </CardContent>
          </Card>
        </form>
      ) : (
        <>
          {/* Executive Summary & Solution */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-semibold">
                  Executive Summary
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed space-y-3">
                <p>{proposal.executive_summary || "Not available"}</p>
                <div>
                  <span className="font-semibold text-slate-800 dark:text-slate-200 block mb-1">
                    Customer Problem
                  </span>
                  <p>{proposal.customer_problem || "Not available"}</p>
                </div>
                <div>
                  <span className="font-semibold text-slate-800 dark:text-slate-200 block mb-1">
                    Proposed Solution
                  </span>
                  <p>{proposal.proposed_solution || "Not available"}</p>
                </div>
              </CardContent>
            </Card>

            {/* ROI Section */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-semibold flex items-center gap-1.5">
                  <TrendingUp className="h-4 w-4 text-emerald-500" />
                  Deterministic ROI
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                    <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400 block">
                      ROI %
                    </span>
                    <span className="text-lg font-bold tabular-nums text-emerald-600 dark:text-emerald-400 mt-0.5 block">
                      {roi?.roi_percentage != null
                        ? `${roi.roi_percentage}%`
                        : "Not available"}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                    <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400 block">
                      Annual Savings
                    </span>
                    <span className="text-lg font-bold tabular-nums text-slate-900 dark:text-white mt-0.5 block">
                      {roi?.annual_savings != null
                        ? `$${roi.annual_savings.toLocaleString()}`
                        : "Not available"}
                    </span>
                  </div>
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                    <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400 block">
                      Payback
                    </span>
                    <span className="text-lg font-bold tabular-nums text-slate-900 dark:text-white mt-0.5 block">
                      {roi?.payback_period_years != null
                        ? `${(roi.payback_period_years * 12).toFixed(1)} mo`
                        : "Not available"}
                    </span>
                  </div>
                </div>

                {proposal.expected_benefits?.length > 0 && (
                  <div>
                    <span className="font-semibold text-slate-800 dark:text-slate-200 block mb-1.5">
                      Expected Benefits
                    </span>
                    <ul className="space-y-1 text-slate-600 dark:text-slate-300">
                      {proposal.expected_benefits.map((b, i) => (
                        <li key={i}>• {b}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Pricing Table */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold flex items-center gap-1.5">
                <DollarSign className="h-4 w-4 text-indigo-500" />
                Catalog Pricing
              </CardTitle>
            </CardHeader>
            <CardContent>
              {pricing.length === 0 ? (
                <p className="text-xs text-slate-500">Not available</p>
              ) : (
                <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-800">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50/80 text-slate-600 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
                        <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap">
                          Product
                        </th>
                        <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap">
                          Qty
                        </th>
                        <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap">
                          Unit Price
                        </th>
                        <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap text-right">
                          Total
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {pricing.map((item, idx) => (
                        <tr
                          key={idx}
                          className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40 transition-colors"
                        >
                          <td className="px-3.5 py-2.5 font-medium text-slate-900 dark:text-slate-100">
                            {item.product_name || item.name || "Not available"}
                          </td>
                          <td className="px-3.5 py-2.5 tabular-nums">
                            {item.quantity ?? "Not available"}
                          </td>
                          <td className="px-3.5 py-2.5 font-mono tabular-nums whitespace-nowrap">
                            {item.unit_price != null
                              ? `$${item.unit_price.toLocaleString()}`
                              : "Not available"}
                          </td>
                          <td className="px-3.5 py-2.5 font-mono font-semibold tabular-nums whitespace-nowrap text-right">
                            {item.total_price != null
                              ? `$${item.total_price.toLocaleString()}`
                              : "Not available"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Implementation Timeline & Evidence */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-semibold flex items-center gap-1.5">
                  <Clock className="h-4 w-4 text-indigo-500" />
                  Implementation Timeline
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs space-y-2">
                {timeline.length === 0 ? (
                  <p className="text-slate-500">Not available</p>
                ) : (
                  timeline.map((step, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-200 dark:border-slate-800 p-3"
                    >
                      <div className="font-semibold text-slate-900 dark:text-slate-100">
                        {typeof step === "string"
                          ? step
                          : step.phase || step.title || `Phase ${idx + 1}`}
                      </div>
                      {typeof step === "object" &&
                        (step.duration || step.description) && (
                          <p className="text-slate-500 mt-1">
                            {[step.duration, step.description]
                              .filter(Boolean)
                              .join(" — ")}
                          </p>
                        )}
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-semibold flex items-center gap-1.5">
                  <FileText className="h-4 w-4 text-sky-500" />
                  Evidence Citations ({evidence.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs space-y-2">
                {evidence.length === 0 ? (
                  <p className="text-slate-500">
                    No evidence citations recorded.
                  </p>
                ) : (
                  evidence.map((ev, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900 dark:text-slate-100">
                          {ev.title || ev.source || "Source"}
                        </span>
                        {ev.relevance_score != null && (
                          <Badge variant="outline" className="text-[10px]">
                            {Math.round(ev.relevance_score * 100)}%
                          </Badge>
                        )}
                      </div>
                      <p className="text-slate-600 dark:text-slate-400">
                        {ev.content}
                      </p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          {/* Assumptions & Risks */}
          {(proposal.assumptions?.length > 0 || proposal.risks?.length > 0) && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-semibold">
                    Assumptions
                  </CardTitle>
                </CardHeader>
                <CardContent className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                  <ul className="space-y-1.5">
                    {(proposal.assumptions || []).map((a, i) => (
                      <li key={i}>• {a}</li>
                    ))}
                  </ul>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-semibold flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4 text-amber-500" />
                    Risks
                  </CardTitle>
                </CardHeader>
                <CardContent className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                  <ul className="space-y-1.5">
                    {(proposal.risks || []).map((r, i) => (
                      <li key={i}>• {r}</li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default ProposalDetails;

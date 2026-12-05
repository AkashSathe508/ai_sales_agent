import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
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
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { proposalService } from '@/services/proposalService';
import { useToast } from '@/context/ToastContext';
import { useAuth } from '@/context/AuthContext';

export function ProposalDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const { user } = useAuth();
  const canDecide = ['admin', 'manager'].includes((user?.role || '').toLowerCase());

  const [reason, setReason] = useState('');
  const [isDownloading, setIsDownloading] = useState(false);

  const { data: proposal, isLoading, error, refetch } = useQuery({
    queryKey: ['proposal', id],
    queryFn: () => proposalService.getProposalById(id),
    enabled: Boolean(id),
  });

  const { data: presMeta } = useQuery({
    queryKey: ['proposal-presentation', id],
    queryFn: () => proposalService.getPresentationMetadata(id),
    enabled: Boolean(id) && (proposal?.status || '').toLowerCase() === 'approved',
    retry: false,
  });

  const approveMutation = useMutation({
    mutationFn: () =>
      proposalService.approveProposal(id, { reason: reason.trim() || 'Approved' }),
    onSuccess: () => {
      setReason('');
      queryClient.invalidateQueries({ queryKey: ['proposal', id] });
      queryClient.invalidateQueries({ queryKey: ['proposal-presentation', id] });
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      addToast('Proposal approved and 12-slide PPTX presentation generated.');
    },
    onError: (err) => {
      addToast(err.message || 'Approval failed', 'error');
    },
  });

  const rejectMutation = useMutation({
    mutationFn: () =>
      proposalService.rejectProposal(id, reason.trim() || 'Rejected by reviewer'),
    onSuccess: () => {
      setReason('');
      queryClient.invalidateQueries({ queryKey: ['proposal', id] });
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      addToast('Proposal rejected and recorded in approval history.');
    },
    onError: (err) => {
      addToast(err.message || 'Rejection failed', 'error');
    },
  });

  const requestChangesMutation = useMutation({
    mutationFn: () =>
      proposalService.requestChanges(id, reason.trim() || 'Changes requested'),
    onSuccess: () => {
      setReason('');
      queryClient.invalidateQueries({ queryKey: ['proposal', id] });
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      addToast('Changes requested and logged in approval history.');
    },
    onError: (err) => {
      addToast(err.message || 'Request changes failed', 'error');
    },
  });

  const generateDeckMutation = useMutation({
    mutationFn: () => proposalService.generatePresentation(id),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['proposal-presentation', id] });
      queryClient.invalidateQueries({ queryKey: ['proposal', id] });
      addToast(`Generated presentation v${res?.presentation?.version || 1} (${res?.presentation?.slide_count || 12} slides).`);
    },
    onError: (err) => {
      addToast(err.message || 'Presentation generation failed', 'error');
    },
  });

  const handleDownload = async () => {
    setIsDownloading(true);
    try {
      await proposalService.downloadPresentation(id);
      addToast(`Downloaded ${id}.pptx`);
    } catch (err) {
      addToast(err.message || 'Unable to download presentation', 'error');
    } finally {
      setIsDownloading(false);
    }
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
        <Button variant="ghost" size="sm" onClick={() => navigate('/proposals')} className="gap-1.5 text-xs">
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Proposals
        </Button>
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error?.message || 'Proposal not found'}</span>
          </div>
          <Button size="xs" variant="outline" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      </div>
    );
  }

  const status = proposal.status || 'Pending';
  const isApproved = status.toLowerCase() === 'approved';
  const isRejected = status.toLowerCase() === 'rejected';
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
            onClick={() => navigate('/proposals')}
            className="inline-flex items-center gap-1 rounded text-xs text-slate-500 transition-colors hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:text-slate-200"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Proposals
          </button>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {proposal.customer || 'Not available'}
            </h2>
            <Badge variant="outline" className="font-mono text-xs">
              {proposal.proposal_id}
            </Badge>
            <Badge
              variant={isApproved ? 'success' : isRejected ? 'destructive' : 'warning'}
              className="text-xs"
            >
              {status}
            </Badge>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Lead: {proposal.lead_id || 'Not available'} • Run: {proposal.run_id || 'Not available'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 self-start sm:self-auto">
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
              {presMeta?.latest ? `Regenerate (v${presMeta.latest.version + 1})` : 'Generate Deck'}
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
        </div>
      </div>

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
                v{presMeta.latest.version} • {presMeta.latest.slide_count} slides •{' '}
                {Math.round((presMeta.latest.size_bytes || 0) / 1024)} KB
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
                    {String(idx + 1).padStart(2, '0')}
                  </span>
                  <span className="truncate text-slate-700 dark:text-slate-200">{title}</span>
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
            Approving records an audit entry and generates the PowerPoint presentation deck.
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
                  disabled={approveMutation.isPending || rejectMutation.isPending || requestChangesMutation.isPending}
                  onClick={() => approveMutation.mutate()}
                  className="gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve &amp; Generate PPTX
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={approveMutation.isPending || rejectMutation.isPending || requestChangesMutation.isPending}
                  onClick={() => requestChangesMutation.mutate()}
                  className="gap-1.5 text-xs"
                >
                  <MessageSquareWarning className="h-3.5 w-3.5" />
                  Request Changes
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  disabled={approveMutation.isPending || rejectMutation.isPending || requestChangesMutation.isPending}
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
            <p className="text-xs text-slate-500">No approval decisions recorded yet.</p>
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
                        h.action === 'approved'
                          ? 'success'
                          : h.action === 'changes_requested'
                          ? 'warning'
                          : 'destructive'
                      }
                      className="text-[10px] capitalize"
                    >
                      {String(h.action || '').replace(/_/g, ' ')}
                    </Badge>
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {h.reviewer}
                    </span>
                    {h.reason && <span className="text-slate-500">— {h.reason}</span>}
                  </div>
                  <span className="text-[11px] text-slate-400">
                    {h.timestamp ? new Date(h.timestamp).toLocaleString() : 'Not available'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Executive Summary & Solution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold">Executive Summary</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed space-y-3">
            <p>{proposal.executive_summary || 'Not available'}</p>
            <div>
              <span className="font-semibold text-slate-800 dark:text-slate-200 block mb-1">
                Customer Problem
              </span>
              <p>{proposal.customer_problem || 'Not available'}</p>
            </div>
            <div>
              <span className="font-semibold text-slate-800 dark:text-slate-200 block mb-1">
                Proposed Solution
              </span>
              <p>{proposal.proposed_solution || 'Not available'}</p>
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
                <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400 block">ROI %</span>
                <span className="text-lg font-bold tabular-nums text-emerald-600 dark:text-emerald-400 mt-0.5 block">
                  {roi?.roi_percentage != null ? `${roi.roi_percentage}%` : 'Not available'}
                </span>
              </div>
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400 block">Annual Savings</span>
                <span className="text-lg font-bold tabular-nums text-slate-900 dark:text-white mt-0.5 block">
                  {roi?.annual_savings != null
                    ? `$${roi.annual_savings.toLocaleString()}`
                    : 'Not available'}
                </span>
              </div>
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-3">
                <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400 block">Payback</span>
                <span className="text-lg font-bold tabular-nums text-slate-900 dark:text-white mt-0.5 block">
                  {roi?.payback_period_years != null
                    ? `${(roi.payback_period_years * 12).toFixed(1)} mo`
                    : 'Not available'}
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
                    <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap">Product</th>
                    <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap">Qty</th>
                    <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap">Unit Price</th>
                    <th className="px-3.5 py-2.5 font-semibold whitespace-nowrap text-right">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {pricing.map((item, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40 transition-colors">
                      <td className="px-3.5 py-2.5 font-medium text-slate-900 dark:text-slate-100">
                        {item.product_name || item.name || 'Not available'}
                      </td>
                      <td className="px-3.5 py-2.5 tabular-nums">{item.quantity ?? 'Not available'}</td>
                      <td className="px-3.5 py-2.5 font-mono tabular-nums whitespace-nowrap">
                        {item.unit_price != null ? `$${item.unit_price.toLocaleString()}` : 'Not available'}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono font-semibold tabular-nums whitespace-nowrap text-right">
                        {item.total_price != null ? `$${item.total_price.toLocaleString()}` : 'Not available'}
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
                    {typeof step === 'string' ? step : step.phase || step.title || `Phase ${idx + 1}`}
                  </div>
                  {typeof step === 'object' && (step.duration || step.description) && (
                    <p className="text-slate-500 mt-1">
                      {[step.duration, step.description].filter(Boolean).join(' — ')}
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
              <p className="text-slate-500">No evidence citations recorded.</p>
            ) : (
              evidence.map((ev, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 space-y-1"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      {ev.title || ev.source || 'Source'}
                    </span>
                    {ev.relevance_score != null && (
                      <Badge variant="outline" className="text-[10px]">
                        {Math.round(ev.relevance_score * 100)}%
                      </Badge>
                    )}
                  </div>
                  <p className="text-slate-600 dark:text-slate-400">{ev.content}</p>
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
              <CardTitle className="text-sm font-semibold">Assumptions</CardTitle>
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
    </div>
  );
}

export default ProposalDetails;

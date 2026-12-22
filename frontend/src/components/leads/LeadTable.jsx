import React, { useState } from 'react';
import { Sparkles, ChevronRight, Trash2 } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

export function LeadTable({
  leads = [],
  onQualifyWithAI,
  onSelectLead,
  onDeleteLead,
  canDelete = false,
  deletingLeadId = null,
}) {
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  if (!leads || leads.length === 0) {
    return (
      <div className="p-8 text-center text-xs text-slate-500 dark:text-slate-400">
        No leads match the selected filter criteria.
      </div>
    );
  }

  const getPriorityVariant = (priority) => {
    switch (priority?.toLowerCase()) {
      case 'high':
        return 'destructive';
      case 'medium':
        return 'warning';
      case 'low':
        return 'secondary';
      default:
        return 'default';
    }
  };

  const getStatusVariant = (status) => {
    switch (status?.toLowerCase()) {
      case 'qualified':
        return 'success';
      case 'evaluating':
        return 'warning';
      case 'new':
        return 'default';
      default:
        return 'secondary';
    }
  };

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left border-collapse text-xs">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50/80 text-slate-600 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
            <th className="p-3.5 font-semibold whitespace-nowrap">Lead ID</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Company</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Industry</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Budget</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Timeline</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Source</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">BANT Score</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Status</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Priority</th>
            <th className="p-3.5 font-semibold whitespace-nowrap">Assigned Rep</th>
            <th className="p-3.5 font-semibold whitespace-nowrap text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
          {leads.map((lead) => (
            <tr
              key={lead.id}
              className="hover:bg-slate-50/70 dark:hover:bg-slate-900/40 transition-colors cursor-pointer group"
              onClick={() => onSelectLead?.(lead.id)}
            >
              <td className="p-3.5 font-mono font-medium whitespace-nowrap text-indigo-600 dark:text-indigo-400">
                {lead.id}
              </td>
              <td className="p-3.5 font-semibold text-slate-900 dark:text-slate-100">
                {lead.company}
              </td>
              <td className="p-3.5 text-slate-600 dark:text-slate-400">{lead.industry}</td>
              <td className="p-3.5 font-medium tabular-nums whitespace-nowrap text-slate-800 dark:text-slate-200">
                {lead.budget}
              </td>
              <td className="p-3.5 whitespace-nowrap text-slate-600 dark:text-slate-400">
                {lead.timeline}
              </td>
              <td className="p-3.5 text-slate-500 dark:text-slate-400 text-[11px] whitespace-nowrap">
                {lead.source}
              </td>
              <td className="p-3.5 whitespace-nowrap">
                <div className="flex items-center gap-1.5 font-semibold tabular-nums">
                  <span
                    className={
                      lead.score >= 70
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : lead.score >= 50
                          ? 'text-amber-600 dark:text-amber-400'
                          : 'text-slate-500'
                    }
                  >
                    {lead.score}
                  </span>
                  <span className="text-slate-400 text-[10px]">/ 100</span>
                </div>
              </td>
              <td className="p-3.5 whitespace-nowrap">
                <Badge variant={getStatusVariant(lead.status)} className="text-[11px]">
                  {lead.status}
                </Badge>
              </td>
              <td className="p-3.5 whitespace-nowrap">
                <Badge variant={getPriorityVariant(lead.priority)} className="text-[11px]">
                  {lead.priority}
                </Badge>
              </td>
              <td className="p-3.5 whitespace-nowrap text-slate-600 dark:text-slate-300">
                {lead.rep}
              </td>
              <td className="p-3.5 text-right">
                <div
                  className="flex items-center justify-end gap-1.5"
                  onClick={(e) => e.stopPropagation()}
                >
                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={() => onQualifyWithAI(lead.id)}
                    className="gap-1 text-indigo-600 hover:text-indigo-700 dark:text-indigo-400 text-[11px]"
                    title="Run Qualification Agent in AI Workspace"
                  >
                    <Sparkles className="h-3 w-3" />
                    Qualify
                  </Button>
                  <Button
                    variant="outline"
                    size="xs"
                    onClick={() => onSelectLead?.(lead.id)}
                    className="gap-0.5 text-[11px]"
                  >
                    Details <ChevronRight className="h-3 w-3" />
                  </Button>
                  {canDelete &&
                    onDeleteLead &&
                    (confirmDeleteId === lead.id ? (
                      <div className="flex items-center gap-1">
                        <Button
                          variant="destructive"
                          size="xs"
                          disabled={deletingLeadId === lead.id}
                          onClick={() => {
                            setConfirmDeleteId(null);
                            onDeleteLead(lead.id);
                          }}
                          className="text-[11px]"
                        >
                          {deletingLeadId === lead.id ? 'Deleting...' : 'Confirm'}
                        </Button>
                        <Button
                          variant="ghost"
                          size="xs"
                          onClick={() => setConfirmDeleteId(null)}
                          className="text-[11px]"
                        >
                          Cancel
                        </Button>
                      </div>
                    ) : (
                      <Button
                        variant="ghost"
                        size="xs"
                        disabled={deletingLeadId === lead.id}
                        onClick={() => setConfirmDeleteId(lead.id)}
                        title={`Delete ${lead.company}`}
                        aria-label={`Delete ${lead.company}`}
                        className="text-rose-600 hover:bg-rose-50 hover:text-rose-700 dark:text-rose-400 dark:hover:bg-rose-950/50"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    ))}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default LeadTable;

import React, { useState } from "react";
import { Sparkles, ChevronRight, Trash2, Target } from "lucide-react";
import {
  Badge,
  Button,
  EmptyState,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui";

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
      <EmptyState
        icon={Target}
        title="No matching leads"
        description="Adjust your search or status filters to view leads in this registry."
        className="border-0 rounded-none py-10"
      />
    );
  }

  const getPriorityVariant = (priority) => {
    switch (priority?.toLowerCase()) {
      case "high":
        return "destructive";
      case "medium":
        return "warning";
      case "low":
        return "secondary";
      default:
        return "default";
    }
  };

  const getStatusVariant = (status) => {
    switch (status?.toLowerCase()) {
      case "qualified":
        return "success";
      case "evaluating":
        return "warning";
      case "new":
        return "default";
      default:
        return "secondary";
    }
  };

  return (
    <Table>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead>Lead ID</TableHead>
          <TableHead>Company</TableHead>
          <TableHead>Industry</TableHead>
          <TableHead>Budget</TableHead>
          <TableHead>Timeline</TableHead>
          <TableHead>Source</TableHead>
          <TableHead>BANT Score</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Priority</TableHead>
          <TableHead>Assigned Rep</TableHead>
          <TableHead className="text-right">Actions</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {leads.map((lead) => (
          <TableRow
            key={lead.id}
            className="cursor-pointer"
            onClick={() => onSelectLead?.(lead.id)}
          >
            <TableCell className="font-mono font-medium whitespace-nowrap text-indigo-600 dark:text-indigo-400">
              {lead.id}
            </TableCell>
            <TableCell className="font-semibold text-[var(--text-primary)]">
              {lead.company}
            </TableCell>
            <TableCell className="text-[var(--text-muted)]">
              {lead.industry}
            </TableCell>
            <TableCell className="font-medium tabular-nums whitespace-nowrap text-[var(--text-primary)]">
              {lead.budget}
            </TableCell>
            <TableCell
              title={lead.timeline}
              className="max-w-[180px] truncate text-[var(--text-muted)]"
            >
              {lead.timeline}
            </TableCell>
            <TableCell className="text-xs max-w-[140px] truncate text-[var(--text-muted)]">
              {lead.source}
            </TableCell>
            <TableCell className="whitespace-nowrap">
              <div className="flex items-center gap-1 font-semibold tabular-nums">
                <span
                  className={
                    lead.score >= 70
                      ? "text-[var(--color-success)]"
                      : lead.score >= 50
                        ? "text-[var(--color-warning)]"
                        : "text-[var(--text-muted)]"
                  }
                >
                  {lead.score}
                </span>
                <span className="text-[var(--text-muted)] text-xs">/ 100</span>
              </div>
            </TableCell>
            <TableCell className="whitespace-nowrap">
              <Badge variant={getStatusVariant(lead.status)}>
                {lead.status}
              </Badge>
            </TableCell>
            <TableCell className="whitespace-nowrap">
              <Badge variant={getPriorityVariant(lead.priority)}>
                {lead.priority}
              </Badge>
            </TableCell>
            <TableCell className="whitespace-nowrap text-[var(--text-secondary)]">
              {lead.rep}
            </TableCell>
            <TableCell className="text-right">
              <div
                className="flex items-center justify-end gap-1.5"
                onClick={(e) => e.stopPropagation()}
              >
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onQualifyWithAI(lead.id)}
                  className="gap-1 text-indigo-600 hover:text-indigo-700 dark:text-indigo-400"
                  title="Run Qualification Agent in AI Workspace"
                >
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  Qualify
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => onSelectLead?.(lead.id)}
                  className="gap-0.5"
                >
                  Details{" "}
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
                {canDelete &&
                  onDeleteLead &&
                  (confirmDeleteId === lead.id ? (
                    <div className="flex items-center gap-1">
                      <Button
                        variant="destructive"
                        size="sm"
                        disabled={deletingLeadId === lead.id}
                        onClick={() => {
                          setConfirmDeleteId(null);
                          onDeleteLead(lead.id);
                        }}
                      >
                        {deletingLeadId === lead.id ? "Deleting..." : "Confirm"}
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setConfirmDeleteId(null)}
                      >
                        Cancel
                      </Button>
                    </div>
                  ) : (
                    <Button
                      variant="ghost"
                      size="iconSm"
                      disabled={deletingLeadId === lead.id}
                      onClick={() => setConfirmDeleteId(lead.id)}
                      title={`Delete ${lead.company}`}
                      aria-label={`Delete ${lead.company}`}
                      className="text-[var(--color-danger)] hover:bg-[var(--color-danger-soft)]"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  ))}
              </div>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

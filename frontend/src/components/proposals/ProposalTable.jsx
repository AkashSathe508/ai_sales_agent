import React from "react";
import { useNavigate } from "react-router-dom";
import {
  ChevronRight,
  Download,
  ShieldCheck,
  FileSpreadsheet,
} from "lucide-react";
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

export function ProposalTable({
  proposals = [],
  onRequestApproval,
  onDownloadPPTX,
}) {
  const navigate = useNavigate();

  if (!proposals || proposals.length === 0) {
    return (
      <EmptyState
        icon={FileSpreadsheet}
        title="No matching proposals"
        description="Adjust your search or status tab to find generated proposals."
        className="border-0 rounded-none py-10"
      />
    );
  }

  const getApprovalVariant = (status) => {
    switch (status?.toLowerCase()) {
      case "approved":
        return "success";
      case "pending":
      case "pending approval":
        return "warning";
      case "rejected":
        return "destructive";
      default:
        return "secondary";
    }
  };

  return (
    <Table>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead>Proposal ID</TableHead>
          <TableHead>Customer / Target</TableHead>
          <TableHead>Origin Lead</TableHead>
          <TableHead>Creation Date</TableHead>
          <TableHead>Annual Value</TableHead>
          <TableHead>Deterministic ROI</TableHead>
          <TableHead>Workflow Status</TableHead>
          <TableHead>Approval Status</TableHead>
          <TableHead className="text-right">Actions</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {proposals.map((prop) => (
          <TableRow
            key={prop.id}
            className="cursor-pointer"
            onClick={() => navigate(`/proposals/${prop.id}`)}
          >
            <TableCell className="font-mono font-medium whitespace-nowrap text-indigo-600 dark:text-indigo-400">
              {prop.id}
            </TableCell>
            <TableCell className="font-semibold text-[var(--text-primary)]">
              {prop.customer}
            </TableCell>
            <TableCell className="font-mono whitespace-nowrap text-[var(--text-muted)]">
              <Badge variant="outline">{prop.leadId || "N/A"}</Badge>
            </TableCell>
            <TableCell className="whitespace-nowrap tabular-nums text-[var(--text-muted)]">
              {prop.createdAt}
            </TableCell>
            <TableCell className="font-bold whitespace-nowrap tabular-nums text-[var(--text-primary)] font-mono">
              {prop.value}
            </TableCell>
            <TableCell className="font-medium whitespace-nowrap tabular-nums text-[var(--color-success)]">
              {prop.roi}
            </TableCell>
            <TableCell className="whitespace-nowrap text-[var(--text-muted)]">
              {prop.status}
            </TableCell>
            <TableCell className="whitespace-nowrap">
              <Badge variant={getApprovalVariant(prop.approvalStatus)}>
                {prop.approvalStatus}
              </Badge>
            </TableCell>
            <TableCell className="text-right">
              <div
                className="flex items-center justify-end gap-1.5"
                onClick={(e) => e.stopPropagation()}
              >
                {prop.approvalStatus === "Approved" ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onDownloadPPTX(prop.id)}
                    className="gap-1"
                    title="Download PowerPoint Presentation Deck"
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    PPTX
                  </Button>
                ) : (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onRequestApproval(prop.id)}
                    className="gap-1 text-[var(--color-warning)]"
                    title="Review proposal approval gate"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Gate
                  </Button>
                )}
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => navigate(`/proposals/${prop.id}`)}
                  className="gap-0.5"
                >
                  Dossier{" "}
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export default ProposalTable;

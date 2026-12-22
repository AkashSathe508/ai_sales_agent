import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlarmClock,
  CheckCircle2,
  Clock,
  Pencil,
  Plus,
  Search,
  Trash2,
  AlertCircle,
} from "lucide-react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { EmptyState } from "@/components/ui/empty-state";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "@/components/ui/table";
import { ReminderModal } from "@/components/reminders/ReminderModal";
import { reminderService } from "@/services/reminderService";
import { useToast } from "@/context/ToastContext";

export function Reminders() {
  const queryClient = useQueryClient();
  const { addToast } = useToast();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editingReminder, setEditingReminder] = useState(null);

  const { data: summary } = useQuery({
    queryKey: ["reminders-summary"],
    queryFn: () => reminderService.getSummary("Asia/Kolkata"),
  });

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: [
      "reminders",
      { search, statusFilter, priorityFilter, typeFilter },
    ],
    queryFn: () =>
      reminderService.listReminders({
        ...(search.trim() ? { search: search.trim() } : {}),
        ...(statusFilter ? { status: statusFilter } : {}),
        ...(priorityFilter ? { priority: priorityFilter } : {}),
        ...(typeFilter ? { type: typeFilter } : {}),
        page_size: 50,
      }),
  });

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ["reminders"] });
    queryClient.invalidateQueries({ queryKey: ["reminders-summary"] });
    queryClient.invalidateQueries({ queryKey: ["reminders-widget-list"] });
    queryClient.invalidateQueries({ queryKey: ["reminders-widget-snoozed"] });
  };

  const createMutation = useMutation({
    mutationFn: (payload) => reminderService.createReminder(payload),
    onSuccess: () => {
      setModalOpen(false);
      refreshAll();
      addToast("Reminder created.");
    },
    onError: (err) =>
      addToast(err.message || "Unable to create reminder", "error"),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }) =>
      reminderService.updateReminder(id, payload),
    onSuccess: () => {
      setModalOpen(false);
      setEditingReminder(null);
      refreshAll();
      addToast("Reminder updated.");
    },
    onError: (err) =>
      addToast(err.message || "Unable to update reminder", "error"),
  });

  const completeMutation = useMutation({
    mutationFn: (id) => reminderService.completeReminder(id),
    onSuccess: () => {
      refreshAll();
      addToast("Reminder marked completed.");
    },
    onError: (err) =>
      addToast(err.message || "Unable to complete reminder", "error"),
  });

  const snoozeMutation = useMutation({
    mutationFn: ({ id, minutes }) =>
      reminderService.snoozeReminder(id, { minutes }),
    onSuccess: () => {
      refreshAll();
      addToast("Reminder snoozed.");
    },
    onError: (err) =>
      addToast(err.message || "Unable to snooze reminder", "error"),
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => reminderService.cancelReminder(id),
    onSuccess: () => {
      refreshAll();
      addToast("Reminder cancelled.");
    },
    onError: (err) =>
      addToast(err.message || "Unable to cancel reminder", "error"),
  });

  const items = data?.items || [];

  const handleModalSubmit = (payload) => {
    if (editingReminder) {
      updateMutation.mutate({ id: editingReminder.id, payload });
    } else {
      createMutation.mutate(payload);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
            <AlarmClock className="h-5 w-5 text-indigo-500" />
            Reminders &amp; Follow-ups
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Schedule, snooze, and complete deal and proposal follow-ups in your
            timezone.
          </p>
        </div>

        <Button
          size="sm"
          onClick={() => {
            setEditingReminder(null);
            setModalOpen(true);
          }}
          className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold self-start sm:self-auto"
        >
          <Plus className="h-3.5 w-3.5" />
          New Reminder
        </Button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-4">
          <span className="text-xs text-slate-500 block">Overdue</span>
          <span className="text-xl font-bold tabular-nums text-rose-600 dark:text-rose-400 mt-1 block">
            {summary?.overdue ?? 0}
          </span>
        </div>
        <div className="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-4">
          <span className="text-xs text-slate-500 block">Due Today</span>
          <span className="text-xl font-bold tabular-nums text-amber-600 dark:text-amber-400 mt-1 block">
            {summary?.due_today ?? 0}
          </span>
        </div>
        <div className="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-4">
          <span className="text-xs text-slate-500 block">Upcoming 7d</span>
          <span className="text-xl font-bold tabular-nums text-indigo-600 dark:text-indigo-400 mt-1 block">
            {summary?.upcoming_7d ?? 0}
          </span>
        </div>
        <div className="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-4">
          <span className="text-xs text-slate-500 block">Total Active</span>
          <span className="text-xl font-bold tabular-nums text-slate-900 dark:text-white mt-1 block">
            {summary?.total_pending ?? 0}
          </span>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <Input
            aria-label="Search reminders"
            placeholder="Search reminders by title or entity ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <Select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending</option>
          <option value="SNOOZED">Snoozed</option>
          <option value="SENT">Sent</option>
          <option value="DONE">Done</option>
          <option value="CANCELLED">Cancelled</option>
          <option value="FAILED">Failed</option>
        </Select>
        <Select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
        >
          <option value="">All Priorities</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </Select>
        <Select
          aria-label="Filter by type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
        >
          <option value="">All Types</option>
          <option value="MANUAL">Manual</option>
          <option value="PROPOSAL_FOLLOWUP">Proposal Follow-up</option>
          <option value="QUOTE_EXPIRY">Quote Expiry</option>
          <option value="MEETING_PREP">Meeting Prep</option>
          <option value="DEAL_STALE">Stale Deal</option>
          <option value="APPROVAL_PENDING">Approval Pending</option>
        </Select>
      </div>

      {error && (
        <Alert
          variant="danger"
          action={
            <Button size="sm" variant="outline" onClick={() => refetch()}>
              Retry
            </Button>
          }
        >
          {error.message || "Unable to load reminders"}
        </Alert>
      )}

      <Card className="overflow-hidden">
        {isLoading ? (
          <div className="p-6 space-y-3">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            icon={AlarmClock}
            title="No reminders found"
            description="No reminders match the selected filters."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Reminder</TableHead>
                <TableHead className="whitespace-nowrap">Due (Local)</TableHead>
                <TableHead className="whitespace-nowrap">Entity</TableHead>
                <TableHead className="whitespace-nowrap">Priority</TableHead>
                <TableHead className="whitespace-nowrap">Channel</TableHead>
                <TableHead className="whitespace-nowrap">Status</TableHead>
                <TableHead className="whitespace-nowrap text-right">
                  Actions
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((r) => (
                <TableRow key={r.id}>
                  <TableCell>
                    <div className="font-semibold text-[color:var(--text-primary)]">
                      {r.title}
                    </div>
                    {r.description && (
                      <div className="text-xs text-[color:var(--text-muted)] truncate max-w-md">
                        {r.description}
                      </div>
                    )}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <div className="flex items-center gap-1 text-[color:var(--text-secondary)]">
                      <Clock className="h-3.5 w-3.5 text-[color:var(--text-muted)]" />
                      <span>{r.due_at_local}</span>
                    </div>
                    {r.recurrence_rule && (
                      <span className="text-xs text-indigo-500">
                        {r.recurrence_rule}
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {r.related_entity_id ? (
                      <Badge variant="outline" className="font-mono text-xs">
                        {r.related_entity_type}: {r.related_entity_id}
                      </Badge>
                    ) : (
                      <span className="text-[color:var(--text-muted)]">—</span>
                    )}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      variant={
                        r.priority === "HIGH"
                          ? "destructive"
                          : r.priority === "LOW"
                            ? "secondary"
                            : "warning"
                      }
                      className="text-xs"
                    >
                      {r.priority}
                    </Badge>
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-[color:var(--text-secondary)]">
                    {r.channel}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    <Badge
                      variant={
                        r.status === "DONE" || r.status === "SENT"
                          ? "success"
                          : r.status === "FAILED"
                            ? "destructive"
                            : r.status === "SNOOZED"
                              ? "warning"
                              : "default"
                      }
                      className="text-xs"
                    >
                      {r.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1">
                      {r.status !== "DONE" && r.status !== "CANCELLED" && (
                        <>
                          <Button
                            size="xs"
                            variant="outline"
                            onClick={() => completeMutation.mutate(r.id)}
                            title="Mark Done"
                            className="gap-1 text-emerald-600 dark:text-emerald-400"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Done
                          </Button>
                          <Button
                            size="xs"
                            variant="ghost"
                            onClick={() =>
                              snoozeMutation.mutate({ id: r.id, minutes: 60 })
                            }
                            title="Snooze 1 hour"
                          >
                            +1h
                          </Button>
                        </>
                      )}
                      <Button
                        size="xs"
                        variant="ghost"
                        aria-label={`Edit reminder ${r.title}`}
                        onClick={() => {
                          setEditingReminder(r);
                          setModalOpen(true);
                        }}
                        title="Edit Reminder"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      {r.status !== "CANCELLED" && r.status !== "DONE" && (
                        <Button
                          size="xs"
                          variant="ghost"
                          aria-label={`Cancel reminder ${r.title}`}
                          onClick={() => cancelMutation.mutate(r.id)}
                          title="Cancel Reminder"
                          className="text-rose-500 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Card>

      <ReminderModal
        open={modalOpen}
        initialReminder={editingReminder}
        isSaving={createMutation.isPending || updateMutation.isPending}
        onClose={() => {
          setModalOpen(false);
          setEditingReminder(null);
        }}
        onSubmit={handleModalSubmit}
      />
    </div>
  );
}

export default Reminders;

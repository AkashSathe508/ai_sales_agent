import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlarmClock,
  CheckCircle2,
  Clock,
  Pencil,
  Plus,
  Search,
  Trash2,
  AlertCircle,
} from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { ReminderModal } from '@/components/reminders/ReminderModal';
import { reminderService } from '@/services/reminderService';
import { useToast } from '@/context/ToastContext';

export function Reminders() {
  const queryClient = useQueryClient();
  const { addToast } = useToast();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editingReminder, setEditingReminder] = useState(null);

  const { data: summary } = useQuery({
    queryKey: ['reminders-summary'],
    queryFn: () => reminderService.getSummary('Asia/Kolkata'),
  });

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['reminders', { search, statusFilter, priorityFilter, typeFilter }],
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
    queryClient.invalidateQueries({ queryKey: ['reminders'] });
    queryClient.invalidateQueries({ queryKey: ['reminders-summary'] });
    queryClient.invalidateQueries({ queryKey: ['reminders-widget-list'] });
    queryClient.invalidateQueries({ queryKey: ['reminders-widget-snoozed'] });
  };

  const createMutation = useMutation({
    mutationFn: (payload) => reminderService.createReminder(payload),
    onSuccess: () => {
      setModalOpen(false);
      refreshAll();
      addToast('Reminder created.');
    },
    onError: (err) => addToast(err.message || 'Unable to create reminder', 'error'),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, payload }) => reminderService.updateReminder(id, payload),
    onSuccess: () => {
      setModalOpen(false);
      setEditingReminder(null);
      refreshAll();
      addToast('Reminder updated.');
    },
    onError: (err) => addToast(err.message || 'Unable to update reminder', 'error'),
  });

  const completeMutation = useMutation({
    mutationFn: (id) => reminderService.completeReminder(id),
    onSuccess: () => {
      refreshAll();
      addToast('Reminder marked completed.');
    },
    onError: (err) => addToast(err.message || 'Unable to complete reminder', 'error'),
  });

  const snoozeMutation = useMutation({
    mutationFn: ({ id, minutes }) => reminderService.snoozeReminder(id, { minutes }),
    onSuccess: () => {
      refreshAll();
      addToast('Reminder snoozed.');
    },
    onError: (err) => addToast(err.message || 'Unable to snooze reminder', 'error'),
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => reminderService.cancelReminder(id),
    onSuccess: () => {
      refreshAll();
      addToast('Reminder cancelled.');
    },
    onError: (err) => addToast(err.message || 'Unable to cancel reminder', 'error'),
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
            Schedule, snooze, and complete deal and proposal follow-ups in your timezone.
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
            placeholder="Search reminders by title or entity ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9 text-xs h-9"
          />
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-9 rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending</option>
          <option value="SNOOZED">Snoozed</option>
          <option value="SENT">Sent</option>
          <option value="DONE">Done</option>
          <option value="CANCELLED">Cancelled</option>
          <option value="FAILED">Failed</option>
        </select>
        <select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="h-9 rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">All Priorities</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
        <select
          aria-label="Filter by type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="h-9 rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
        >
          <option value="">All Types</option>
          <option value="MANUAL">Manual</option>
          <option value="PROPOSAL_FOLLOWUP">Proposal Follow-up</option>
          <option value="QUOTE_EXPIRY">Quote Expiry</option>
          <option value="MEETING_PREP">Meeting Prep</option>
          <option value="DEAL_STALE">Stale Deal</option>
          <option value="APPROVAL_PENDING">Approval Pending</option>
        </select>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4" />
            <span>{error.message || 'Unable to load reminders'}</span>
          </div>
          <Button size="xs" variant="outline" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      )}

      <Card className="overflow-hidden">
        {isLoading ? (
          <div className="p-6 space-y-3">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center text-xs text-slate-500">
            No reminders match the selected filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80 text-slate-600 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-400">
                  <th className="p-3.5 font-semibold">Reminder</th>
                  <th className="p-3.5 font-semibold whitespace-nowrap">Due (Local)</th>
                  <th className="p-3.5 font-semibold whitespace-nowrap">Entity</th>
                  <th className="p-3.5 font-semibold whitespace-nowrap">Priority</th>
                  <th className="p-3.5 font-semibold whitespace-nowrap">Channel</th>
                  <th className="p-3.5 font-semibold whitespace-nowrap">Status</th>
                  <th className="p-3.5 font-semibold whitespace-nowrap text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {items.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-900/40">
                    <td className="p-3.5">
                      <div className="font-semibold text-slate-900 dark:text-slate-100">
                        {r.title}
                      </div>
                      {r.description && (
                        <div className="text-[11px] text-slate-500 truncate max-w-md">
                          {r.description}
                        </div>
                      )}
                    </td>
                    <td className="p-3.5 whitespace-nowrap">
                      <div className="flex items-center gap-1 text-slate-700 dark:text-slate-300">
                        <Clock className="h-3.5 w-3.5 text-slate-400" />
                        <span>{r.due_at_local}</span>
                      </div>
                      {r.recurrence_rule && (
                        <span className="text-[10px] text-indigo-500">{r.recurrence_rule}</span>
                      )}
                    </td>
                    <td className="p-3.5 whitespace-nowrap">
                      {r.related_entity_id ? (
                        <Badge variant="outline" className="font-mono text-[10px]">
                          {r.related_entity_type}: {r.related_entity_id}
                        </Badge>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="p-3.5 whitespace-nowrap">
                      <Badge
                        variant={
                          r.priority === 'HIGH'
                            ? 'destructive'
                            : r.priority === 'LOW'
                              ? 'secondary'
                              : 'warning'
                        }
                        className="text-[10px]"
                      >
                        {r.priority}
                      </Badge>
                    </td>
                    <td className="p-3.5 whitespace-nowrap text-slate-600 dark:text-slate-300">
                      {r.channel}
                    </td>
                    <td className="p-3.5 whitespace-nowrap">
                      <Badge
                        variant={
                          r.status === 'DONE' || r.status === 'SENT'
                            ? 'success'
                            : r.status === 'FAILED'
                              ? 'destructive'
                              : r.status === 'SNOOZED'
                                ? 'warning'
                                : 'default'
                        }
                        className="text-[10px]"
                      >
                        {r.status}
                      </Badge>
                    </td>
                    <td className="p-3.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        {r.status !== 'DONE' && r.status !== 'CANCELLED' && (
                          <>
                            <Button
                              size="xs"
                              variant="outline"
                              onClick={() => completeMutation.mutate(r.id)}
                              title="Mark Done"
                              className="gap-1 text-[11px] text-emerald-600"
                            >
                              <CheckCircle2 className="h-3 w-3" />
                              Done
                            </Button>
                            <Button
                              size="xs"
                              variant="ghost"
                              onClick={() => snoozeMutation.mutate({ id: r.id, minutes: 60 })}
                              title="Snooze 1 hour"
                              className="text-[11px]"
                            >
                              +1h
                            </Button>
                          </>
                        )}
                        <Button
                          size="xs"
                          variant="ghost"
                          onClick={() => {
                            setEditingReminder(r);
                            setModalOpen(true);
                          }}
                          title="Edit Reminder"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        {r.status !== 'CANCELLED' && r.status !== 'DONE' && (
                          <Button
                            size="xs"
                            variant="ghost"
                            onClick={() => cancelMutation.mutate(r.id)}
                            title="Cancel Reminder"
                            className="text-rose-500 hover:text-rose-600"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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

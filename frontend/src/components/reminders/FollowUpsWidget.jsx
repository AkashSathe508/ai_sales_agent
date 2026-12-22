import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlarmClock,
  ArrowRight,
  CheckCircle2,
  Clock,
  AlertCircle,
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
import { Skeleton } from "@/components/ui/skeleton";
import { reminderService } from "@/services/reminderService";
import { useToast } from "@/context/ToastContext";

function computeTomorrowMorningMinutes() {
  const now = new Date();
  const target = new Date(now);
  target.setDate(target.getDate() + 1);
  target.setHours(10, 0, 0, 0);
  return Math.max(60, Math.round((target.getTime() - now.getTime()) / 60000));
}

export function FollowUpsWidget() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState("overdue");
  const [customSnoozeId, setCustomSnoozeId] = useState(null);
  const [customMinutes, setCustomMinutes] = useState("120");

  const { data: summary } = useQuery({
    queryKey: ["reminders-summary"],
    queryFn: () => reminderService.getSummary("Asia/Kolkata"),
  });

  const {
    data: allActiveData,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["reminders-widget-list"],
    queryFn: () => reminderService.listReminders({ page_size: 100 }),
  });

  const refreshReminders = () => {
    queryClient.invalidateQueries({ queryKey: ["reminders-summary"] });
    queryClient.invalidateQueries({ queryKey: ["reminders-widget-list"] });
    queryClient.invalidateQueries({ queryKey: ["reminders"] });
  };

  const completeMutation = useMutation({
    mutationFn: (id) => reminderService.completeReminder(id),
    onSuccess: () => {
      refreshReminders();
      addToast("Follow-up marked done.");
    },
    onError: (err) =>
      addToast(err.message || "Failed to complete follow-up", "error"),
  });

  const snoozeMutation = useMutation({
    mutationFn: ({ id, minutes }) =>
      reminderService.snoozeReminder(id, { minutes }),
    onSuccess: () => {
      setCustomSnoozeId(null);
      refreshReminders();
      addToast("Follow-up snoozed.");
    },
    onError: (err) =>
      addToast(err.message || "Failed to snooze follow-up", "error"),
  });

  const buckets = useMemo(() => {
    const activeStatuses = new Set(["PENDING", "SNOOZED"]);
    const combined = (allActiveData?.items || []).filter((r) =>
      activeStatuses.has(r.status),
    );
    const now = new Date();
    const endOfToday = new Date(now);
    endOfToday.setHours(23, 59, 59, 999);
    const endOf7d = new Date(now.getTime() + 7 * 86400 * 1000);

    const overdue = [];
    const today = [];
    const upcoming = [];

    for (const r of combined) {
      const due = new Date(
        r.status === "SNOOZED" && r.snoozed_until ? r.snoozed_until : r.due_at,
      );
      if (due < now) {
        overdue.push(r);
      } else if (due <= endOfToday) {
        today.push(r);
      } else if (due <= endOf7d) {
        upcoming.push(r);
      }
    }
    return { overdue, today, upcoming };
  }, [allActiveData]);

  const displayed = buckets[activeTab] || [];

  const tabs = [
    {
      key: "overdue",
      label: "Overdue",
      count: summary?.overdue ?? buckets.overdue.length,
    },
    {
      key: "today",
      label: "Today",
      count: summary?.due_today ?? buckets.today.length,
    },
    {
      key: "upcoming",
      label: "Upcoming",
      count: summary?.upcoming_7d ?? buckets.upcoming.length,
    },
  ];

  return (
    <Card>
      <CardHeader className="pb-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <CardTitle className="text-sm font-semibold flex items-center gap-2">
            <AlarmClock className="h-4 w-4 text-indigo-500" />
            Follow-ups
          </CardTitle>
          <CardDescription className="text-xs">
            Action due reminders or snooze directly from Command Center
          </CardDescription>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-800 p-0.5 bg-slate-50 dark:bg-slate-900/50">
            {tabs.map((t) => (
              <button
                key={t.key}
                type="button"
                onClick={() => setActiveTab(t.key)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  activeTab === t.key
                    ? "bg-white text-indigo-700 shadow-xs dark:bg-slate-950 dark:text-indigo-300"
                    : "text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                {t.label} ({t.count})
              </button>
            ))}
          </div>
          <Button
            variant="ghost"
            size="xs"
            onClick={() => navigate("/reminders")}
            className="gap-1 text-xs"
          >
            All Reminders <ArrowRight className="h-3 w-3" />
          </Button>
        </div>
      </CardHeader>

      <CardContent className="text-xs">
        {error ? (
          <div className="flex items-center gap-2 text-rose-600 p-3">
            <AlertCircle className="h-4 w-4" />
            <span>Unable to load follow-ups.</span>
          </div>
        ) : isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
          </div>
        ) : displayed.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-200 dark:border-slate-800 p-6 text-center text-slate-500">
            No {activeTab} follow-ups right now.
          </div>
        ) : (
          <div className="space-y-2.5">
            {displayed.slice(0, 6).map((r) => (
              <div
                key={r.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 rounded-lg border border-slate-200/80 dark:border-slate-800 p-3"
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-slate-900 dark:text-slate-100 truncate">
                      {r.title}
                    </span>
                    <Badge
                      variant={
                        r.priority === "HIGH"
                          ? "destructive"
                          : r.priority === "LOW"
                            ? "secondary"
                            : "warning"
                      }
                      className="text-[10px]"
                    >
                      {r.priority}
                    </Badge>
                    {r.related_entity_id && (
                      <Badge
                        variant="outline"
                        className="text-[10px] font-mono"
                      >
                        {r.related_entity_id}
                      </Badge>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
                    <Clock className="h-3 w-3" />
                    <span>{r.due_at_local}</span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                  <Button
                    size="xs"
                    variant="outline"
                    disabled={completeMutation.isPending}
                    onClick={() => completeMutation.mutate(r.id)}
                    className="gap-1 text-[11px] text-emerald-700 border-emerald-200 hover:bg-emerald-50 dark:text-emerald-400 dark:border-emerald-900"
                  >
                    <CheckCircle2 className="h-3 w-3" />
                    Done
                  </Button>
                  <Button
                    size="xs"
                    variant="ghost"
                    onClick={() =>
                      snoozeMutation.mutate({ id: r.id, minutes: 60 })
                    }
                    className="text-[11px]"
                  >
                    +1h
                  </Button>
                  <Button
                    size="xs"
                    variant="ghost"
                    onClick={() =>
                      snoozeMutation.mutate({
                        id: r.id,
                        minutes: computeTomorrowMorningMinutes(),
                      })
                    }
                    className="text-[11px]"
                  >
                    Tomorrow
                  </Button>
                  <Button
                    size="xs"
                    variant="ghost"
                    onClick={() =>
                      snoozeMutation.mutate({ id: r.id, minutes: 3 * 24 * 60 })
                    }
                    className="text-[11px]"
                  >
                    3d
                  </Button>
                  <Button
                    size="xs"
                    variant="ghost"
                    onClick={() =>
                      setCustomSnoozeId(customSnoozeId === r.id ? null : r.id)
                    }
                    className="text-[11px]"
                  >
                    Custom
                  </Button>
                </div>

                {customSnoozeId === r.id && (
                  <div className="flex items-center gap-1.5 pt-1 sm:pt-0">
                    <input
                      type="number"
                      min={1}
                      max={43200}
                      value={customMinutes}
                      onChange={(e) => setCustomMinutes(e.target.value)}
                      className="h-7 w-20 rounded border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 px-2 text-xs"
                      aria-label="Custom snooze minutes"
                    />
                    <span className="text-[11px] text-slate-400">min</span>
                    <Button
                      size="xs"
                      onClick={() =>
                        snoozeMutation.mutate({
                          id: r.id,
                          minutes: Math.max(1, Number(customMinutes) || 60),
                        })
                      }
                    >
                      Apply
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default FollowUpsWidget;

import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlarmClock, ArrowRight, CheckCircle2, Clock } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { reminderService } from "@/services/reminderService";

export function ReminderConfirmationCard({ reminderResult, entityLabel }) {
  const navigate = useNavigate();
  const initial = reminderResult?.reminder || reminderResult;
  const [reminder, setReminder] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState("");

  if (!reminder || !reminder.title) return null;

  const handleDone = async () => {
    setBusy(true);
    setFeedback("");
    try {
      const updated = await reminderService.completeReminder(reminder.id);
      setReminder(updated);
      setFeedback("Marked done");
    } catch (err) {
      setFeedback(err.message || "Unable to mark done");
    } finally {
      setBusy(false);
    }
  };

  const handleSnooze = async (minutes, label) => {
    setBusy(true);
    setFeedback("");
    try {
      const updated = await reminderService.snoozeReminder(reminder.id, {
        minutes,
      });
      setReminder(updated);
      setFeedback(`Snoozed ${label}`);
    } catch (err) {
      setFeedback(err.message || "Unable to snooze reminder");
    } finally {
      setBusy(false);
    }
  };

  const resolvedLabel = entityLabel || reminderResult?.entity_label;
  const isDone = reminder.status === "DONE";

  return (
    <Card className="overflow-hidden border-emerald-200 dark:border-emerald-900/70">
      <div className="border-b border-emerald-100 bg-gradient-to-r from-emerald-50/80 via-white to-transparent p-4 dark:border-emerald-950 dark:from-emerald-950/30 dark:via-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-white shadow-xs">
              <AlarmClock className="h-4 w-4" />
            </div>
            <div>
              <CardTitle className="text-sm font-bold flex items-center gap-2">
                Reminder Scheduled
                <Badge
                  variant={isDone ? "success" : "outline"}
                  className="text-[10px]"
                >
                  {reminder.status || "PENDING"}
                </Badge>
              </CardTitle>
              <CardDescription className="text-xs">
                {reminder.timezone || "Asia/Kolkata"} • Channel:{" "}
                {reminder.channel || "BOTH"}
              </CardDescription>
            </div>
          </div>

          <Button
            size="xs"
            variant="outline"
            onClick={() => navigate("/reminders")}
            className="gap-1 text-xs"
          >
            All Reminders <ArrowRight className="h-3 w-3" />
          </Button>
        </div>
      </div>

      <CardContent className="p-4 space-y-3 text-xs">
        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/50 p-3.5 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              {reminder.title}
            </span>
            <Badge
              variant={
                reminder.priority === "HIGH"
                  ? "destructive"
                  : reminder.priority === "LOW"
                    ? "secondary"
                    : "warning"
              }
              className="text-[10px]"
            >
              {reminder.priority || "MEDIUM"}
            </Badge>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-slate-600 dark:text-slate-300">
            <span className="inline-flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5 text-indigo-500" />
              <strong>Due:</strong> {reminder.due_at_local}
            </span>
            {(resolvedLabel || reminder.related_entity_id) && (
              <Badge variant="outline" className="font-mono text-[10px]">
                {resolvedLabel ||
                  `${reminder.related_entity_type}: ${reminder.related_entity_id}`}
              </Badge>
            )}
          </div>
        </div>

        {!isDone && (
          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="xs"
              variant="outline"
              disabled={busy}
              onClick={handleDone}
              className="gap-1 text-emerald-700 border-emerald-200 hover:bg-emerald-50 dark:text-emerald-400 dark:border-emerald-900"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Done
            </Button>
            <Button
              size="xs"
              variant="ghost"
              disabled={busy}
              onClick={() => handleSnooze(60, "1 hour")}
            >
              Snooze 1h
            </Button>
            <Button
              size="xs"
              variant="ghost"
              disabled={busy}
              onClick={() => handleSnooze(24 * 60, "1 day")}
            >
              Snooze 1d
            </Button>
            <Button
              size="xs"
              variant="ghost"
              disabled={busy}
              onClick={() => handleSnooze(3 * 24 * 60, "3 days")}
            >
              Snooze 3d
            </Button>
            {feedback && (
              <span className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400 ml-auto">
                {feedback}
              </span>
            )}
          </div>
        )}
        {isDone && feedback && (
          <p className="text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
            {feedback}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

export default ReminderConfirmationCard;

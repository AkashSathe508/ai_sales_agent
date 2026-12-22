import React, { useEffect, useState } from "react";
import { X, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const TIMEZONES = [
  "Asia/Kolkata",
  "UTC",
  "America/New_York",
  "Europe/London",
  "Asia/Singapore",
];

function defaultLocalDatetime() {
  const dt = new Date(Date.now() + 2 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export function ReminderModal({
  open,
  initialReminder = null,
  isSaving = false,
  onClose,
  onSubmit,
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [dueLocalInput, setDueLocalInput] = useState(defaultLocalDatetime);
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [priority, setPriority] = useState("MEDIUM");
  const [channel, setChannel] = useState("IN_APP");
  const [recurrenceRule, setRecurrenceRule] = useState("");
  const [entityType, setEntityType] = useState("");
  const [entityId, setEntityId] = useState("");
  const [validationError, setValidationError] = useState("");

  useEffect(() => {
    if (!open) return;
    setValidationError("");
    if (initialReminder) {
      setTitle(initialReminder.title || "");
      setDescription(initialReminder.description || "");
      setTimezone(initialReminder.timezone || "Asia/Kolkata");
      setPriority(initialReminder.priority || "MEDIUM");
      setChannel(initialReminder.channel || "IN_APP");
      setRecurrenceRule(initialReminder.recurrence_rule || "");
      setEntityType(initialReminder.related_entity_type || "");
      setEntityId(initialReminder.related_entity_id || "");
      if (initialReminder.due_at) {
        const dt = new Date(initialReminder.due_at);
        const pad = (n) => String(n).padStart(2, "0");
        setDueLocalInput(
          `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`,
        );
      }
    } else {
      setTitle("");
      setDescription("");
      setDueLocalInput(defaultLocalDatetime());
      setTimezone("Asia/Kolkata");
      setPriority("MEDIUM");
      setChannel("IN_APP");
      setRecurrenceRule("");
      setEntityType("");
      setEntityId("");
    }
  }, [open, initialReminder]);

  if (!open) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    const cleanedTitle = title.trim();
    if (!cleanedTitle) {
      setValidationError("Title is required.");
      return;
    }
    if (!dueLocalInput) {
      setValidationError("Due date & time is required.");
      return;
    }
    const isoDue = new Date(dueLocalInput).toISOString();
    onSubmit({
      title: cleanedTitle,
      description: description.trim() || null,
      due_at: isoDue,
      timezone,
      priority,
      channel,
      recurrence_rule: recurrenceRule || null,
      related_entity_type: entityType || null,
      related_entity_id: entityId.trim() || null,
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 backdrop-blur-sm p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={initialReminder ? "Edit Reminder" : "Create Reminder"}
        className="w-full max-w-lg rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 shadow-2xl overflow-hidden"
      >
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
            {initialReminder ? "Edit Reminder" : "New Follow-up Reminder"}
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-900"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs">
          {validationError && (
            <div
              role="alert"
              className="rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 p-2.5 text-rose-700 dark:text-rose-300"
            >
              {validationError}
            </div>
          )}

          <div className="space-y-1.5">
            <label
              htmlFor="rem-title"
              className="font-medium text-slate-700 dark:text-slate-300"
            >
              Title *
            </label>
            <Input
              id="rem-title"
              maxLength={200}
              placeholder="e.g. Follow up with Infosys on revised quote"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label
                htmlFor="rem-due"
                className="font-medium text-slate-700 dark:text-slate-300"
              >
                Due Date &amp; Time *
              </label>
              <Input
                id="rem-due"
                type="datetime-local"
                value={dueLocalInput}
                onChange={(e) => setDueLocalInput(e.target.value)}
                required
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="rem-tz"
                className="font-medium text-slate-700 dark:text-slate-300"
              >
                Timezone
              </label>
              <select
                id="rem-tz"
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                className="h-9 w-full rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
              >
                {TIMEZONES.map((tz) => (
                  <option key={tz} value={tz}>
                    {tz}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="space-y-1.5">
              <label
                htmlFor="rem-priority"
                className="font-medium text-slate-700 dark:text-slate-300"
              >
                Priority
              </label>
              <select
                id="rem-priority"
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="h-9 w-full rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
              >
                <option value="HIGH">High</option>
                <option value="MEDIUM">Medium</option>
                <option value="LOW">Low</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="rem-channel"
                className="font-medium text-slate-700 dark:text-slate-300"
              >
                Channel
              </label>
              <select
                id="rem-channel"
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
                className="h-9 w-full rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
              >
                <option value="IN_APP">In-App</option>
                <option value="EMAIL">Email</option>
                <option value="BOTH">Both</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="rem-recurrence"
                className="font-medium text-slate-700 dark:text-slate-300"
              >
                Recurrence
              </label>
              <select
                id="rem-recurrence"
                value={recurrenceRule}
                onChange={(e) => setRecurrenceRule(e.target.value)}
                className="h-9 w-full rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
              >
                <option value="">None</option>
                <option value="DAILY">Daily</option>
                <option value="WEEKLY">Weekly</option>
                <option value="MONTHLY">Monthly</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <label
                htmlFor="rem-entity-type"
                className="font-medium text-slate-700 dark:text-slate-300"
              >
                Linked Entity Type
              </label>
              <select
                id="rem-entity-type"
                value={entityType}
                onChange={(e) => setEntityType(e.target.value)}
                className="h-9 w-full rounded-md border border-slate-200 bg-white px-3 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
              >
                <option value="">None</option>
                <option value="DEAL">Lead / Deal</option>
                <option value="PROPOSAL">Proposal</option>
                <option value="QUOTATION">Quotation</option>
                <option value="CLIENT">Client</option>
                <option value="MEETING">Meeting</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor="rem-entity-id"
                className="font-medium text-slate-700 dark:text-slate-300"
              >
                Entity ID (optional)
              </label>
              <Input
                id="rem-entity-id"
                placeholder="e.g. LEAD-001 or prop_123"
                value={entityId}
                onChange={(e) => setEntityId(e.target.value)}
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="rem-desc"
              className="font-medium text-slate-700 dark:text-slate-300"
            >
              Notes (optional)
            </label>
            <textarea
              id="rem-desc"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Context for this follow-up..."
              className="w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onClose}
              disabled={isSaving}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              size="sm"
              disabled={isSaving}
              className="gap-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
            >
              {isSaving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {initialReminder ? "Save Changes" : "Create Reminder"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default ReminderModal;

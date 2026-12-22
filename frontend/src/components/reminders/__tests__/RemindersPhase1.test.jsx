import React from "react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { NotificationBell } from "@/components/reminders/NotificationBell";
import { FollowUpsWidget } from "@/components/reminders/FollowUpsWidget";
import { ReminderConfirmationCard } from "@/components/reminders/ReminderConfirmationCard";
import { Reminders } from "@/pages/Reminders";
import { reminderService } from "@/services/reminderService";

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: "usr_1",
      email: "rep@salespilot.ai",
      full_name: "Alex Rep",
      role: "rep",
      organization_id: "org_1",
      organization_name: "Acme Org",
    },
    isAuthenticated: true,
    isLoading: false,
  }),
}));

vi.mock("@/context/ToastContext", () => ({
  useToast: () => ({ addToast: vi.fn() }),
}));

vi.mock("@/services/reminderService", () => ({
  reminderService: {
    listNotifications: vi.fn(),
    markNotificationRead: vi.fn(),
    markAllNotificationsRead: vi.fn(),
    getSummary: vi.fn(),
    listReminders: vi.fn(),
    createReminder: vi.fn(),
    updateReminder: vi.fn(),
    completeReminder: vi.fn(),
    snoozeReminder: vi.fn(),
    cancelReminder: vi.fn(),
  },
}));

function wrap(ui) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Phase 1 Reminder UI Components", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("NotificationBell displays unread badge and marks all read", async () => {
    reminderService.listNotifications.mockResolvedValue({
      items: [
        {
          id: "n_1",
          reminder_id: "rem_1",
          title: "Follow up with Infosys",
          body: "Due: 2026-12-20 10:00 IST",
          related_entity_type: "DEAL",
          related_entity_id: "LEAD-001",
          is_read: false,
        },
      ],
      unread_count: 1,
      total: 1,
    });
    reminderService.markAllNotificationsRead.mockResolvedValue({
      marked_read: 1,
    });

    wrap(<NotificationBell />);

    const badge = await screen.findByTestId("notification-unread-badge");
    expect(badge).toHaveTextContent("1");

    fireEvent.click(screen.getByLabelText("Open notifications"));
    expect(
      await screen.findByText("Follow up with Infosys"),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByText("Mark all read"));
    await waitFor(() => {
      expect(reminderService.markAllNotificationsRead).toHaveBeenCalledTimes(1);
    });
  });

  it("FollowUpsWidget renders tabs and marks a reminder done", async () => {
    const pastIso = new Date(Date.now() - 3600 * 1000).toISOString();
    reminderService.getSummary.mockResolvedValue({
      overdue: 1,
      due_today: 0,
      upcoming_7d: 0,
      total_pending: 1,
    });
    reminderService.listReminders.mockResolvedValue({
      items: [
        {
          id: "rem_overdue_1",
          title: "Send revised quote",
          due_at: pastIso,
          due_at_local: "2026-12-16 14:00 IST",
          status: "PENDING",
          priority: "HIGH",
          related_entity_id: "LEAD-001",
        },
      ],
      total: 1,
    });
    reminderService.completeReminder.mockResolvedValue({
      id: "rem_overdue_1",
      status: "DONE",
    });

    wrap(<FollowUpsWidget />);

    expect(await screen.findByText("Send revised quote")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Done/i }));
    await waitFor(() => {
      expect(reminderService.completeReminder).toHaveBeenCalledWith(
        "rem_overdue_1",
      );
    });
  });

  it("ReminderConfirmationCard displays IST time and supports snooze action", async () => {
    reminderService.snoozeReminder.mockResolvedValue({
      id: "rem_chat_1",
      title: "Follow up with Infosys",
      due_at_local: "2026-12-20 15:30 IST",
      timezone: "Asia/Kolkata",
      status: "SNOOZED",
      priority: "MEDIUM",
      channel: "BOTH",
    });

    wrap(
      <ReminderConfirmationCard
        reminderResult={{
          reminder: {
            id: "rem_chat_1",
            title: "Follow up with Infosys",
            due_at_local: "2026-12-19 15:30 IST",
            timezone: "Asia/Kolkata",
            status: "PENDING",
            priority: "MEDIUM",
            channel: "BOTH",
            related_entity_type: "DEAL",
            related_entity_id: "LEAD-001",
          },
          entity_label: "Infosys (LEAD-001)",
        }}
      />,
    );

    expect(screen.getByText("Follow up with Infosys")).toBeInTheDocument();
    expect(screen.getByText(/2026-12-19 15:30 IST/)).toBeInTheDocument();
    expect(screen.getByText("Infosys (LEAD-001)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Snooze 1h/i }));
    await waitFor(() => {
      expect(reminderService.snoozeReminder).toHaveBeenCalledWith(
        "rem_chat_1",
        { minutes: 60 },
      );
    });
  });

  it("Reminders page opens modal and creates a new reminder", async () => {
    reminderService.getSummary.mockResolvedValue({
      overdue: 0,
      due_today: 1,
      upcoming_7d: 1,
      total_pending: 1,
    });
    reminderService.listReminders.mockResolvedValue({ items: [], total: 0 });
    reminderService.createReminder.mockResolvedValue({
      id: "rem_new",
      title: "Call CFO",
    });

    wrap(<Reminders />);

    fireEvent.click(
      await screen.findByRole("button", { name: /New Reminder/i }),
    );
    fireEvent.change(screen.getByLabelText(/Title/i), {
      target: { value: "Call CFO" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Create Reminder/i }));

    await waitFor(() => {
      expect(reminderService.createReminder).toHaveBeenCalledTimes(1);
    });
    expect(reminderService.createReminder.mock.calls[0][0].title).toBe(
      "Call CFO",
    );
  });
});

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Users,
  UserPlus,
  Search,
  KeyRound,
  UserX,
  UserCheck,
  Copy,
  Check,
  History,
  ShieldCheck,
} from "lucide-react";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  EmptyState,
  Input,
  Select,
  Skeleton,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import { authService } from "@/services/authService";

function formatDateTime(value) {
  if (!value) return "Never";
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return "Never";
  return dt.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function roleBadgeVariant(role) {
  const normalized = (role || "").toLowerCase();
  if (normalized === "admin") return "info";
  if (normalized === "manager") return "warning";
  return "outline";
}

export function Team() {
  const { user: currentUser } = useAuth();
  const { addToast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  const [addOpen, setAddOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newRole, setNewRole] = useState("rep");
  const [newTempPassword, setNewTempPassword] = useState("");

  const [revealedSecret, setRevealedSecret] = useState(null);
  const [copiedSecret, setCopiedSecret] = useState(false);

  const [confirmAction, setConfirmAction] = useState(null); // { type: 'deactivate' | 'reactivate' | 'reset', member }

  const membersQuery = useQuery({
    queryKey: ["team-members", search, roleFilter, statusFilter],
    queryFn: () =>
      authService.listTeamMembers({
        search: search.trim() || undefined,
        role: roleFilter !== "all" ? roleFilter : undefined,
        is_active:
          statusFilter === "active"
            ? true
            : statusFilter === "inactive"
              ? false
              : undefined,
      }),
  });

  const auditQuery = useQuery({
    queryKey: ["team-audit-logs"],
    queryFn: () => authService.getTeamAuditLogs(25),
  });

  const invalidateTeam = () => {
    queryClient.invalidateQueries({ queryKey: ["team-members"] });
    queryClient.invalidateQueries({ queryKey: ["team-audit-logs"] });
  };

  const createMemberMut = useMutation({
    mutationFn: (payload) => authService.inviteUser(payload),
    onSuccess: (created) => {
      invalidateTeam();
      setAddOpen(false);
      setNewName("");
      setNewEmail("");
      setNewRole("rep");
      setNewTempPassword("");
      setCopiedSecret(false);
      setRevealedSecret({
        email: created.email,
        fullName: created.full_name,
        temporaryPassword: created.temporary_password,
        mode: "created",
      });
      addToast(`Created member ${created.email} (${created.role}).`);
    },
    onError: (err) =>
      addToast(err.message || "Unable to add team member", "error"),
  });

  const updateMemberMut = useMutation({
    mutationFn: ({ userId, payload }) =>
      authService.updateTeamMember(userId, payload),
    onSuccess: (updated) => {
      invalidateTeam();
      addToast(`Updated ${updated.full_name} (${updated.role}).`);
    },
    onError: (err) =>
      addToast(err.message || "Unable to update member", "error"),
  });

  const deactivateMut = useMutation({
    mutationFn: (userId) => authService.deactivateTeamMember(userId),
    onSuccess: (updated) => {
      invalidateTeam();
      setConfirmAction(null);
      addToast(`Deactivated ${updated.email} and revoked active sessions.`);
    },
    onError: (err) =>
      addToast(err.message || "Unable to deactivate member", "error"),
  });

  const reactivateMut = useMutation({
    mutationFn: (userId) => authService.reactivateTeamMember(userId),
    onSuccess: (updated) => {
      invalidateTeam();
      setConfirmAction(null);
      addToast(`Reactivated ${updated.email}.`);
    },
    onError: (err) =>
      addToast(err.message || "Unable to reactivate member", "error"),
  });

  const resetPasswordMut = useMutation({
    mutationFn: (userId) => authService.resetMemberPassword(userId, {}),
    onSuccess: (res) => {
      invalidateTeam();
      setConfirmAction(null);
      setCopiedSecret(false);
      setRevealedSecret({
        email: res.user.email,
        fullName: res.user.full_name,
        temporaryPassword: res.temporary_password,
        mode: "reset",
      });
      addToast(`Temporary password generated for ${res.user.email}.`);
    },
    onError: (err) =>
      addToast(err.message || "Unable to reset password", "error"),
  });

  const handleCopyTempPassword = async () => {
    if (!revealedSecret?.temporaryPassword) return;
    try {
      await navigator.clipboard.writeText(revealedSecret.temporaryPassword);
      setCopiedSecret(true);
      addToast("Temporary password copied to clipboard.");
    } catch {
      addToast(
        "Unable to copy automatically; copy manually from the box.",
        "error",
      );
    }
  };

  const handleCreateSubmit = (e) => {
    e.preventDefault();
    const payload = {
      full_name: newName.trim(),
      email: newEmail.trim(),
      role: newRole,
    };
    if (newTempPassword.trim()) {
      payload.password = newTempPassword.trim();
    }
    createMemberMut.mutate(payload);
  };

  const members = membersQuery.data?.members || [];
  const auditLogs = auditQuery.data?.logs || [];
  const activeCount = members.filter((m) => m.is_active).length;
  const activeAdminsCount = members.filter(
    (m) => m.is_active && (m.role || "").toLowerCase() === "admin",
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[var(--border-subtle)] pb-5">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[var(--text-primary)] flex items-center gap-2">
            <Users className="h-5 w-5 text-indigo-500" />
            Team Management
          </h2>
          <p className="text-sm text-[var(--text-muted)] mt-1">
            Manage logins, roles, and access controls for{" "}
            <strong>{currentUser?.organization_name}</strong> ({activeCount}{" "}
            active of {members.length} members).
          </p>
        </div>

        <Button
          onClick={() => setAddOpen(true)}
          className="gap-1.5 self-start sm:self-auto"
        >
          <UserPlus className="h-4 w-4" />
          Add Team Member
        </Button>
      </div>

      {revealedSecret && (
        <Alert
          variant="warning"
          title={
            revealedSecret.mode === "created"
              ? `Temporary login credentials for ${revealedSecret.fullName}`
              : `Password reset complete for ${revealedSecret.fullName}`
          }
          onClose={() => setRevealedSecret(null)}
        >
          <div className="space-y-2 mt-1">
            <p className="text-sm">
              Share this temporary password securely with{" "}
              <strong>{revealedSecret.email}</strong>. It is shown once and they
              will be forced to set a new password at first login.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <code
                data-testid="temp-password-value"
                className="rounded-md bg-slate-900/90 px-3 py-1.5 font-mono text-sm font-semibold text-amber-300 select-all"
              >
                {revealedSecret.temporaryPassword}
              </code>
              <Button
                size="sm"
                variant="outline"
                onClick={handleCopyTempPassword}
                className="gap-1.5"
              >
                {copiedSecret ? (
                  <Check className="h-3.5 w-3.5" />
                ) : (
                  <Copy className="h-3.5 w-3.5" />
                )}
                {copiedSecret ? "Copied" : "Copy"}
              </Button>
            </div>
          </div>
        </Alert>
      )}

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="relative">
              <Search className="h-4 w-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search members by name or email..."
                aria-label="Search team members"
                className="pl-9"
              />
            </div>
            <Select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              aria-label="Filter by role"
            >
              <option value="all">All roles</option>
              <option value="admin">Admin</option>
              <option value="manager">Manager</option>
              <option value="rep">Rep</option>
            </Select>
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by status"
            >
              <option value="all">All statuses</option>
              <option value="active">Active only</option>
              <option value="inactive">Deactivated only</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Member Directory Table */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-indigo-500" />
            Organization Members
          </CardTitle>
          <CardDescription>
            Admins control roles and access. Deactivating or resetting a
            password immediately revokes active sessions.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {membersQuery.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : membersQuery.error ? (
            <Alert variant="destructive" title="Unable to load team members">
              {membersQuery.error.message}
            </Alert>
          ) : members.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No matching team members"
              description="Adjust your search or filters, or add a new member to get started."
              action={
                <Button size="sm" onClick={() => setAddOpen(true)}>
                  Add Team Member
                </Button>
              }
            />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Member</TableHead>
                  <TableHead>Role</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Last Login</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {members.map((member) => {
                  const isSelf = member.id === currentUser?.id;
                  return (
                    <TableRow key={member.id}>
                      <TableCell>
                        <div className="flex flex-col">
                          <span className="font-medium text-sm text-[var(--text-primary)]">
                            {member.full_name}
                            {isSelf && (
                              <span className="ml-2 text-xs text-indigo-600 dark:text-indigo-400">
                                (You)
                              </span>
                            )}
                          </span>
                          <span className="text-xs text-[var(--text-muted)]">
                            {member.email}
                          </span>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Select
                          value={member.role}
                          aria-label={`Role for ${member.email}`}
                          disabled={updateMemberMut.isPending}
                          onChange={(e) =>
                            updateMemberMut.mutate({
                              userId: member.id,
                              payload: { role: e.target.value },
                            })
                          }
                          className="h-8 w-32 text-sm"
                        >
                          <option value="admin">admin</option>
                          <option value="manager">manager</option>
                          <option value="rep">rep</option>
                        </Select>
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap gap-1.5">
                          <Badge
                            variant={
                              member.is_active ? "success" : "destructive"
                            }
                            dot
                          >
                            {member.is_active ? "Active" : "Deactivated"}
                          </Badge>
                          {member.must_change_password && (
                            <Badge variant="warning">Temp password</Badge>
                          )}
                        </div>
                      </TableCell>
                      <TableCell className="text-sm text-[var(--text-muted)]">
                        {formatDateTime(member.last_login_at)}
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="inline-flex flex-wrap justify-end gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              setConfirmAction({ type: "reset", member })
                            }
                            className="gap-1 text-xs"
                          >
                            <KeyRound className="h-3.5 w-3.5" />
                            Reset Password
                          </Button>
                          {member.is_active ? (
                            <Button
                              size="sm"
                              variant="destructive"
                              disabled={
                                (member.role || "").toLowerCase() === "admin" &&
                                activeAdminsCount <= 1
                              }
                              title={
                                (member.role || "").toLowerCase() === "admin" &&
                                activeAdminsCount <= 1
                                  ? "Cannot deactivate the last active admin"
                                  : `Deactivate ${member.email}`
                              }
                              onClick={() =>
                                setConfirmAction({ type: "deactivate", member })
                              }
                              className="gap-1"
                            >
                              <UserX
                                className="h-3.5 w-3.5"
                                aria-hidden="true"
                              />
                              Deactivate
                            </Button>
                          ) : (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                setConfirmAction({ type: "reactivate", member })
                              }
                              className="gap-1 text-xs"
                            >
                              <UserCheck className="h-3.5 w-3.5" />
                              Reactivate
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Audit Log */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base flex items-center gap-2">
            <History className="h-4 w-4 text-indigo-500" />
            Member Audit Trail
          </CardTitle>
          <CardDescription>
            Every member creation, role change, deactivation, reactivation, and
            password reset is logged.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {auditLogs.length === 0 ? (
            <p className="text-sm text-[var(--text-muted)]">
              No member changes recorded yet.
            </p>
          ) : (
            <div className="space-y-2">
              {auditLogs.map((entry) => (
                <div
                  key={entry.id}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border border-[var(--border-subtle)] px-3 py-2 text-sm"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline" className="font-mono text-xs">
                      {entry.action}
                    </Badge>
                    <span className="font-medium text-[var(--text-primary)]">
                      {entry.details?.email || entry.target_user_id}
                    </span>
                  </div>
                  <span className="text-xs text-[var(--text-muted)]">
                    {formatDateTime(entry.created_at)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Add Member Dialog */}
      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Team Member</DialogTitle>
            <DialogDescription>
              Create a login inside {currentUser?.organization_name}. Leave
              temporary password blank to auto-generate a strong 16-character
              credential.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="add-member-name"
                className="block text-sm font-medium"
              >
                Full Name
              </label>
              <Input
                id="add-member-name"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Priya Sharma"
                required
              />
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor="add-member-email"
                className="block text-sm font-medium"
              >
                Work Email
              </label>
              <Input
                id="add-member-email"
                type="email"
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                placeholder="priya@company.com"
                required
              />
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor="add-member-role"
                className="block text-sm font-medium"
              >
                Role
              </label>
              <Select
                id="add-member-role"
                value={newRole}
                onChange={(e) => setNewRole(e.target.value)}
              >
                <option value="rep">
                  Rep — view &amp; create leads, proposals, uploads
                </option>
                <option value="manager">
                  Manager — + approve/reject &amp; delete records
                </option>
                <option value="admin">
                  Admin — full access + team management
                </option>
              </Select>
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor="add-member-temp-pw"
                className="block text-sm font-medium"
              >
                Temporary Password (optional)
              </label>
              <Input
                id="add-member-temp-pw"
                type="text"
                minLength={8}
                value={newTempPassword}
                onChange={(e) => setNewTempPassword(e.target.value)}
                placeholder="Leave blank to auto-generate securely"
              />
            </div>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setAddOpen(false)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={createMemberMut.isPending}>
                {createMemberMut.isPending ? "Creating..." : "Create Member"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Confirm Destructive Action Dialog */}
      <Dialog
        open={Boolean(confirmAction)}
        onOpenChange={(open) => !open && setConfirmAction(null)}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {confirmAction?.type === "deactivate"
                ? "Deactivate Team Member"
                : confirmAction?.type === "reactivate"
                  ? "Reactivate Team Member"
                  : "Reset Member Password"}
            </DialogTitle>
            <DialogDescription>
              {confirmAction?.type === "deactivate" &&
                `Deactivating ${confirmAction.member.email} immediately revokes all active sessions and prevents sign-in.`}
              {confirmAction?.type === "reactivate" &&
                `Reactivating ${confirmAction.member.email} restores sign-in access with their existing role (${confirmAction.member.role}).`}
              {confirmAction?.type === "reset" &&
                `Generating a new temporary password for ${confirmAction.member.email} revokes existing sessions and requires a password change at next login.`}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setConfirmAction(null)}
            >
              Cancel
            </Button>
            {confirmAction?.type === "deactivate" && (
              <Button
                variant="destructive"
                disabled={deactivateMut.isPending}
                onClick={() => deactivateMut.mutate(confirmAction.member.id)}
              >
                {deactivateMut.isPending
                  ? "Deactivating..."
                  : "Confirm Deactivate"}
              </Button>
            )}
            {confirmAction?.type === "reactivate" && (
              <Button
                disabled={reactivateMut.isPending}
                onClick={() => reactivateMut.mutate(confirmAction.member.id)}
              >
                {reactivateMut.isPending
                  ? "Reactivating..."
                  : "Confirm Reactivate"}
              </Button>
            )}
            {confirmAction?.type === "reset" && (
              <Button
                disabled={resetPasswordMut.isPending}
                onClick={() => resetPasswordMut.mutate(confirmAction.member.id)}
              >
                {resetPasswordMut.isPending
                  ? "Resetting..."
                  : "Generate Temporary Password"}
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default Team;

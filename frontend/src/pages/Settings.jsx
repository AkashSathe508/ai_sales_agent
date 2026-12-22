import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  Settings as SettingsIcon,
  User,
  Lock,
  Sun,
  Moon,
  UserPlus,
  Users,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { useToast } from "@/context/ToastContext";
import { authService } from "@/services/authService";

export function Settings() {
  const { user, refreshUser } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const { addToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteName, setInviteName] = useState("");
  const [invitePassword, setInvitePassword] = useState("");
  const [inviteRole, setInviteRole] = useState("rep");
  const [inviting, setInviting] = useState(false);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await authService.updateMe({ full_name: fullName });
      await refreshUser();
      addToast("Profile updated.");
    } catch (err) {
      addToast(err.message || "Unable to update profile", "error");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setSavingPassword(true);
    try {
      await authService.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      addToast("Password changed.");
    } catch (err) {
      addToast(err.message || "Unable to change password", "error");
    } finally {
      setSavingPassword(false);
    }
  };

  const [inviteTempPassword, setInviteTempPassword] = useState(null);

  const handleInvite = async (e) => {
    e.preventDefault();
    setInviting(true);
    setInviteTempPassword(null);
    try {
      const payload = {
        email: inviteEmail,
        full_name: inviteName,
        role: inviteRole,
      };
      if (invitePassword.trim()) payload.password = invitePassword.trim();
      const res = await authService.inviteUser(payload);
      setInviteEmail("");
      setInviteName("");
      setInvitePassword("");
      setInviteTempPassword({
        email: res.email,
        password: res.temporary_password,
      });
      addToast(`Added ${res.email} (${inviteRole}).`);
    } catch (err) {
      addToast(err.message || "Unable to invite user", "error");
    } finally {
      setInviting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-slate-200 pb-5 dark:border-slate-800">
        <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
          <SettingsIcon className="h-5 w-5 text-indigo-500" />
          Account &amp; Workspace Settings
        </h2>
        <p className="text-sm text-[color:var(--text-muted)] mt-1">
          Manage your profile, password, appearance, and team roles.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base flex items-center gap-2">
              <User className="h-4 w-4 text-indigo-500" />
              Profile
            </CardTitle>
            <div className="flex flex-wrap items-center gap-1.5 text-sm text-[color:var(--text-muted)]">
              <span>Organization: {user?.organization_name} • Role:</span>
              <Badge variant="outline" className="text-[11px] uppercase">
                {user?.role}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveProfile} className="space-y-3 text-sm">
              <div>
                <label
                  htmlFor="profile-email"
                  className="block font-medium text-[color:var(--text-secondary)] mb-1"
                >
                  Email
                </label>
                <Input id="profile-email" value={user?.email || ""} disabled />
              </div>
              <div>
                <label
                  htmlFor="profile-full-name"
                  className="block font-medium text-[color:var(--text-secondary)] mb-1"
                >
                  Full Name
                </label>
                <Input
                  id="profile-full-name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
              <Button
                type="submit"
                size="sm"
                disabled={savingProfile}
                className="font-semibold"
              >
                {savingProfile ? "Saving..." : "Save Profile"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base flex items-center gap-2">
              <Lock className="h-4 w-4 text-indigo-500" />
              Change Password
            </CardTitle>
            <CardDescription className="text-sm">
              Update your account credentials
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleChangePassword} className="space-y-3 text-sm">
              <div>
                <label
                  htmlFor="current-password"
                  className="block font-medium text-[color:var(--text-secondary)] mb-1"
                >
                  Current Password
                </label>
                <Input
                  id="current-password"
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                />
              </div>
              <div>
                <label
                  htmlFor="new-password"
                  className="block font-medium text-[color:var(--text-secondary)] mb-1"
                >
                  New Password (8+ chars)
                </label>
                <Input
                  id="new-password"
                  type="password"
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                />
              </div>
              <Button
                type="submit"
                size="sm"
                disabled={savingPassword}
                className="font-semibold"
              >
                {savingPassword ? "Updating..." : "Update Password"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Appearance</CardTitle>
            <CardDescription className="text-sm">
              Toggle between light and dark interface themes
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={toggleTheme}
              className="gap-2"
            >
              {isDark ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
              {isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
            </Button>
          </CardContent>
        </Card>

        {(user?.role || "").toLowerCase() === "admin" && (
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-base flex items-center gap-2">
                  <UserPlus className="h-4 w-4 text-indigo-500" />
                  Add Team Member
                </CardTitle>
                <Link
                  to="/team"
                  className="inline-flex items-center gap-1 text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  <Users className="h-3.5 w-3.5" />
                  Open Team Directory
                </Link>
              </div>
              <CardDescription className="text-sm">
                Admins can invite managers or reps to {user.organization_name}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {inviteTempPassword && (
                <Alert variant="warning">
                  Temporary password for{" "}
                  <strong>{inviteTempPassword.email}</strong>:{" "}
                  <code className="font-mono font-semibold">
                    {inviteTempPassword.password}
                  </code>{" "}
                  (shown once; password change required on first login).
                </Alert>
              )}
              <form onSubmit={handleInvite} className="space-y-3 text-sm">
                <div>
                  <label
                    htmlFor="invite-full-name"
                    className="block font-medium text-[color:var(--text-secondary)] mb-1"
                  >
                    Full Name
                  </label>
                  <Input
                    id="invite-full-name"
                    placeholder="Full name"
                    value={inviteName}
                    onChange={(e) => setInviteName(e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label
                    htmlFor="invite-email"
                    className="block font-medium text-[color:var(--text-secondary)] mb-1"
                  >
                    Email Address
                  </label>
                  <Input
                    id="invite-email"
                    type="email"
                    placeholder="teammate@company.com"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    required
                  />
                </div>
                <div className="flex flex-col sm:flex-row gap-2">
                  <div className="flex-1">
                    <label
                      htmlFor="invite-temp-password"
                      className="block font-medium text-[color:var(--text-secondary)] mb-1"
                    >
                      Temporary Password
                    </label>
                    <Input
                      id="invite-temp-password"
                      type="password"
                      minLength={8}
                      placeholder="Optional — blank auto-generates"
                      value={invitePassword}
                      onChange={(e) => setInvitePassword(e.target.value)}
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="invite-role"
                      className="block font-medium text-[color:var(--text-secondary)] mb-1"
                    >
                      Role
                    </label>
                    <Select
                      id="invite-role"
                      value={inviteRole}
                      onChange={(e) => setInviteRole(e.target.value)}
                      aria-label="User role"
                    >
                      <option value="rep">rep</option>
                      <option value="manager">manager</option>
                      <option value="admin">admin</option>
                    </Select>
                  </div>
                </div>
                <Button
                  type="submit"
                  size="sm"
                  disabled={inviting}
                  className="font-semibold"
                >
                  {inviting ? "Adding..." : "Add User"}
                </Button>
              </form>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}

export default Settings;

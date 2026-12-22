import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ShieldAlert,
  KeyRound,
  Eye,
  EyeOff,
  LogOut,
  Loader2,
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
import { Alert } from "@/components/ui/alert";
import { useAuth } from "@/context/AuthContext";
import { authService } from "@/services/authService";
import { useToast } from "@/context/ToastContext";

export function ForcePasswordChange() {
  const { user, login, logout } = useAuth();
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }
    if (newPassword === currentPassword) {
      setError("New password must differ from your temporary password.");
      return;
    }

    setSubmitting(true);
    try {
      await authService.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      await login({ email: user.email, password: newPassword });
      addToast("Password updated. Welcome to SalesPilot AI.");
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message || "Unable to update password");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <Card level={2} className="w-full max-w-md">
        <CardHeader className="space-y-2">
          <div className="flex items-center gap-2 text-amber-600 dark:text-amber-400">
            <ShieldAlert className="h-5 w-5" />
            <span className="text-xs font-semibold uppercase tracking-wider">
              First-Login Security Check
            </span>
          </div>
          <CardTitle className="text-xl">Change Temporary Password</CardTitle>
          <CardDescription>
            Signed in as <strong>{user?.email}</strong>. Set a personal password
            before accessing{" "}
            {user?.organization_name || "your organization workspace"}.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {error && (
            <Alert variant="destructive" title="Password Update Failed">
              {error}
            </Alert>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="force-current-pw"
                className="block text-sm font-medium text-[var(--text-primary)]"
              >
                Temporary Password
              </label>
              <Input
                id="force-current-pw"
                type={showPasswords ? "text" : "password"}
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
                autoComplete="current-password"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="force-new-pw"
                className="block text-sm font-medium text-[var(--text-primary)]"
              >
                New Password (minimum 8 characters)
              </label>
              <Input
                id="force-new-pw"
                type={showPasswords ? "text" : "password"}
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                autoComplete="new-password"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="force-confirm-pw"
                className="block text-sm font-medium text-[var(--text-primary)]"
              >
                Confirm New Password
              </label>
              <Input
                id="force-confirm-pw"
                type={showPasswords ? "text" : "password"}
                minLength={8}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                autoComplete="new-password"
              />
            </div>

            <div className="flex items-center justify-between">
              <button
                type="button"
                onClick={() => setShowPasswords((prev) => !prev)}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded px-1 py-0.5"
              >
                {showPasswords ? (
                  <EyeOff className="h-3.5 w-3.5" />
                ) : (
                  <Eye className="h-3.5 w-3.5" />
                )}
                {showPasswords ? "Hide passwords" : "Show passwords"}
              </button>

              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => logout()}
                className="gap-1.5"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </Button>
            </div>

            <Button
              type="submit"
              className="w-full gap-2"
              disabled={submitting}
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <KeyRound className="h-4 w-4" />
              )}
              {submitting
                ? "Updating Password..."
                : "Save New Password & Continue"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}

export default ForcePasswordChange;

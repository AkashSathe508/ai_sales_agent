import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Settings as SettingsIcon, User, Lock, Sun, Moon, UserPlus, Users } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { useAuth } from '@/context/AuthContext';
import { useTheme } from '@/context/ThemeContext';
import { useToast } from '@/context/ToastContext';
import { authService } from '@/services/authService';

export function Settings() {
  const { user, refreshUser } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const { addToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [savingPassword, setSavingPassword] = useState(false);

  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteName, setInviteName] = useState('');
  const [invitePassword, setInvitePassword] = useState('');
  const [inviteRole, setInviteRole] = useState('rep');
  const [inviting, setInviting] = useState(false);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await authService.updateMe({ full_name: fullName });
      await refreshUser();
      addToast('Profile updated.');
    } catch (err) {
      addToast(err.message || 'Unable to update profile', 'error');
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
      setCurrentPassword('');
      setNewPassword('');
      addToast('Password changed.');
    } catch (err) {
      addToast(err.message || 'Unable to change password', 'error');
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
      setInviteEmail('');
      setInviteName('');
      setInvitePassword('');
      setInviteTempPassword({ email: res.email, password: res.temporary_password });
      addToast(`Added ${res.email} (${inviteRole}).`);
    } catch (err) {
      addToast(err.message || 'Unable to invite user', 'error');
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
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
          Manage your profile, password, appearance, and team roles.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm flex items-center gap-2">
              <User className="h-4 w-4 text-indigo-500" />
              Profile
            </CardTitle>
            <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">
              <span>Organization: {user?.organization_name} • Role:</span>
              <Badge variant="outline" className="text-[10px] uppercase">
                {user?.role}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveProfile} className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Email
                </label>
                <Input value={user?.email || ''} disabled className="text-xs h-9" />
              </div>
              <div>
                <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Full Name
                </label>
                <Input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="text-xs h-9"
                  required
                />
              </div>
              <Button
                type="submit"
                size="sm"
                disabled={savingProfile}
                className="text-xs font-semibold"
              >
                {savingProfile ? 'Saving...' : 'Save Profile'}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm flex items-center gap-2">
              <Lock className="h-4 w-4 text-indigo-500" />
              Change Password
            </CardTitle>
            <CardDescription className="text-xs">Update your account credentials</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleChangePassword} className="space-y-3 text-xs">
              <div>
                <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Current Password
                </label>
                <Input
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="text-xs h-9"
                  required
                />
              </div>
              <div>
                <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
                  New Password (8+ chars)
                </label>
                <Input
                  type="password"
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="text-xs h-9"
                  required
                />
              </div>
              <Button
                type="submit"
                size="sm"
                disabled={savingPassword}
                className="text-xs font-semibold"
              >
                {savingPassword ? 'Updating...' : 'Update Password'}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Appearance</CardTitle>
            <CardDescription className="text-xs">
              Toggle between light and dark interface themes
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={toggleTheme}
              className="gap-2 text-xs"
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              {isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
            </Button>
          </CardContent>
        </Card>

        {(user?.role || '').toLowerCase() === 'admin' && (
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-sm flex items-center gap-2">
                  <UserPlus className="h-4 w-4 text-indigo-500" />
                  Add Team Member
                </CardTitle>
                <Link
                  to="/team"
                  className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  <Users className="h-3.5 w-3.5" />
                  Open Team Directory
                </Link>
              </div>
              <CardDescription className="text-xs">
                Admins can invite managers or reps to {user.organization_name}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {inviteTempPassword && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
                  Temporary password for <strong>{inviteTempPassword.email}</strong>:{' '}
                  <code className="font-mono font-semibold">{inviteTempPassword.password}</code>{' '}
                  (shown once; password change required on first login).
                </div>
              )}
              <form onSubmit={handleInvite} className="space-y-3 text-xs">
                <Input
                  placeholder="Full name"
                  value={inviteName}
                  onChange={(e) => setInviteName(e.target.value)}
                  className="text-xs h-9"
                  required
                />
                <Input
                  type="email"
                  placeholder="teammate@company.com"
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  className="text-xs h-9"
                  required
                />
                <div className="flex flex-col sm:flex-row gap-2">
                  <Input
                    type="password"
                    minLength={8}
                    placeholder="Temporary password (optional — blank auto-generates)"
                    value={invitePassword}
                    onChange={(e) => setInvitePassword(e.target.value)}
                    className="text-xs h-9 flex-1"
                  />
                  <select
                    value={inviteRole}
                    onChange={(e) => setInviteRole(e.target.value)}
                    aria-label="User role"
                    className="h-9 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200 dark:focus-visible:border-indigo-400"
                  >
                    <option value="rep">rep</option>
                    <option value="manager">manager</option>
                    <option value="admin">admin</option>
                  </select>
                </div>
                <Button
                  type="submit"
                  size="sm"
                  disabled={inviting}
                  className="text-xs font-semibold"
                >
                  {inviting ? 'Adding...' : 'Add User'}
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

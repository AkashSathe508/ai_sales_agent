import React, { Suspense, lazy } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { DashboardLayout } from "@/layouts/DashboardLayout";
import { ProtectedRoute } from "@/routes/ProtectedRoute";
import { Skeleton } from "@/components/ui/skeleton";

const Login = lazy(() =>
  import("@/pages/Login").then((m) => ({ default: m.Login })),
);
const Register = lazy(() =>
  import("@/pages/Register").then((m) => ({ default: m.Register })),
);
const ForcePasswordChange = lazy(() =>
  import("@/pages/ForcePasswordChange").then((m) => ({
    default: m.ForcePasswordChange,
  })),
);
const Dashboard = lazy(() =>
  import("@/pages/Dashboard").then((m) => ({ default: m.Dashboard })),
);
const Workspace = lazy(() =>
  import("@/pages/Workspace").then((m) => ({ default: m.Workspace })),
);
const Leads = lazy(() =>
  import("@/pages/Leads").then((m) => ({ default: m.Leads })),
);
const LeadDetails = lazy(() =>
  import("@/pages/LeadDetails").then((m) => ({ default: m.LeadDetails })),
);
const Proposals = lazy(() =>
  import("@/pages/Proposals").then((m) => ({ default: m.Proposals })),
);
const ProposalDetails = lazy(() =>
  import("@/pages/ProposalDetails").then((m) => ({
    default: m.ProposalDetails,
  })),
);
const Reminders = lazy(() =>
  import("@/pages/Reminders").then((m) => ({ default: m.Reminders })),
);
const Documents = lazy(() =>
  import("@/pages/Documents").then((m) => ({ default: m.Documents })),
);
const Team = lazy(() =>
  import("@/pages/Team").then((m) => ({ default: m.Team })),
);
const Settings = lazy(() =>
  import("@/pages/Settings").then((m) => ({ default: m.Settings })),
);

function RouteFallback() {
  return (
    <div className="space-y-4 p-4">
      <Skeleton className="h-10 w-64" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}

export function AppRoutes() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route element={<ProtectedRoute allowPendingPasswordChange />}>
          <Route
            path="/force-password-change"
            element={<ForcePasswordChange />}
          />
        </Route>
        <Route element={<ProtectedRoute />}>
          <Route element={<DashboardLayout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/workspace" element={<Workspace />} />
            <Route path="/leads" element={<Leads />} />
            <Route path="/leads/:id" element={<LeadDetails />} />
            <Route path="/proposals" element={<Proposals />} />
            <Route path="/proposals/:id" element={<ProposalDetails />} />
            <Route path="/reminders" element={<Reminders />} />
            <Route path="/knowledge" element={<Documents />} />
            <Route
              path="/documents"
              element={<Navigate to="/knowledge" replace />}
            />
            <Route path="/settings" element={<Settings />} />
            <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
              <Route path="/team" element={<Team />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
  );
}

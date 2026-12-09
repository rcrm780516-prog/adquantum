import { createBrowserRouter, Navigate } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { RequireAuth } from "./guards";
import LoginPage from "../features/auth/LoginPage";
import OnboardingPage from "../features/onboarding/OnboardingPage";
import DashboardPage from "../features/campaigns/DashboardPage";
import BriefPage from "../features/brief/BriefPage";
import CreativesPage from "../features/creatives/CreativesPage";
import LaunchPage from "../features/campaigns/LaunchPage";

export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  {
    element: (
      <RequireAuth>
        <AppShell />
      </RequireAuth>
    ),
    children: [
      { path: "/dashboard", element: <DashboardPage /> },
      { path: "/onboarding", element: <OnboardingPage /> },
      { path: "/brief", element: <RequireAuth onboarded><BriefPage /></RequireAuth> },
      { path: "/creatives", element: <RequireAuth onboarded><CreativesPage /></RequireAuth> },
      { path: "/launch", element: <RequireAuth onboarded><LaunchPage /></RequireAuth> },
    ],
  },
  { path: "*", element: <Navigate to="/dashboard" replace /> },
]);

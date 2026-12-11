import { createBrowserRouter, Navigate } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { RequireAuth } from "./guards";
import LoginPage from "../features/auth/LoginPage";
import OnboardingPage from "../features/onboarding/OnboardingPage";
import DashboardPage from "../features/campaigns/DashboardPage";
import BriefPage from "../features/brief/BriefPage";
import CreativesPage from "../features/creatives/CreativesPage";
import LaunchPage from "../features/campaigns/LaunchPage";
import SocialPostsPage from "../features/social/SocialPostsPage";
import InfraPage from "../features/infra/InfraPage";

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
      { path: "/brief", element: <BriefPage /> },
      { path: "/creatives", element: <CreativesPage /> },
      { path: "/launch", element: <LaunchPage /> },
      { path: "/content", element: <SocialPostsPage /> },
      { path: "/infra", element: <InfraPage /> },
    ],
  },
  { path: "*", element: <Navigate to="/dashboard" replace /> },
]);

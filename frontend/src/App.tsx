import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { AppLayout } from "@/components/layout/AppLayout";
import { LoadingSkeleton } from "@/components/shared/UIPrimitives";

const DashboardPage = lazy(() =>
  import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const AnalysisPage = lazy(() =>
  import("@/pages/AnalysisPage").then((m) => ({ default: m.AnalysisPage }))
);
const VideoAnalysisPage = lazy(() =>
  import("@/pages/VideoAnalysisPage").then((m) => ({ default: m.VideoAnalysisPage }))
);
const EnhancementPage = lazy(() =>
  import("@/pages/EnhancementPage").then((m) => ({ default: m.EnhancementPage }))
);
const ForensicsPage = lazy(() =>
  import("@/pages/ForensicsPage").then((m) => ({ default: m.ForensicsPage }))
);
const HistoryPage = lazy(() =>
  import("@/pages/HistoryPage").then((m) => ({ default: m.HistoryPage }))
);
const SettingsPage = lazy(() =>
  import("@/pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

const PageFallback = () => (
  <div className="space-y-4">
    <LoadingSkeleton className="h-12 w-72" />
    <LoadingSkeleton className="h-64 w-full" />
  </div>
);

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppLayout>
          <Suspense fallback={<PageFallback />}>
            <Routes>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/analysis" element={<AnalysisPage />} />
              <Route path="/video-analysis" element={<VideoAnalysisPage />} />
              <Route path="/enhancement" element={<EnhancementPage />} />
              <Route path="/forensics" element={<ForensicsPage />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </Suspense>
        </AppLayout>
      </BrowserRouter>
      <Toaster
        theme="dark"
        position="bottom-right"
        toastOptions={{
          style: {
            background: "#111827",
            border: "1px solid #283344",
            color: "#F1F5F9",
          },
        }}
      />
    </QueryClientProvider>
  );
}

export default App;

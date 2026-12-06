import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { LoadingState } from './components/UI';
import { LandingPage } from './pages/LandingPage';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { ReviewAnalysisPage } from './pages/ReviewAnalysisPage';
import { ProductIntelligencePage } from './pages/ProductIntelligencePage';
import { ReviewerIntelligencePage } from './pages/ReviewerIntelligencePage';
import { FraudNetworkPage } from './pages/FraudNetworkPage';
import { InvestigationCentrePage } from './pages/InvestigationCentrePage';
import { TrustAnalyticsPage } from './pages/TrustAnalyticsPage';
import { ReportsHistoryPage } from './pages/ReportsHistoryPage';
import { AdminSettingsPage } from './pages/AdminSettingsPage';

const ProtectedRoute: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-950 p-6">
        <LoadingState message="Verifying TRUSTX AI session..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth" replace />;
  }
  return children;
};

export const AppRoutes: React.FC = () => (
  <Routes>
    <Route path="/" element={<LandingPage />} />
    <Route path="/auth" element={<AuthPage />} />
    <Route
      path="/dashboard"
      element={
        <ProtectedRoute>
          <DashboardPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/reviews"
      element={
        <ProtectedRoute>
          <ReviewAnalysisPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/products"
      element={
        <ProtectedRoute>
          <ProductIntelligencePage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/reviewers"
      element={
        <ProtectedRoute>
          <ReviewerIntelligencePage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/network"
      element={
        <ProtectedRoute>
          <FraudNetworkPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/investigations"
      element={
        <ProtectedRoute>
          <InvestigationCentrePage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/analytics"
      element={
        <ProtectedRoute>
          <TrustAnalyticsPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/reports"
      element={
        <ProtectedRoute>
          <ReportsHistoryPage />
        </ProtectedRoute>
      }
    />
    <Route
      path="/admin"
      element={
        <ProtectedRoute>
          <AdminSettingsPage />
        </ProtectedRoute>
      }
    />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
);

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;

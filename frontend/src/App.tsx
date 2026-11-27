import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { ResearchProvider } from './hooks/useResearch';
import { AppLayout } from './layouts/AppLayout';
import { LandingPage } from './pages/LandingPage';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { StockAnalysisPage } from './pages/StockAnalysisPage';
import { MarketDataPage } from './pages/MarketDataPage';
import { ModelComparisonPage } from './pages/ModelComparisonPage';
import { ExplainabilityPage } from './pages/ExplainabilityPage';
import { RiskAnalyticsPage } from './pages/RiskAnalyticsPage';
import { BacktestingPage } from './pages/BacktestingPage';
import { PaperTradingPage } from './pages/PaperTradingPage';
import { ModelRegistryPage } from './pages/ModelRegistryPage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { SettingsAboutPage } from './pages/SettingsAboutPage';
import { LoadingState } from './components/ui';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#070B12] p-6">
        <LoadingState message="Validating session..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth" replace />;
  }
  return <>{children}</>;
};

export const AppRoutes: React.FC = () => (
  <Routes>
    <Route path="/" element={<LandingPage />} />
    <Route path="/auth" element={<AuthPage />} />
    <Route
      element={
        <ProtectedRoute>
          <AppLayout />
        </ProtectedRoute>
      }
    >
      <Route path="/dashboard" element={<DashboardPage />} />
      <Route path="/analysis" element={<StockAnalysisPage />} />
      <Route path="/data" element={<MarketDataPage />} />
      <Route path="/models" element={<ModelComparisonPage />} />
      <Route path="/explainability" element={<ExplainabilityPage />} />
      <Route path="/risk" element={<RiskAnalyticsPage />} />
      <Route path="/backtesting" element={<BacktestingPage />} />
      <Route path="/paper-trading" element={<PaperTradingPage />} />
      <Route path="/registry" element={<ModelRegistryPage />} />
      <Route path="/audit" element={<AuditLogsPage />} />
      <Route path="/settings" element={<SettingsAboutPage />} />
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
);

export const App: React.FC = () => (
  <BrowserRouter>
    <AuthProvider>
      <ResearchProvider>
        <AppRoutes />
      </ResearchProvider>
    </AuthProvider>
  </BrowserRouter>
);

export default App;

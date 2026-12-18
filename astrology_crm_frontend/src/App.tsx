import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { Layout } from "./components/Layout";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import { CustomersPage } from "./pages/CustomersPage";
import { CustomerDetailPage } from "./pages/CustomerDetailPage";
import { CasesPage } from "./pages/CasesPage";
import { CaseWorkbenchPage } from "./pages/CaseWorkbenchPage";
import { CallsPage } from "./pages/CallsPage";
import { CalculatorsPage } from "./pages/CalculatorsPage";
import { SystemHealthPage } from "./pages/SystemHealthPage";
import { KundaliExplorerPage } from "./pages/KundaliExplorerPage";
import { BirthChartPage } from "./pages/BirthChartPage";
import { EbookWizardPage } from "./pages/EbookWizardPage";
import { AllEbooksPage, EbookTemplatesPage } from "./pages/EbooksLibraryPage";
import { PlatformModulesPage } from "./pages/PlatformModulesPage";
import { PublicStorePage } from "./pages/PublicStorePage";

function ProtectedRoutes({ children }: { children?: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div style={{ padding: "3rem", textAlign: "center", color: "var(--text)" }}>
        Verifying authenticated staff session with backend...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return children ? <>{children}</> : <Layout />;
}

function PublicLoginGuard() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (user) return <Navigate to="/" replace />;
  return <LoginPage />;
}

function RequireAstrologer({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  if (!user || (user.role !== "astrologer" && user.role !== "super_admin")) {
    return <Navigate to="/" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<PublicLoginGuard />} />
            <Route path="/store" element={<PublicStorePage />} />
            <Route path="/" element={<Navigate to="/kundali/generate" replace />} />
            <Route path="/kundali/generate" element={<ProtectedRoutes><BirthChartPage /></ProtectedRoutes>} />
            <Route element={<ProtectedRoutes />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/customers" element={<CustomersPage />} />
              <Route path="/customers/:customerId" element={<CustomerDetailPage />} />
              <Route path="/cases" element={<CasesPage />} />
              <Route path="/cases/:caseId" element={<CaseWorkbenchPage />} />
              <Route path="/calls" element={<CallsPage />} />

              <Route path="/kundali/analysis" element={<RequireAstrologer><KundaliExplorerPage mode="analysis" /></RequireAstrologer>} />
              <Route path="/kundali/planets" element={<RequireAstrologer><KundaliExplorerPage mode="planets" /></RequireAstrologer>} />
              <Route path="/kundali/dasha" element={<RequireAstrologer><KundaliExplorerPage mode="dasha" /></RequireAstrologer>} />
              <Route path="/kundali/gochar" element={<RequireAstrologer><KundaliExplorerPage mode="gochar" /></RequireAstrologer>} />
              <Route path="/life-analysis" element={<RequireAstrologer><KundaliExplorerPage mode="life" /></RequireAstrologer>} />
              <Route path="/calculators" element={<RequireAstrologer><CalculatorsPage /></RequireAstrologer>} />

              <Route path="/ebooks/generate" element={<RequireAstrologer><EbookWizardPage /></RequireAstrologer>} />
              <Route path="/ebooks" element={<AllEbooksPage />} />
              <Route path="/ebooks/templates" element={<RequireAstrologer><EbookTemplatesPage /></RequireAstrologer>} />

              <Route path="/packages" element={<RequireAstrologer><PlatformModulesPage moduleKey="packages" /></RequireAstrologer>} />
              <Route path="/orders" element={<PlatformModulesPage moduleKey="orders" />} />
              <Route path="/payments" element={<PlatformModulesPage moduleKey="payments" />} />
              <Route path="/invoices" element={<PlatformModulesPage moduleKey="invoices" />} />
              <Route path="/delivery/whatsapp" element={<PlatformModulesPage moduleKey="whatsapp" />} />
              <Route path="/delivery/email" element={<PlatformModulesPage moduleKey="email" />} />
              <Route path="/analytics" element={<RequireAstrologer><PlatformModulesPage moduleKey="analytics" /></RequireAstrologer>} />
              <Route path="/users" element={<RequireAstrologer><PlatformModulesPage moduleKey="users" /></RequireAstrologer>} />
              <Route path="/settings" element={<RequireAstrologer><PlatformModulesPage moduleKey="settings" /></RequireAstrologer>} />
              <Route path="/system" element={<RequireAstrologer><SystemHealthPage /></RequireAstrologer>} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { AuthProvider } from './hooks/useAuth'
import { ToastProvider } from './hooks/useToast'
import { AppLayout } from './layouts/AppLayout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { LoginPage } from './pages/LoginPage'
import { DashboardPage } from './pages/DashboardPage'
import { StaffListPage } from './pages/StaffListPage'
import { StaffDetailPage } from './pages/StaffDetailPage'
import { DutyLocationsPage } from './pages/DutyLocationsPage'
import { ShiftsPage } from './pages/ShiftsPage'
import { RostersListPage } from './pages/RostersListPage'
import { RosterEditorPage } from './pages/RosterEditorPage'
import { LeavePage } from './pages/LeavePage'
import { OutstationPage } from './pages/OutstationPage'
import { ImportDutyChartPage } from './pages/ImportDutyChartPage'
import { ReportsPage } from './pages/ReportsPage'
import { UsersPage } from './pages/UsersPage'
import { AuditLogsPage } from './pages/AuditLogsPage'
import { SettingsPage } from './pages/SettingsPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 15_000,
      refetchOnWindowFocus: false,
    },
  },
})

function ProtectedPage({
  permission,
  children,
}: {
  permission?: string
  children: React.ReactNode
}) {
  return (
    <ProtectedRoute>
      <AppLayout>
        <ProtectedRoute permission={permission}>{children}</ProtectedRoute>
      </AppLayout>
    </ProtectedRoute>
  )
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/"
                element={
                  <ProtectedPage permission="dashboard:view">
                    <DashboardPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/staff"
                element={
                  <ProtectedPage permission="staff:view">
                    <StaffListPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/staff/:staffId"
                element={
                  <ProtectedPage permission="staff:view">
                    <StaffDetailPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/rosters"
                element={
                  <ProtectedPage permission="rosters:view">
                    <RostersListPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/rosters/:rosterId"
                element={
                  <ProtectedPage permission="rosters:view">
                    <RosterEditorPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/locations"
                element={
                  <ProtectedPage permission="locations:view">
                    <DutyLocationsPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/shifts"
                element={
                  <ProtectedPage permission="shifts:view">
                    <ShiftsPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/leave"
                element={
                  <ProtectedPage permission="leave:view">
                    <LeavePage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/outstation"
                element={
                  <ProtectedPage permission="outstation:view">
                    <OutstationPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/imports"
                element={
                  <ProtectedPage permission="imports:view">
                    <ImportDutyChartPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/reports"
                element={
                  <ProtectedPage permission="reports:view">
                    <ReportsPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/users"
                element={
                  <ProtectedPage permission="users:manage">
                    <UsersPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/audit"
                element={
                  <ProtectedPage permission="audit:view">
                    <AuditLogsPage />
                  </ProtectedPage>
                }
              />
              <Route
                path="/settings"
                element={
                  <ProtectedPage>
                    <SettingsPage />
                  </ProtectedPage>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  )
}

export default App

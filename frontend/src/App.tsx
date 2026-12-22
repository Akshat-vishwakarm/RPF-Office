import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { DeskLayout } from './layouts/DeskLayout';
import { AdminPage } from './pages/AdminPage';
import { DailySheetsPage } from './pages/DailySheetsPage';
import { LoginPage } from './pages/LoginPage';
import { PastSheetsPage } from './pages/PastSheetsPage';
import { SheetEditorPage } from './pages/SheetEditorPage';

function AppRoutes() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-100 text-sm text-slate-600">
        Loading RPF Desk...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <DeskLayout>
      <Routes>
        <Route path="/" element={<DailySheetsPage />} />
        <Route path="/sheets/:sheetId" element={<SheetEditorPage />} />
        <Route path="/past" element={<PastSheetsPage />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </DeskLayout>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

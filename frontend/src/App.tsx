import { CloudUpload, LogOut } from "lucide-react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { AuthProvider, useAuth } from "./features/auth/AuthContext";
import { LoginForm } from "./features/auth/LoginForm";
import { FolderBrowser } from "./features/browser/FolderBrowser";
import { SearchBar } from "./features/search/SearchBar";
import { SharedView } from "./features/share/SharedView";

function Shell() {
  const { user, loading, logout } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-slate-200 border-t-brand-500" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/80 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-5xl items-center gap-4 px-4">
          <div className="flex shrink-0 items-center gap-2 font-semibold text-slate-900">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-white">
              <CloudUpload size={16} />
            </div>
            CloudDrive
          </div>

          {user && (
            <>
              <div className="flex-1">
                <SearchBar />
              </div>
              <div className="flex shrink-0 items-center gap-3">
                <span className="hidden text-sm text-slate-500 sm:inline">{user.email}</span>
                <button
                  onClick={logout}
                  className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                >
                  <LogOut size={15} /> Log out
                </button>
              </div>
            </>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-6">{user ? <FolderBrowser /> : <LoginForm />}</main>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/share/:token" element={<SharedView />} />
        <Route
          path="*"
          element={
            <AuthProvider>
              <Shell />
            </AuthProvider>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}

export default App;

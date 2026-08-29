import { BrowserRouter, Route, Routes } from "react-router-dom";

import { AuthProvider, useAuth } from "./features/auth/AuthContext";
import { LoginForm } from "./features/auth/LoginForm";
import { FolderBrowser } from "./features/browser/FolderBrowser";
import { SearchBar } from "./features/search/SearchBar";
import { SharedView } from "./features/share/SharedView";

function Shell() {
  const { user, loading, logout } = useAuth();

  if (loading) return <p>Loading...</p>;

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h1>CloudDrive</h1>
        {user && (
          <div>
            <span>{user.email}</span> <button onClick={logout}>Log out</button>
          </div>
        )}
      </header>
      {user ? (
        <>
          <SearchBar />
          <FolderBrowser />
        </>
      ) : (
        <LoginForm />
      )}
    </main>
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

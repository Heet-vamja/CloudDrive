import { AuthProvider, useAuth } from "./features/auth/AuthContext";
import { LoginForm } from "./features/auth/LoginForm";
import { FolderBrowser } from "./features/browser/FolderBrowser";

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
      {user ? <FolderBrowser /> : <LoginForm />}
    </main>
  );
}

function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}

export default App;

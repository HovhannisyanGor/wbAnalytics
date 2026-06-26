import { Link, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export function Layout() {
  const { logout } = useAuth();
  return (
    <div className="min-h-full">
      <header className="bg-white border-b border-slate-200">
        <div className="mx-auto max-w-6xl px-4 h-14 flex items-center justify-between">
          <Link to="/" className="font-semibold text-lg">
            <span className="text-wb-purple">WB</span> Analytics
          </Link>
          <button
            onClick={logout}
            className="text-sm text-slate-600 hover:text-slate-900"
          >
            Выйти
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
}

// src/components/Layout.jsx
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
 
export function Layout({ children }) {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
 
  const navLinks = [
    { to: "/", label: "Pipeline" },
    { to: "/nueva-cotizacion", label: "+ Nueva cotización" },
  ];
 
  return (
    <div className="min-h-screen flex flex-col">
      {/* Navbar */}
      <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 h-14 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <span className="font-bold text-brand-600 text-lg tracking-tight">
              CotizaRápido
            </span>
            <nav className="flex gap-1">
              {navLinks.map(({ to, label }) => (
                <Link
                  key={to}
                  to={to}
                  className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                    pathname === to
                      ? "bg-brand-50 text-brand-700"
                      : "text-gray-600 hover:text-gray-900 hover:bg-gray-100"
                  }`}
                >
                  {label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-sm text-gray-500">
              {user?.username}
            </span>
            <button onClick={logout} className="btn-secondary text-sm py-1.5 px-3">
              Salir
            </button>
          </div>
        </div>
      </header>
 
      {/* Contenido */}
      <main className="flex-1 max-w-6xl mx-auto w-full px-4 py-8">
        {children}
      </main>
    </div>
  );
}
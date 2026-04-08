// src/App.jsx
import { Routes, Route } from "react-router-dom";
import { AuthProvider } from "./hooks/useAuth";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { Layout } from "./components/Layout";
import { Login } from "./pages/Login";
import { Pipeline } from "./pages/Pipeline";
import { NuevaCotizacion } from "./pages/NuevaCotizacion";
import { CotizacionPublica } from "./pages/CotizacionPublica";

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        {/* Ruta pública — portal del cliente */}
        <Route path="/cotizacion/publica/:token" element={<CotizacionPublica />} />

        {/* Login */}
        <Route path="/login" element={<Login />} />

        {/* Rutas protegidas */}
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Layout>
                <Pipeline />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/nueva-cotizacion"
          element={
            <ProtectedRoute>
              <Layout>
                <NuevaCotizacion />
              </Layout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/cotizacion/:id"
          element={
            <ProtectedRoute>
              <Layout>
                {/* Detalle completo — Sprint 5 si queremos expandirlo */}
                <Pipeline />
              </Layout>
            </ProtectedRoute>
          }
        />
      </Routes>
    </AuthProvider>
  );
}
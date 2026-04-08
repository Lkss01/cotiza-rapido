// src/pages/Pipeline.jsx
import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { cotizacionesApi } from "../api/client";

const ESTADO_CONFIG = {
  borrador:   { label: "Borrador",    color: "bg-gray-100 text-gray-700" },
  enviada:    { label: "Enviada",     color: "bg-blue-100 text-blue-700" },
  vista:      { label: "Vista",       color: "bg-yellow-100 text-yellow-700" },
  negociando: { label: "Negociando",  color: "bg-orange-100 text-orange-700" },
  aceptada:   { label: "Aceptada",    color: "bg-green-100 text-green-700" },
  rechazada:  { label: "Rechazada",   color: "bg-red-100 text-red-700" },
  vencida:    { label: "Vencida",     color: "bg-gray-200 text-gray-500" },
};

function EstadoBadge({ estado }) {
  const cfg = ESTADO_CONFIG[estado] || { label: estado, color: "bg-gray-100 text-gray-600" };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${cfg.color}`}>
      {cfg.label}
    </span>
  );
}

function AccionesRapidas({ cotizacion, onAction }) {
  const acciones = [];
  if (cotizacion.estado === "borrador")
    acciones.push({ label: "Enviar", action: "enviar", style: "btn-primary text-sm py-1 px-3" });
  if (["enviada", "vista", "negociando"].includes(cotizacion.estado)) {
    acciones.push({ label: "Aceptar", action: "aceptar", style: "btn-primary text-sm py-1 px-3" });
    acciones.push({ label: "Rechazar", action: "rechazar", style: "btn-secondary text-sm py-1 px-3" });
  }
  return (
    <div className="flex gap-2">
      {acciones.map(({ label, action, style }) => (
        <button key={action} className={style} onClick={() => onAction(cotizacion.id, action)}>
          {label}
        </button>
      ))}
    </div>
  );
}

export function Pipeline() {
  const [filtroEstado, setFiltroEstado] = useState("");
  const queryClient = useQueryClient();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["cotizaciones", filtroEstado],
    queryFn: () => cotizacionesApi.list(filtroEstado ? { estado: filtroEstado } : {}),
    select: (res) => res.data.results ?? res.data,
  });

  const accionMutation = useMutation({
    mutationFn: ({ id, accion }) => cotizacionesApi[accion](id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["cotizaciones"] }),
  });

  const handleAction = (id, accion) => accionMutation.mutate({ id, accion });

  return (
    <div>
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Pipeline</h1>
          <p className="text-gray-500 text-sm mt-1">Tus cotizaciones activas</p>
        </div>
        <Link to="/nueva-cotizacion" className="btn-primary">
          + Nueva cotización
        </Link>
      </div>

      {/* Filtros */}
      <div className="flex gap-2 mb-6 flex-wrap">
        {[["", "Todas"], ...Object.entries(ESTADO_CONFIG).map(([k, v]) => [k, v.label])].map(
          ([val, label]) => (
            <button
              key={val}
              onClick={() => setFiltroEstado(val)}
              className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors border ${
                filtroEstado === val
                  ? "bg-brand-600 text-white border-brand-600"
                  : "bg-white text-gray-600 border-gray-300 hover:border-gray-400"
              }`}
            >
              {label}
            </button>
          )
        )}
      </div>

      {/* Tabla */}
      {isLoading ? (
        <div className="card p-12 text-center text-gray-400">Cargando...</div>
      ) : isError ? (
        <div className="card p-12 text-center text-red-500">Error al cargar las cotizaciones.</div>
      ) : data?.length === 0 ? (
        <div className="card p-12 text-center">
          <p className="text-gray-500 mb-4">No hay cotizaciones todavía.</p>
          <Link to="/nueva-cotizacion" className="btn-primary inline-block">
            Crear la primera
          </Link>
        </div>
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 border-b border-gray-200">
              <tr>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Cliente</th>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Precio</th>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Estado</th>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Vista por cliente</th>
                <th className="text-left px-4 py-3 font-medium text-gray-600">Creada</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {data?.map((cot) => (
                <tr key={cot.id} className="hover:bg-gray-50 transition-colors">
                  <td className="px-4 py-3 font-medium">
                    <Link
                      to={`/cotizacion/${cot.id}`}
                      className="hover:text-brand-600 transition-colors"
                    >
                      {cot.nombre_cliente_snapshot || "—"}
                    </Link>
                  </td>
                  <td className="px-4 py-3 font-mono">
                    ${Number(cot.precio_a_mostrar).toLocaleString("es-AR")}
                  </td>
                  <td className="px-4 py-3">
                    <EstadoBadge estado={cot.estado} />
                  </td>
                  <td className="px-4 py-3 text-gray-500">
                    {cot.ultima_vista_cliente
                      ? new Date(cot.ultima_vista_cliente).toLocaleDateString("es-AR")
                      : "—"}
                  </td>
                  <td className="px-4 py-3 text-gray-500">
                    {new Date(cot.creada_en).toLocaleDateString("es-AR")}
                  </td>
                  <td className="px-4 py-3">
                    <AccionesRapidas cotizacion={cot} onAction={handleAction} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
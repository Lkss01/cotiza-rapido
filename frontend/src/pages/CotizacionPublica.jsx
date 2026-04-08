// src/pages/CotizacionPublica.jsx
import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery, useMutation } from "@tanstack/react-query";
import { publicApi } from "../api/client";

export function CotizacionPublica() {
  const { token } = useParams();
  const [showContraOferta, setShowContraOferta] = useState(false);
  const [precioOferta, setPrecioOferta] = useState("");
  const [mensajeOferta, setMensajeOferta] = useState("");
  const [enviada, setEnviada] = useState(false);

  const { data: cotizacion, isLoading, isError } = useQuery({
    queryKey: ["cotizacion-publica", token],
    queryFn: () => publicApi.getCotizacion(token),
    select: (res) => res.data,
    retry: false,
  });

  const contraOfertaMutation = useMutation({
    mutationFn: (data) => publicApi.enviarContraOferta(token, data),
    onSuccess: () => setEnviada(true),
  });

  const handleContraOferta = (e) => {
    e.preventDefault();
    contraOfertaMutation.mutate({
      valores_propuestos: cotizacion.valores_ingresados,
      precio_propuesto: Number(precioOferta),
      mensaje_cliente: mensajeOferta,
    });
  };

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <p className="text-gray-400">Cargando cotización...</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <p className="text-2xl font-bold text-gray-700 mb-2">Cotización no encontrada</p>
          <p className="text-gray-500">El enlace puede haber expirado o ser incorrecto.</p>
        </div>
      </div>
    );
  }

  const snapshot = cotizacion.plantilla_snapshot || {};
  const variables = snapshot.variables_config || [];

  return (
    <div className="min-h-screen bg-gray-50 py-12 px-4">
      <div className="max-w-2xl mx-auto space-y-6">

        {/* Header */}
        <div className="text-center mb-8">
          <p className="text-brand-600 font-semibold text-sm uppercase tracking-wide mb-1">
            Cotización
          </p>
          <h1 className="text-3xl font-bold text-gray-900">
            {snapshot.nombre || "Propuesta de servicio"}
          </h1>
          <p className="text-gray-500 mt-1">Para: {cotizacion.nombre_cliente_snapshot}</p>
        </div>

        {/* Detalle del servicio */}
        <div className="card p-6">
          <h2 className="font-semibold text-gray-900 mb-4">Detalle del servicio</h2>
          <dl className="space-y-3">
            {variables.map((v) => {
              const valor = cotizacion.valores_ingresados?.[v.id];
              return (
                <div key={v.id} className="flex justify-between text-sm">
                  <dt className="text-gray-500">{v.label}</dt>
                  <dd className="font-medium text-gray-900">
                    {typeof valor === "boolean"
                      ? valor ? "Sí" : "No"
                      : String(valor ?? "—")}
                  </dd>
                </div>
              );
            })}
          </dl>
        </div>

        {/* Precio */}
        <div className="card p-6 bg-brand-50 border-brand-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-brand-600 font-medium">Precio total</p>
              <p className="text-4xl font-bold text-gray-900 mt-1">
                ${Number(cotizacion.precio_a_mostrar).toLocaleString("es-AR")}
              </p>
              {cotizacion.vence_en && (
                <p className="text-xs text-gray-500 mt-2">
                  Válido hasta: {new Date(cotizacion.vence_en).toLocaleDateString("es-AR")}
                </p>
              )}
            </div>
            <div className="text-right">
              {cotizacion.estado === "aceptada" ? (
                <span className="inline-flex items-center gap-1.5 bg-green-100 text-green-700 px-4 py-2 rounded-full font-medium">
                  ✓ Aceptada
                </span>
              ) : cotizacion.estado === "rechazada" ? (
                <span className="bg-red-100 text-red-700 px-4 py-2 rounded-full font-medium">
                  Rechazada
                </span>
              ) : (
                <span className="bg-yellow-100 text-yellow-700 px-4 py-2 rounded-full font-medium capitalize">
                  {cotizacion.estado_display}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Acciones — solo si está en estado negociable */}
        {["enviada", "vista", "negociando"].includes(cotizacion.estado) && !enviada && (
          <div className="card p-6">
            {!showContraOferta ? (
              <div className="flex gap-3">
                <button className="btn-primary flex-1" disabled>
                  Aceptar (próximamente)
                </button>
                <button
                  className="btn-secondary flex-1"
                  onClick={() => setShowContraOferta(true)}
                >
                  Proponer otro precio
                </button>
              </div>
            ) : (
              <form onSubmit={handleContraOferta} className="space-y-4">
                <h3 className="font-semibold text-gray-900">Tu propuesta</h3>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">
                    Precio que ofrecés
                  </label>
                  <input
                    className="input"
                    type="number"
                    placeholder="Ej: 3500"
                    value={precioOferta}
                    onChange={(e) => setPrecioOferta(e.target.value)}
                    required
                    min={1}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1.5">
                    Mensaje (opcional)
                  </label>
                  <textarea
                    className="input resize-none"
                    rows={3}
                    placeholder="¿Alguna aclaración sobre tu propuesta?"
                    value={mensajeOferta}
                    onChange={(e) => setMensajeOferta(e.target.value)}
                  />
                </div>
                <div className="flex gap-3">
                  <button
                    type="submit"
                    className="btn-primary flex-1"
                    disabled={contraOfertaMutation.isPending}
                  >
                    {contraOfertaMutation.isPending ? "Enviando..." : "Enviar propuesta"}
                  </button>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setShowContraOferta(false)}
                  >
                    Cancelar
                  </button>
                </div>
              </form>
            )}
          </div>
        )}

        {/* Confirmación de contra-oferta enviada */}
        {enviada && (
          <div className="card p-6 bg-green-50 border-green-200 text-center">
            <p className="text-green-700 font-semibold text-lg">¡Propuesta enviada!</p>
            <p className="text-green-600 text-sm mt-1">
              Tu vendedor la va a revisar y te contactará pronto.
            </p>
          </div>
        )}

        <p className="text-center text-xs text-gray-400 pb-4">
          Cotización generada con CotizaRápido
        </p>
      </div>
    </div>
  );
}
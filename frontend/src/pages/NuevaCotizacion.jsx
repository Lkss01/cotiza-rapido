// src/pages/NuevaCotizacion.jsx
import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useMutation } from "@tanstack/react-query";
import { plantillasApi, cotizacionesApi } from "../api/client";

// Renderiza un campo según su tipo definido en variables_config
function CampoVariable({ variable, value, onChange }) {
  const { id, tipo, label, requerido, opciones, min, max } = variable;

  if (tipo === "seleccion") {
    return (
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1.5">
          {label} {requerido && <span className="text-red-500">*</span>}
        </label>
        <div className="flex gap-2 flex-wrap">
          {opciones.map((opcion) => (
            <button
              key={opcion}
              type="button"
              onClick={() => onChange(id, opcion)}
              className={`px-4 py-2 rounded-lg text-sm font-medium border transition-all ${
                value === opcion
                  ? "bg-brand-600 text-white border-brand-600 shadow-sm"
                  : "bg-white text-gray-700 border-gray-300 hover:border-brand-400"
              }`}
            >
              {opcion}
            </button>
          ))}
        </div>
      </div>
    );
  }

  if (tipo === "booleano") {
    return (
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => onChange(id, !value)}
          className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
            value ? "bg-brand-600" : "bg-gray-200"
          }`}
        >
          <span
            className={`inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform ${
              value ? "translate-x-6" : "translate-x-1"
            }`}
          />
        </button>
        <label className="text-sm font-medium text-gray-700">{label}</label>
      </div>
    );
  }

  // tipo === "numero" (default)
  return (
    <div>
      <label className="block text-sm font-medium text-gray-700 mb-1.5">
        {label} {requerido && <span className="text-red-500">*</span>}
      </label>
      <input
        type="number"
        className="input max-w-xs"
        value={value ?? ""}
        min={min}
        max={max}
        onChange={(e) => onChange(id, e.target.value === "" ? "" : Number(e.target.value))}
      />
      {(min != null || max != null) && (
        <p className="text-xs text-gray-400 mt-1">
          {min != null && `Mínimo: ${min}`}
          {min != null && max != null && " · "}
          {max != null && `Máximo: ${max}`}
        </p>
      )}
    </div>
  );
}

export function NuevaCotizacion() {
  const navigate = useNavigate();

  // Paso 1: selección de plantilla
  const [plantillaId, setPlantillaId] = useState(null);
  // Paso 2: valores del formulario dinámico
  const [valores, setValores] = useState({});
  // Datos del cliente
  const [nombreCliente, setNombreCliente] = useState("");
  const [emailCliente, setEmailCliente] = useState("");
  // Preview de precio
  const [precioPreview, setPrecioPreview] = useState(null);
  const [precioLoading, setPrecioLoading] = useState(false);
  const [errorPreview, setErrorPreview] = useState("");

  const { data: plantillasRes } = useQuery({
    queryKey: ["plantillas"],
    queryFn: plantillasApi.list,
    select: (res) => res.data.results ?? res.data,
  });

  const { data: plantillaDetalle } = useQuery({
    queryKey: ["plantilla", plantillaId],
    queryFn: () => plantillasApi.detail(plantillaId),
    select: (res) => res.data.results ?? res.data,
    enabled: !!plantillaId,
  });

  // Inicializar valores con los defaults de la plantilla seleccionada
  useEffect(() => {
    if (!plantillaDetalle) return;
    const defaults = {};
    plantillaDetalle.variables_config.forEach((v) => {
      defaults[v.id] = v.valor_default ?? (v.tipo === "booleano" ? false : "");
    });
    setValores(defaults);
    setPrecioPreview(null);
  }, [plantillaDetalle]);

  const handleCampoChange = useCallback((id, value) => {
    setValores((prev) => ({ ...prev, [id]: value }));
    setPrecioPreview(null); // Reset preview al cambiar valores
  }, []);

  // Preview de precio con debounce manual
  const calcularPreview = async () => {
    if (!plantillaId) return;
    setPrecioLoading(true);
    setErrorPreview("");
    try {
      const res = await plantillasApi.preview(plantillaId, valores);
      setPrecioPreview(res.data.precio_calculado);
    } catch (err) {
      setErrorPreview(err.response?.data?.error || "Error al calcular el precio.");
      setPrecioPreview(null);
    } finally {
      setPrecioLoading(false);
    }
  };

  const crearMutation = useMutation({
    mutationFn: cotizacionesApi.create,
    onSuccess: (res) => navigate(`/cotizacion/${res.data.id}`),
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    crearMutation.mutate({
      plantilla: plantillaId,
      nombre_cliente_snapshot: nombreCliente,
      email_cliente_snapshot: emailCliente,
      valores_ingresados: valores,
    });
  };

  const puedeEnviar =
    plantillaDetalle &&
    nombreCliente.trim() !== "" &&
    !crearMutation.isPending;

  return (
    <div className="max-w-2xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Nueva cotización</h1>
        <p className="text-gray-500 text-sm mt-1">Completá los datos en 2 minutos</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">

        {/* Paso 1: Selección de plantilla */}
        <div className="card p-6">
          <h2 className="font-semibold text-gray-900 mb-4">1. Tipo de servicio</h2>
          {!plantillasRes ? (
            <p className="text-gray-400 text-sm">Cargando plantillas...</p>
          ) : (
            <div className="grid grid-cols-1 gap-2">
              {plantillasRes.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setPlantillaId(p.id)}
                  className={`text-left p-4 rounded-lg border-2 transition-all ${
                    plantillaId === p.id
                      ? "border-brand-500 bg-brand-50"
                      : "border-gray-200 hover:border-gray-300"
                  }`}
                >
                  <p className="font-medium text-gray-900">{p.nombre}</p>
                  {p.descripcion && (
                    <p className="text-sm text-gray-500 mt-0.5">{p.descripcion}</p>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Paso 2: Datos del cliente */}
        {plantillaDetalle && (
          <div className="card p-6">
            <h2 className="font-semibold text-gray-900 mb-4">2. Datos del cliente</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">
                  Empresa <span className="text-red-500">*</span>
                </label>
                <input
                  className="input"
                  type="text"
                  placeholder="Ej: Frigorífico del Sur S.A."
                  value={nombreCliente}
                  onChange={(e) => setNombreCliente(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1.5">
                  Email (opcional)
                </label>
                <input
                  className="input"
                  type="email"
                  placeholder="contacto@empresa.com"
                  value={emailCliente}
                  onChange={(e) => setEmailCliente(e.target.value)}
                />
              </div>
            </div>
          </div>
        )}

        {/* Paso 3: Variables dinámicas */}
        {plantillaDetalle && (
          <div className="card p-6">
            <h2 className="font-semibold text-gray-900 mb-5">3. Detalle del servicio</h2>
            <div className="space-y-6">
              {plantillaDetalle.variables_config.map((variable) => (
                <CampoVariable
                  key={variable.id}
                  variable={variable}
                  value={valores[variable.id]}
                  onChange={handleCampoChange}
                />
              ))}
            </div>

            {/* Preview de precio */}
            <div className="mt-6 pt-6 border-t border-gray-100">
              <div className="flex items-center justify-between">
                <div>
                  {precioPreview ? (
                    <div>
                      <p className="text-sm text-gray-500">Precio estimado</p>
                      <p className="text-3xl font-bold text-gray-900">
                        ${Number(precioPreview).toLocaleString("es-AR")}
                      </p>
                    </div>
                  ) : (
                    <p className="text-sm text-gray-400">
                      {errorPreview || "Calculá el precio antes de guardar"}
                    </p>
                  )}
                  {errorPreview && (
                    <p className="text-red-500 text-sm mt-1">{errorPreview}</p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={calcularPreview}
                  disabled={precioLoading}
                  className="btn-secondary"
                >
                  {precioLoading ? "Calculando..." : "Calcular precio"}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Botón submit */}
        {plantillaDetalle && (
          <button
            type="submit"
            disabled={!puedeEnviar}
            className="btn-primary w-full py-3 text-base"
          >
            {crearMutation.isPending ? "Guardando..." : "Guardar cotización →"}
          </button>
        )}

        {crearMutation.isError && (
          <p className="text-red-500 text-sm text-center">
            Error al guardar. Verificá los datos.
          </p>
        )}
      </form>
    </div>
  );
}
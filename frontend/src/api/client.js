/**
 * src/api/client.js
 *
 * Instancia de Axios configurada con:
 * - Base URL apuntando al backend Django
 * - Interceptor de request: inyecta el JWT en cada llamada
 * - Interceptor de response: si recibe 401, intenta refresh y reintenta
 *
 * Los tokens se guardan en localStorage por simplicidad en el MVP.
 * En producción considerar httpOnly cookies.
 */
import axios from "axios";

const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const apiClient = axios.create({
  baseURL: `${BASE_URL}/api`,
  headers: { "Content-Type": "application/json" },
});

// --- Interceptor de REQUEST: agrega el token a cada llamada ---
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// --- Interceptor de RESPONSE: maneja expiración del token ---
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) prom.reject(error);
    else prom.resolve(token);
  });
  failedQueue = [];
};

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        // Si ya estamos refrescando, encolar la request fallida
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return apiClient(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      const refreshToken = localStorage.getItem("refresh_token");
      if (!refreshToken) {
        // Sin refresh token: redirigir al login
        localStorage.clear();
        window.location.href = "/login";
        return Promise.reject(error);
      }

      try {
        const { data } = await axios.post(`${BASE_URL}/api/auth/token/refresh/`, {
          refresh: refreshToken,
        });
        localStorage.setItem("access_token", data.access);
        processQueue(null, data.access);
        originalRequest.headers.Authorization = `Bearer ${data.access}`;
        return apiClient(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        localStorage.clear();
        window.location.href = "/login";
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export default apiClient;

// --- Helpers de auth ---
export const authApi = {
  login: (username, password) =>
    axios.post(`${BASE_URL}/api/auth/token/`, { username, password }),
};

// --- Endpoints de la API ---
export const plantillasApi = {
  list: ()        => apiClient.get("/plantillas/"),
  detail: (id)    => apiClient.get(`/plantillas/${id}/`),
  preview: (id, valores) =>
    apiClient.post(`/plantillas/${id}/preview/`, { valores_ingresados: valores }),
};

export const cotizacionesApi = {
  list: (params)  => apiClient.get("/cotizaciones/", { params }),
  detail: (id)    => apiClient.get(`/cotizaciones/${id}/`),
  create: (data)  => apiClient.post("/cotizaciones/", data),
  enviar: (id)    => apiClient.post(`/cotizaciones/${id}/enviar/`),
  aceptar: (id)   => apiClient.post(`/cotizaciones/${id}/aceptar/`),
  rechazar: (id)  => apiClient.post(`/cotizaciones/${id}/rechazar/`),
};

export const clientesApi = {
  list: (search)  => apiClient.get("/clientes/", { params: { search } }),
};

export const publicApi = {
  getCotizacion: (token) =>
    axios.get(`${BASE_URL}/api/public/cotizacion/${token}/`),
  enviarContraOferta: (token, data) =>
    axios.post(`${BASE_URL}/api/public/cotizacion/${token}/contra-oferta/`, data),
};
# CotizaRápido

Sistema SaaS de cotizaciones con plantillas dinámicas, motor de fórmulas configurable y portal público para clientes.

Desarrollado con Django REST Framework + React.

---

## ¿Qué hace?

Permite a empresas crear plantillas de cotización con variables configurables (cantidad, tipo de servicio, zona, etc.) y una fórmula de precio. Los vendedores completan un formulario y el sistema calcula el precio automáticamente. El cliente recibe un link público con su cotización y puede enviar una contra-oferta.

**Funcionalidades principales:**
- Multi-tenant: cada empresa tiene sus propios datos aislados
- Plantillas dinámicas con motor de fórmulas (safe eval con asteval)
- Snapshot inmutable de cotizaciones — el precio nunca cambia aunque se edite la plantilla
- Pipeline de estados: Borrador → Enviada → Vista → Negociando → Aceptada / Rechazada
- Portal público para clientes (sin login) con contra-oferta
- Log de auditoría append-only de todos los eventos
- Roles: Dueño, Vendedor, Contador
- Autenticación JWT + Magic Link para vendedores de campo

---

## Stack

| Capa | Tecnología |
|------|------------|
| Backend | Python 3.12, Django 5.2, Django REST Framework |
| Auth | SimpleJWT, Magic Link |
| Frontend | React 19, Vite, TailwindCSS, React Query |
| Base de datos | PostgreSQL |
| Motor de fórmulas | asteval (safe eval, sin acceso a builtins) |

---

## Arquitectura destacada

### Motor de fórmulas dinámico
Las plantillas definen variables configurables en JSON y una fórmula evaluable. El `formula_engine.py` usa `asteval` para evaluar de forma segura, sin acceso al filesystem ni a módulos de Python.

```python
# Ejemplo de fórmula en una plantilla
"tabla_valores['costo_mo'][turno] * n_guardias * tabla_valores['coef_zona'][zona] * (1 + tabla_valores['margen'])"
```

### Snapshot inmutable
Al crear una cotización, se guarda una copia completa de la plantilla (variables, fórmula, tabla de valores y versión). El precio nunca se recalcula — es la fuente de verdad para auditoría.

### Multi-tenant con aislamiento por empresa
Cada modelo de negocio tiene FK a `Empresa`. El mixin `TenantQuerysetMixin` filtra automáticamente todos los querysets por el tenant del usuario autenticado.

---

## Instalación local

### Requisitos previos
- Python 3.12+
- Node.js 18+
- PostgreSQL 14+

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Editá .env con tus credenciales de base de datos

python manage.py migrate
python manage.py seed_dev_data  # Carga datos de ejemplo
python manage.py runserver
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

La API corre en `http://localhost:8000` y el frontend en `http://localhost:5173`.

---

## Endpoints principales

```
POST   /api/token/                                    → Login (JWT)
GET    /api/clientes/                                 → Lista de clientes
GET    /api/plantillas/                               → Lista de plantillas
POST   /api/plantillas/{id}/preview/                  → Calcular precio sin guardar
POST   /api/cotizaciones/                             → Crear cotización
POST   /api/cotizaciones/{id}/enviar/                 → Enviar al cliente
POST   /api/cotizaciones/{id}/aceptar/                → Marcar como aceptada
POST   /api/cotizaciones/{id}/rechazar/               → Marcar como rechazada
GET    /api/public/cotizacion/{token}/                → Portal público (sin auth)
POST   /api/public/cotizacion/{token}/contra-oferta/  → Contra-oferta del cliente
```

---

## Estructura del proyecto

```
cotiza-rapido/
├── backend/
│   ├── apps/
│   │   ├── empresas/         # Tenant (Empresa), Usuario customizado, roles
│   │   └── cotizaciones/     # Plantillas, Cotizaciones, Motor de fórmulas, Eventos
│   ├── config/
│   │   └── settings/         # base.py / development.py
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── src/
        ├── pages/            # Login, Pipeline, NuevaCotización, Portal público
        ├── components/       # Layout, ProtectedRoute
        ├── hooks/            # useAuth
        └── api/              # Cliente HTTP (axios)
```

---

## Estado del proyecto

MVP en desarrollo activo.

- [x] Modelos y migraciones
- [x] API REST completa (plantillas, cotizaciones, clientes)
- [x] Motor de fórmulas con validación de sintaxis
- [x] Autenticación JWT
- [x] Portal público del cliente
- [x] Contra-ofertas
- [x] Log de auditoría append-only
- [ ] Generación de PDF
- [ ] Notificaciones por email
- [ ] Deploy en producción

---

## Autor

Lucas Astudillo — [lucasastudillo.vercel.app](https://lucasastudillo.vercel.app) | [LinkedIn](https://linkedin.com/in/lucas-ezequiel-astudillo) | [GitHub](https://github.com/Lkss01)
# Cierre Financiero

Sistema de gestión y consulta financiera, permite autenticar usuarios, consultar cuentas y movimientos financieros, calcular saldos por periodos y registrar transacciones mediante una API GraphQL.

## 1. Tecnologías utilizadas

- **Backend:** Python 3.11, FastAPI y Strawberry GraphQL.
- **Base de datos:** MySQL 8.
- **ORM:** SQLAlchemy.
- **Autenticación:** JWT y contraseñas protegidas mediante Argon2.
- **Dashboard:** Streamlit y Plotly.
- **Contenedores:** Docker y Docker Compose.
- **Pruebas:** pytest y SQLite para el entorno de pruebas.

## 2. Estructura del proyecto

```text
cierre-financiero/
├── app/
│   ├── __init__.py
│   ├── auth.py
│   ├── database.py
│   ├── graphql.py
│   ├── main.py
│   ├── models.py
│   └── seed.py
├── dashboard/
│   └── app.py
├── tests/
│   ├── conftest.py
│   └── test_graphql.py
├── .dockerignore
├── .env.example
├── .gitignore
├── compose.yaml
├── Dockerfile
├── README.md
└── requirements.txt
```

## 3. Requisitos previos

Para ejecutar el proyecto se necesita:

- Docker.
- Docker Compose.
- Git, (si se obtiene el proyecto desde un repositorio).

No es necesario instalar Python, MySQL ni Streamlit directamente en el equipo anfitrión, ya que se ejecutan dentro de los contenedores.

## 4. Instalación y configuración

### 4.1 Obtener el proyecto

```bash
git clone https://github.com/IsisMoguel/Cierre_Financiero_IsisMoguel.git
cd cierre-financiero
```

### 4.2 Configurar variables de entorno

Crear el archivo `.env` a partir del ejemplo:

```bash
cp .env.example .env
```

Editar `.env` y configurar un secreto JWT largo, aleatorio y privado.

Las variables principales son:

| Variable | Descripción |
|---|---|
| APP_PORT | Puerto de acceso a la API |
| MYSQL_DATABASE | Nombre de la base de datos |
| MYSQL_USER | Usuario de MySQL |
| MYSQL_PASSWORD | Contraseña del usuario de MySQL |
| MYSQL_ROOT_PASSWORD | Contraseña administrativa de MySQL |
| DATABASE_URL | Cadena de conexión SQLAlchemy |
| JWT_SECRET | Secreto utilizado para firmar tokens |
| JWT_ALGORITHM | Algoritmo de firma JWT |
| JWT_EXPIRE_MINUTES | Duración del token en minutos |

El archivo `.env` contiene credenciales locales y no debe publicarse en el repositorio.

## 5. Ejecución

Desde la carpeta raíz:

```bash
docker compose up --build
```

Para ejecutar los servicios en segundo plano:

```bash
docker compose up --build -d
```

Servicios disponibles:

| Servicio | Dirección |
|---|---|
| API | http://localhost:8000 |
| GraphQL | http://localhost:8000/graphql |
| Dashboard | http://localhost:8501 |
| Documentación API | http://localhost:8000/docs |

Para comprobar el estado de los contenedores:

```bash
docker compose ps
```

Para consultar los registros:

```bash
docker compose logs -f
```

Para detener los servicios:

```bash
docker compose down
```

La base de datos utiliza un volumen persistente. Detener los contenedores no elimina los datos.

## 6. Inicialización de la base de datos

Al iniciar la API se crean las tablas mediante SQLAlchemy y se ejecuta el proceso de inicialización de datos.

El seed se ejecuta únicamente cuando la base de datos está vacía. Si ya existen datos, no vuelve a insertar los registros de demostración.

### Datos iniciales

**Empresas:**
- Empresa A.
- Empresa B.

**Cuentas de Empresa A:**

| Cuenta | Saldo inicial |
|---|---:|
| Banco | $1,000.00 |
| Caja | $100.00 |
| Ahorro | $0.00 |
| Cerrada | $300.00 |

La cuenta Cerrada está inactiva.

**Cuenta de Empresa B:**

| Cuenta | Saldo inicial |
|---|---:|
| Privada | $5,000.00 |

Los movimientos iniciales incluyen ingresos y egresos activos, además de un movimiento inactivo de $9,999.00 que debe excluirse de los cálculos financieros.

## 7. Usuarios de demostración

Todos los usuarios de demostración utilizan la contraseña:

`Demo123!`

| Usuario | Empresa | Rol |
|---|---|---|
| ana@empresa-a.test | Empresa A | Administrador |
| carlos@empresa-a.test | Empresa A | Consulta |
| beatriz@empresa-b.test | Empresa B | Administrador |

### Permisos

**Administrador:**
- `accounts.read`
- `transactions.read`
- `transactions.write`

**Consulta:**
- `accounts.read`
- `transactions.read`

Los permisos se consultan en la base de datos en cada petición protegida.

## 8. API GraphQL

La API permite las siguientes operaciones principales:

### Consultas

- `viewer`: obtiene los datos del usuario autenticado.
- `accounts`: consulta las cuentas disponibles para la empresa del usuario.
- `accountFinancialSeries`: obtiene la información financiera de una cuenta dentro de un periodo.

### Mutaciones

- `login`: autentica al usuario y genera un token JWT.
- `createTransaction`: registra un ingreso o egreso.

Las peticiones protegidas requieren el encabezado:

```http
Authorization: Bearer <TOKEN_JWT>
```

### Seguridad

- Las contraseñas se almacenan mediante hash Argon2.
- Los tokens JWT se firman en el servidor.
- Los permisos se verifican en la base de datos.
- Los usuarios solo pueden consultar cuentas de su empresa.
- Las cuentas inactivas, inexistentes o pertenecientes a otra empresa generan el mensaje `Cuenta no disponible`.
- Las peticiones sin autenticación válida generan `No autorizado`.
- Las operaciones sin permisos suficientes generan `Permiso insuficiente`.

## 9. Cálculos financieros

La serie financiera considera un periodo inclusivo entre la fecha inicial y la fecha final.

- **Saldo inicial:** saldo base más los movimientos activos anteriores al periodo.
- **Ingresos:** suma de ingresos activos dentro del periodo.
- **Egresos:** suma de egresos activos dentro del periodo.
- **Saldo final:** saldo inicial más ingresos menos egresos.

Los días sin movimientos se incluyen con valores en cero. Los movimientos inactivos no participan en los cálculos.

Los importes se manejan con `Decimal` y se representan como texto con dos decimales en las respuestas correspondientes.

## 10. Idempotencia de transacciones

La mutación `createTransaction` recibe una clave de idempotencia (`idempotencyKey`).

- Si se repite la misma clave con los mismos datos, se devuelve la transacción existente.
- Si se reutiliza la clave con datos diferentes, se genera un error que indica que la clave ya fue utilizada con otros datos.
- La clave es única globalmente en la base de datos.
- La búsqueda y la inserción se realizan dentro de una transacción de base de datos.

Esto evita duplicar movimientos cuando una solicitud se reintenta.

## 11. Dashboard

El Dashboard se ejecuta mediante Streamlit y consume los datos de la API GraphQL.

Incluye:

- Inicio de sesión.
- Selector de cuenta.
- Filtros de fecha.
- Métricas de saldo inicial, ingresos, egresos y saldo final.
- Gráfica de ingresos y egresos diarios.
- Gráfica de evolución del saldo.
- Tabla de movimientos financieros diarios.
- Comparación de saldos finales de las cuentas activas de la empresa.

Las gráficas utilizan información obtenida de la API y se actualizan al modificar los filtros.

## 12. Pruebas automatizadas

Para ejecutar las pruebas:

```bash
docker compose exec api pytest -v
```

Las pruebas cubren:

1. Inicio de sesión correcto.
2. Rechazo de consultas sin token.
3. Restricción de escritura para usuarios de solo lectura.
4. Aislamiento entre empresas.
5. Rechazo de cuentas inactivas.
6. Rechazo de cuentas de otra empresa.
7. Serie financiera con días sin movimientos y exclusión de movimientos inactivos.
8. Idempotencia de una transacción repetida.
9. Rechazo de una clave de idempotencia reutilizada con datos diferentes.
10. Actualización correcta del saldo al registrar un egreso.

**Resultado de validación:** 10 pruebas aprobadas.

Las pruebas utilizan una base de datos SQLite independiente para no modificar los datos de demostración de MySQL.

## 13. Diseño conceptual de notificaciones

La notificación visual de color rojo se plantea como un indicador de eventos pendientes o errores que requieren atención.

Una implementación ampliada podría utilizar:

1. **Cola de eventos:** recibe las notificaciones generadas por las operaciones financieras.
2. **Worker:** procesa los eventos de manera independiente de la API.
3. **Persistencia:** registra los eventos para evitar perderlos si el consumidor deja de funcionar.
4. **SSE (Server-Sent Events):** comunica las notificaciones al Dashboard.
5. **Control de duplicados:** utiliza identificadores únicos de eventos para evitar notificaciones repetidas.

Si el consumidor está desconectado, los eventos deben permanecer pendientes para procesarse posteriormente.

Esta arquitectura se documenta como diseño conceptual; no implica que se haya implementado un broker, un worker o un servicio SSE en la versión entregada.

## 14. Uso de inteligencia artificial

Se utilizó ChatGPT como herramienta de apoyo durante el desarrollo para:

- Orientación sobre la estructura del proyecto.
- Asistencia en la implementación de la API GraphQL.
- Revisión de autenticación, permisos y aislamiento entre empresas.
- Apoyo en los cálculos financieros y la idempotencia.
- Elaboración y revisión de pruebas automatizadas.
- Configuración de Docker y Docker Compose.
- Orientación para la construcción del Dashboard y la documentación.

El código generado o sugerido fue integrado y adaptado al proyecto. Se verificó mediante ejecución de los servicios, consultas a la base de datos, pruebas automatizadas y validación visual del Dashboard.

La responsabilidad de comprender, revisar y explicar el código corresponde al desarrollador.

## 15. Consideraciones finales

El proyecto implementa una API financiera con autenticación, autorización, separación de datos por empresa, consultas de series financieras, registro idempotente de transacciones y un Dashboard de visualización.

La ejecución se centraliza mediante Docker Compose y las pruebas automatizadas permiten verificar los principales requisitos funcionales y de seguridad.
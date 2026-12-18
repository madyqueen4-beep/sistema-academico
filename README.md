# Sistema Académico

Aplicación Flask para registrar estudiantes, evaluar notas/asistencia y organizar evidencias fotográficas.

## Funciones

- Conserva las reglas académicas originales: asistencia mínima del 70 %, aprobación desde promedio 7 y recuperación desde promedio 5 hasta menos de 7.
- Guarda estudiantes y evidencias en Supabase cuando se configuran sus variables de entorno.
- Sube imágenes JPG, PNG y WEBP de hasta 5 MB a Supabase Storage.
- Permite visualizar y eliminar las fotografías de la galería.
- Permite proteger el panel con una contraseña de administrador.

## Archivos

```text
sistema-academico/
├── app.py
├── requirements.txt
├── supabase_setup.sql
├── .env.example
├── README.md
└── templates/
    ├── index.html
    └── login.html
```

## Preparar Supabase

1. Crea un proyecto en Supabase.
2. Abre **SQL Editor**, crea una consulta y ejecuta todo el contenido de `supabase_setup.sql`.
3. Abre **Storage**, crea un bucket llamado `evidencias` y configúralo como **Public**. Las imágenes de ese bucket podrán verse mediante sus enlaces públicos; no subas información privada.
4. En los ajustes/API de tu proyecto copia la URL del proyecto y la clave secreta de servidor (`service_role` o equivalente). No uses ni publiques esa clave en HTML o GitHub.
5. En Render, abre el servicio > **Environment** y añade las variables que se indican abajo.

## Variables de entorno para Render

| Key | Value |
|---|---|
| `SECRET_KEY` | Una clave larga y aleatoria para firmar sesiones Flask. |
| `APP_PASSWORD` | Una contraseña que usarás para entrar al panel. |
| `SUPABASE_URL` | URL de tu proyecto Supabase. |
| `SUPABASE_SERVICE_ROLE_KEY` | Clave secreta de servidor de Supabase. No la compartas. |
| `SUPABASE_BUCKET` | `evidencias` |

No escribas estas claves en `app.py`, en `index.html` ni en GitHub. Configúralas únicamente en Environment de Render.

## Configuración de Render

- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
- Root Directory: vacío (si `app.py` está en la raíz del repositorio).

Después de guardar las variables de entorno, Render debe volver a desplegar el servicio.

## Ejecutar localmente

1. Instala dependencias: `pip install -r requirements.txt`.
2. Copia `.env.example` como `.env` y completa las variables con los datos de tu proyecto Supabase.
3. Ejecuta `python app.py` y abre `http://127.0.0.1:5000`.

El modo sin Supabase solo sirve para demostración temporal: la sesión de estudiantes no es persistente y la galería no estará disponible.

## Privacidad

La aplicación se publica en Internet. Activa `APP_PASSWORD` en Render y usa datos ficticios para las pruebas. Las fotos dentro de un bucket público pueden ser vistas por otras personas que tengan o encuentren su URL. No subas documentos personales, cédulas, datos privados, ni fotos de otras personas sin permiso.

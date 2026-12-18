import hmac
import os
import uuid
from functools import lru_cache
from io import BytesIO

from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from PIL import Image, ImageOps, UnidentifiedImageError
from supabase import create_client

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or "CAMBIAR-ESTA-CLAVE-EN-RENDER"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB por imagen
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("RENDER") == "true"

BUCKET_EVIDENCIAS = os.environ.get("SUPABASE_BUCKET", "evidencias")
FORMATOS_IMAGEN = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "WEBP": ("webp", "image/webp"),
}
TAMANO_MAXIMO_IMAGEN = 5 * 1024 * 1024
PIXELES_MAXIMOS = 20_000_000


@lru_cache(maxsize=1)
def obtener_cliente_supabase():
    """Crea el cliente solo cuando existen las variables de entorno."""
    url = os.environ.get("SUPABASE_URL", "").strip()
    clave = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not url or not clave:
        return None
    return create_client(url, clave)


def persistencia_activa():
    return obtener_cliente_supabase() is not None


def evaluar_estudiante(nombre, medio_ciclo, fin_ciclo, asistencia, nota_recuperacion=None):
    """Aplica las reglas del algoritmo académico original."""
    promedio = None
    recuperacion = None

    # La asistencia se revisa primero, como en el algoritmo original.
    if asistencia < 70:
        estado = "Reprueba por faltas"
        aprobado = False
    else:
        promedio = (medio_ciclo + fin_ciclo) / 2

        if promedio >= 7:
            estado = "Aprueba"
            aprobado = True
        elif promedio >= 5:
            if nota_recuperacion is None:
                return {
                    "requiere_recuperacion": True,
                    "nombre": nombre,
                    "medio_ciclo": medio_ciclo,
                    "fin_ciclo": fin_ciclo,
                    "asistencia": asistencia,
                    "promedio": promedio,
                }
            recuperacion = nota_recuperacion
            if nota_recuperacion >= 7:
                estado = "Aprueba (recuperación)"
                aprobado = True
            else:
                estado = "Reprueba (recuperación)"
                aprobado = False
        else:
            estado = "Reprueba por notas"
            aprobado = False

    return {
        "requiere_recuperacion": False,
        "nombre": nombre,
        "medio_ciclo": medio_ciclo,
        "fin_ciclo": fin_ciclo,
        "asistencia": asistencia,
        "promedio": promedio,
        "recuperacion": recuperacion,
        "estado": estado,
        "aprobado": aprobado,
    }


def obtener_estudiantes():
    cliente = obtener_cliente_supabase()
    if cliente:
        respuesta = (
            cliente.table("estudiantes")
            .select("*")
            .order("id", desc=False)
            .execute()
        )
        return respuesta.data or []
    # Modo local de demostración: la sesión no es almacenamiento permanente.
    return session.get("estudiantes", [])


def guardar_estudiante(resultado):
    cliente = obtener_cliente_supabase()
    datos = {
        "nombre": resultado["nombre"],
        "medio_ciclo": resultado["medio_ciclo"],
        "fin_ciclo": resultado["fin_ciclo"],
        "asistencia": resultado["asistencia"],
        "promedio": resultado["promedio"],
        "recuperacion": resultado["recuperacion"],
        "estado": resultado["estado"],
        "aprobado": resultado["aprobado"],
    }
    if cliente:
        cliente.table("estudiantes").insert(datos).execute()
    else:
        estudiantes = session.get("estudiantes", [])
        estudiantes.append(resultado)
        session["estudiantes"] = estudiantes


def limpiar_estudiantes():
    cliente = obtener_cliente_supabase()
    if cliente:
        # La tabla usa un identificador entero autogenerado desde 1.
        cliente.table("estudiantes").delete().gte("id", 1).execute()
    else:
        session.pop("estudiantes", None)


def obtener_evidencias():
    cliente = obtener_cliente_supabase()
    if not cliente:
        return []
    respuesta = (
        cliente.table("evidencias")
        .select("id, titulo, descripcion, image_path, image_url, created_at")
        .order("created_at", desc=True)
        .execute()
    )
    return respuesta.data or []


def preparar_imagen(archivo):
    """Valida y vuelve a codificar la imagen para descartar metadatos extra."""
    contenido = archivo.read()
    if not contenido:
        raise ValueError("El archivo seleccionado está vacío.")
    if len(contenido) > TAMANO_MAXIMO_IMAGEN:
        raise ValueError("La imagen supera el límite de 5 MB.")

    try:
        with Image.open(BytesIO(contenido)) as imagen_prueba:
            formato = imagen_prueba.format
            ancho, alto = imagen_prueba.size
            imagen_prueba.verify()

        if formato not in FORMATOS_IMAGEN:
            raise ValueError("Formato no permitido. Usa JPG, PNG o WEBP.")
        if ancho * alto > PIXELES_MAXIMOS:
            raise ValueError("La imagen tiene una resolución demasiado grande.")

        with Image.open(BytesIO(contenido)) as imagen:
            imagen = ImageOps.exif_transpose(imagen)
            extension, tipo_mime = FORMATOS_IMAGEN[formato]
            if formato == "JPEG":
                imagen = imagen.convert("RGB")
            salida = BytesIO()
            imagen.save(salida, format=formato, optimize=True)
            return salida.getvalue(), extension, tipo_mime
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ValueError("No se pudo leer la imagen. Selecciona un JPG, PNG o WEBP válido.") from error


@app.before_request
def proteger_contrasena_admin():
    """Activa una pantalla de acceso cuando APP_PASSWORD está configurada."""
    if request.endpoint in {"login", "static"}:
        return None
    contrasena = os.environ.get("APP_PASSWORD", "").strip()
    if contrasena and not session.get("admin_autenticado"):
        return redirect(url_for("login"))
    return None


@app.route("/login", methods=["GET", "POST"])
def login():
    contrasena_configurada = os.environ.get("APP_PASSWORD", "").strip()
    if not contrasena_configurada:
        return redirect(url_for("index"))

    if request.method == "POST":
        ingresada = request.form.get("password", "")
        if hmac.compare_digest(ingresada, contrasena_configurada):
            session["admin_autenticado"] = True
            flash("Acceso autorizado.", "success")
            return redirect(url_for("index"))
        flash("La contraseña no es correcta.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Sesión cerrada.", "info")
    return redirect(url_for("login"))


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        accion = request.form.get("accion", "agregar")

        if accion == "limpiar":
            try:
                limpiar_estudiantes()
                session.pop("pendiente", None)
                flash("Se limpiaron los resultados de estudiantes.", "info")
            except Exception:
                app.logger.exception("No se pudieron limpiar los estudiantes")
                flash("No se pudieron limpiar los registros. Revisa la configuración de Supabase.", "error")
            return redirect(url_for("index"))

        nombre = request.form.get("nombre", "").strip()
        if not nombre:
            flash("Ingrese el nombre del estudiante.", "error")
            return redirect(url_for("index"))

        try:
            medio_ciclo = float(request.form.get("medio_ciclo", ""))
            fin_ciclo = float(request.form.get("fin_ciclo", ""))
            asistencia = float(request.form.get("asistencia", ""))
        except (TypeError, ValueError):
            flash("Ingrese valores numéricos válidos en las notas y la asistencia.", "error")
            return redirect(url_for("index"))

        if not (0 <= medio_ciclo <= 10 and 0 <= fin_ciclo <= 10):
            flash("Las notas de medio ciclo y fin de ciclo deben estar entre 0 y 10.", "error")
            return redirect(url_for("index"))
        if not 0 <= asistencia <= 100:
            flash("La asistencia debe estar entre 0 y 100.", "error")
            return redirect(url_for("index"))

        nota_recuperacion_raw = request.form.get("nota_recuperacion", "").strip()
        nota_recuperacion = None
        if nota_recuperacion_raw:
            try:
                nota_recuperacion = float(nota_recuperacion_raw)
            except ValueError:
                flash("La nota de recuperación debe ser un número entre 0 y 10.", "error")
                return redirect(url_for("index"))
            if not 0 <= nota_recuperacion <= 10:
                flash("La nota de recuperación debe estar entre 0 y 10.", "error")
                return redirect(url_for("index"))

        resultado = evaluar_estudiante(
            nombre, medio_ciclo, fin_ciclo, asistencia, nota_recuperacion
        )

        if resultado["requiere_recuperacion"]:
            session["pendiente"] = {
                "nombre": nombre,
                "medio_ciclo": medio_ciclo,
                "fin_ciclo": fin_ciclo,
                "asistencia": asistencia,
                "promedio": resultado["promedio"],
            }
            flash(
                f"{nombre} debe rendir recuperación. Ingrese la nota para completar el registro.",
                "warning",
            )
            return redirect(url_for("index"))

        try:
            guardar_estudiante(resultado)
            session.pop("pendiente", None)
            flash(f"Se agregó el resultado de {nombre}.", "success")
        except Exception:
            app.logger.exception("No se pudo guardar el estudiante")
            flash("No se pudo guardar el estudiante. Comprueba las tablas y las variables de Supabase.", "error")
        return redirect(url_for("index"))

    try:
        estudiantes = obtener_estudiantes()
        error_estudiantes = False
    except Exception:
        app.logger.exception("No se pudieron cargar los estudiantes")
        estudiantes = []
        error_estudiantes = True
        flash("No se pudieron cargar los registros. Revisa la configuración de Supabase.", "error")

    try:
        evidencias = obtener_evidencias()
        error_evidencias = False
    except Exception:
        app.logger.exception("No se pudieron cargar las evidencias")
        evidencias = []
        error_evidencias = True
        flash("No se pudieron cargar las fotografías. Revisa la configuración de Supabase.", "error")

    pendientes = session.get("pendiente")
    aprobados = sum(1 for estudiante in estudiantes if estudiante.get("aprobado"))
    reprobados = len(estudiantes) - aprobados
    return render_template(
        "index.html",
        estudiantes=estudiantes,
        pendientes=pendientes,
        total=len(estudiantes),
        aprobados=aprobados,
        reprobados=reprobados,
        evidencias=evidencias,
        persistente=persistencia_activa(),
        error_estudiantes=error_estudiantes,
        error_evidencias=error_evidencias,
        bucket_configurado=bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY")),
        password_protegida=bool(os.environ.get("APP_PASSWORD", "").strip()),
    )


@app.route("/confirmar-recuperacion", methods=["POST"])
def confirmar_recuperacion():
    pendiente = session.get("pendiente")
    if not pendiente:
        flash("No hay un estudiante pendiente de recuperación.", "error")
        return redirect(url_for("index"))

    try:
        nota_recuperacion = float(request.form.get("nota_recuperacion", ""))
    except (TypeError, ValueError):
        flash("Ingrese una nota de recuperación válida.", "error")
        return redirect(url_for("index"))

    if not 0 <= nota_recuperacion <= 10:
        flash("La nota de recuperación debe estar entre 0 y 10.", "error")
        return redirect(url_for("index"))

    resultado = evaluar_estudiante(
        pendiente["nombre"],
        pendiente["medio_ciclo"],
        pendiente["fin_ciclo"],
        pendiente["asistencia"],
        nota_recuperacion,
    )
    try:
        guardar_estudiante(resultado)
        session.pop("pendiente", None)
        flash(f"Se registró la recuperación de {resultado['nombre']}.", "success")
    except Exception:
        app.logger.exception("No se pudo guardar la recuperación")
        flash("No se pudo guardar el resultado. Comprueba la configuración de Supabase.", "error")
    return redirect(url_for("index"))


@app.route("/subir-evidencia", methods=["POST"])
def subir_evidencia():
    cliente = obtener_cliente_supabase()
    if not cliente:
        flash("Configura Supabase en Render antes de subir fotografías.", "error")
        return redirect(url_for("index"))

    titulo = request.form.get("titulo", "").strip()
    descripcion = request.form.get("descripcion", "").strip()
    archivo = request.files.get("imagen")
    if not titulo:
        flash("Escribe un título para la fotografía.", "error")
        return redirect(url_for("index"))
    if not archivo or not archivo.filename:
        flash("Selecciona una fotografía antes de subirla.", "error")
        return redirect(url_for("index"))

    try:
        contenido, extension, tipo_mime = preparar_imagen(archivo)
        ruta = f"{uuid.uuid4().hex}.{extension}"
        cliente.storage.from_(BUCKET_EVIDENCIAS).upload(
            path=ruta,
            file=contenido,
            file_options={
                "content-type": tipo_mime,
                "cache-control": "3600",
                "upsert": "false",
            },
        )
        url_publica = cliente.storage.from_(BUCKET_EVIDENCIAS).get_public_url(ruta)
        try:
            cliente.table("evidencias").insert(
                {
                    "titulo": titulo[:100],
                    "descripcion": descripcion[:300],
                    "image_path": ruta,
                    "image_url": url_publica,
                }
            ).execute()
        except Exception:
            cliente.storage.from_(BUCKET_EVIDENCIAS).remove([ruta])
            raise
        flash("La fotografía se subió correctamente.", "success")
    except ValueError as error:
        flash(str(error), "error")
    except Exception:
        app.logger.exception("No se pudo subir la fotografía")
        flash("No se pudo subir la fotografía. Verifica que el bucket y las tablas estén creados.", "error")
    return redirect(url_for("index"))


@app.route("/eliminar-evidencia/<evidencia_id>", methods=["POST"])
def eliminar_evidencia(evidencia_id):
    cliente = obtener_cliente_supabase()
    if not cliente:
        flash("Supabase no está configurado.", "error")
        return redirect(url_for("index"))

    try:
        respuesta = (
            cliente.table("evidencias")
            .select("id, image_path")
            .eq("id", evidencia_id)
            .limit(1)
            .execute()
        )
        if not respuesta.data:
            flash("No se encontró la fotografía seleccionada.", "error")
            return redirect(url_for("index"))
        ruta = respuesta.data[0]["image_path"]
        cliente.storage.from_(BUCKET_EVIDENCIAS).remove([ruta])
        cliente.table("evidencias").delete().eq("id", evidencia_id).execute()
        flash("La fotografía se eliminó correctamente.", "success")
    except Exception:
        app.logger.exception("No se pudo eliminar la fotografía")
        flash("No se pudo eliminar la fotografía.", "error")
    return redirect(url_for("index"))


@app.errorhandler(413)
def archivo_demasiado_grande(_error):
    flash("La imagen supera el límite permitido de 5 MB.", "error")
    return redirect(url_for("index"))


@app.route("/health")
def health():
    return {"status": "ok"}, 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

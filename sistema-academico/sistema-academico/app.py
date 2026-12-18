import os
from flask import Flask, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "sistema-academico-local-secret-key")


def evaluar_estudiante(nombre, medio_ciclo, fin_ciclo, asistencia, nota_recuperacion=None):
    """Aplica las mismas reglas del algoritmo académico original."""
    promedio = None
    recuperacion = None

    # La asistencia se revisa primero, como en el algoritmo entregado.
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
    return session.get("estudiantes", [])


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        accion = request.form.get("accion", "agregar")

        if accion == "limpiar":
            session.pop("estudiantes", None)
            session.pop("pendiente", None)
            flash("Se limpiaron los resultados de la sesión.", "info")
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

        estudiantes = obtener_estudiantes()
        estudiantes.append(resultado)
        session["estudiantes"] = estudiantes
        session.pop("pendiente", None)
        flash(f"Se agregó el resultado de {nombre}.", "success")
        return redirect(url_for("index"))

    estudiantes = obtener_estudiantes()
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
    estudiantes = obtener_estudiantes()
    estudiantes.append(resultado)
    session["estudiantes"] = estudiantes
    session.pop("pendiente", None)
    flash(f"Se registró la recuperación de {resultado['nombre']}.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)

# Sistema Académico

Aplicación web desarrollada con Python y Flask para registrar estudiantes y evaluar sus notas y asistencia.

## Reglas de evaluación

- Si la asistencia es menor al 70 %, reprueba por faltas.
- Con asistencia suficiente, se calcula el promedio de medio ciclo y fin de ciclo.
- Si el promedio es igual o superior a 7, aprueba.
- Si el promedio es igual o superior a 5 y menor que 7, debe rendir recuperación.
- Con nota de recuperación igual o superior a 7, aprueba; de lo contrario, reprueba.
- Si el promedio es menor que 5, reprueba por notas.

## Archivos

```text
sistema-academico/
├── README.md
├── app.py
├── requirements.txt
└── templates/
    └── index.html
```

## Ejecutar localmente

1. Instalar dependencias: `pip install -r requirements.txt`
2. Ejecutar: `python app.py`
3. Abrir `http://127.0.0.1:5000` en el navegador.

## Publicar en Render

- Runtime: Python 3
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

La aplicación utiliza la sesión del navegador para conservar los registros mientras se realiza la prueba. No utiliza base de datos ni almacenamiento de archivos, porque no son requisitos de esta actividad.

Aplicación publicada: https://sistema-academico-zsdj.onrender.com/

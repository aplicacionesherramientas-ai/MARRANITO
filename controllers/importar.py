"""controlador de importación: subir el extracto CSV y clasificar movimientos.

Rutas:
- GET  /importar       : muestra el formulario de subida y la lista "por clasificar".
- POST /importar       : valida el CSV; si es correcto importa las filas y redirige
                         al mes del extracto; si no, vuelve a mostrar la página con error.
- POST /clasificar     : asigna categoría a un movimiento "por clasificar" y redirige a /importar.

Cumple: criterios 2.1, 2.2 y 2.3 de SPEC.md.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import datos
from models import reglas

bp = Blueprint("importar", __name__)


def _render_importar(error=None):
    """Renderiza la página de importación con la lista de movimientos por clasificar."""
    return render_template(
        "importar.html",
        por_clasificar=datos.listar_movimientos_por_clasificar(),
        categorias=reglas.CATEGORIAS_ASIGNABLES,
        error=error,
    )


@bp.route("/importar", methods=["GET"])
def ver_importar():
    """Muestra el formulario para subir el CSV y los movimientos por clasificar."""
    return _render_importar()


@bp.route("/importar", methods=["POST"])
def subir_csv():
    """Importa el extracto CSV si el formato es correcto; si no, muestra el error y no importa nada."""
    archivo = request.files.get("archivo")
    if archivo is None or archivo.filename == "":
        return _render_importar(error="Elige un archivo CSV para importar.")

    filas, error = reglas.validar_csv(archivo.filename, archivo.read())
    if error:
        return _render_importar(error=error)

    filas_preparadas = reglas.preparar_filas_csv(filas)
    cantidad = datos.insertar_movimientos_csv(filas_preparadas)
    mes = reglas.mes_de_las_filas(filas)
    flash(
        f"Se importaron {cantidad} movimientos. Quedan por clasificar hasta asignarles categoría.",
        "exito",
    )
    return redirect(url_for("movimientos.ver_movimientos", mes=mes))


@bp.route("/clasificar", methods=["POST"])
def clasificar_movimiento():
    """Asigna una categoría a un movimiento "por clasificar" y vuelve a /importar con mensaje."""
    id_texto = request.form.get("id") or ""
    categoria = request.form.get("categoria") or ""

    por_clasificar = datos.listar_movimientos_por_clasificar()
    valido, mensaje = reglas.validar_clasificacion(id_texto, categoria, por_clasificar)
    if not valido:
        flash(mensaje, "error")
        return redirect(url_for("importar.ver_importar"))

    datos.actualizar_categoria_movimiento(
        reglas.id_de_texto(id_texto), categoria.strip()
    )
    flash("Movimiento clasificado.", "exito")
    return redirect(url_for("importar.ver_importar"))

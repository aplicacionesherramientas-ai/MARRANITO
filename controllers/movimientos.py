"""controlador de movimientos: registro a mano de ingresos y gastos.

Rutas:
- GET  /movimientos : muestra el formulario y la lista de movimientos del mes.
- POST /movimientos : guarda un movimiento validado o muestra error de validación.

Cumple: criterios 1.1 y 1.3 de SPEC.md.
"""
from flask import Blueprint, render_template, request, redirect, url_for
from datetime import datetime
from models import datos
from models import reglas

bp = Blueprint("movimientos", __name__)


def _mes_actual():
    return datetime.now().strftime("%Y-%m")


def _render_movimientos(mes, formulario=None, error=None):
    """Renderiza la página de movimientos con la lista y el formulario."""
    movimientos = datos.listar_movimientos_del_mes(mes)
    total_ingresos = reglas.total_ingresos_del_mes(movimientos)
    return render_template(
        "movimientos.html",
        mes=mes,
        movimientos=movimientos,
        total_ingresos=total_ingresos,
        categorias=reglas.CATEGORIAS_ASIGNABLES,
        formulario=formulario or {},
        error=error,
    )


@bp.route("/movimientos", methods=["GET"])
def ver_movimientos():
    """Muestra el formulario de ingreso/gasto y la lista de movimientos del mes."""
    mes = request.args.get("mes") or _mes_actual()
    return _render_movimientos(mes)


@bp.route("/movimientos", methods=["POST"])
def guardar_movimiento():
    """Guarda un movimiento registrado a mano o vuelve a mostrar el formulario con error."""
    fecha = (request.form.get("fecha") or "").strip()
    tipo = (request.form.get("tipo") or "gasto").strip()
    descripcion = (request.form.get("descripcion") or "").strip()
    valor = (request.form.get("valor") or "").strip()
    categoria = (request.form.get("categoria") or "").strip()
    mes = (request.form.get("mes") or _mes_actual()).strip()

    valido, mensaje = reglas.validar_movimiento(fecha, tipo, descripcion, valor, categoria)
    if not valido:
        return _render_movimientos(
            mes,
            formulario={
                "fecha": fecha,
                "tipo": tipo,
                "descripcion": descripcion,
                "valor": valor,
                "categoria": categoria,
            },
            error=mensaje,
        )

    datos.guardar_movimiento(fecha, tipo, descripcion, float(valor), categoria, "manual")
    return redirect(url_for("movimientos.ver_movimientos", mes=mes))

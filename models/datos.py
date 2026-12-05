"""Parte de datos de la app (VERSIÓN EN MEMORIA PARA LA DEMO DE VERCEL).

Esta versión NO usa sqlite3 ni archivos. Los movimientos se guardan en una
lista de diccionarios dentro de la memoria del proceso. Como Vercel no guarda
archivos de forma persistente, los datos se PIERDEN al reiniciar o al
reiniciarse el servidor. Es solo para demostrar la app.

Las funciones públicas tienen las mismas firmas y el mismo comportamiento que
la versión con SQLite, para que controladores y reglas no cambien.
"""
import threading
from datetime import datetime

CATEGORIAS_VALIDAS = (
    "esenciales",
    "disfrute",
    "ahorro",
    "colchón",
    "renta fija",
    "renta variable",
    "imprevistos",
    "por clasificar",
)

ORIGENES_VALIDOS = ("manual", "csv")

# Tabla "movimientos" en memoria: una lista de diccionarios.
_movimientos = []
_ultimo_id = 0
_candado = threading.Lock()


def _copiar(movimientos):
    """Devuelve copias de los diccionarios para que nadie cambie la lista interna."""
    return [dict(m) for m in movimientos]


def _siguiente_id():
    """Devuelve el siguiente id autoincremental. Se usa siempre con el candado tomado."""
    global _ultimo_id
    _ultimo_id += 1
    return _ultimo_id


def crear_tablas_si_no_existen():
    """No hace nada en la versión en memoria. Se deja para no romper las llamadas."""
    return None


def guardar_movimiento(fecha, tipo, descripcion, valor, categoria, origen):
    """Guarda un movimiento y devuelve su id."""
    if tipo not in ("ingreso", "gasto"):
        raise ValueError(f"El tipo «{tipo}» no es válido. Usa ingreso o gasto.")
    if origen not in ORIGENES_VALIDOS:
        raise ValueError(f"El origen «{origen}» no es válido.")
    valor = float(valor)
    if valor < 0:
        raise ValueError("El valor debe ser mayor o igual a cero.")
    fecha_creacion = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _candado:
        id_nuevo = _siguiente_id()
        _movimientos.append(
            {
                "id": id_nuevo,
                "fecha": fecha,
                "tipo": tipo,
                "descripcion": descripcion,
                "valor": valor,
                "categoria": categoria,
                "origen": origen,
                "fecha_creacion": fecha_creacion,
            }
        )
        return id_nuevo


def listar_movimientos_del_mes(mes):
    """
    Devuelve los movimientos de un mes (formato "YYYY-MM"),
    ordenados del más reciente al más antiguo.
    """
    with _candado:
        del_mes = [m for m in _movimientos if str(m["fecha"])[:7] == mes]
        ordenados = sorted(del_mes, key=lambda m: (m["fecha"], m["id"]), reverse=True)
        return _copiar(ordenados)


def insertar_movimientos_csv(filas):
    """
    Inserta varias filas ya preparadas del extracto CSV en una sola transacción.
    Cada fila es un diccionario con: fecha (AAAA-MM-DD), descripcion,
    tipo ("ingreso" o "gasto") y valor (número mayor o igual a cero, ya en positivo).
    Esta función no decide el tipo ni cambia el signo: eso lo hace models/reglas.py.
    Solo valida lo mínimo para no romper la tabla (tipo y valor).
    Todos quedan con origen "csv" y categoria "por clasificar".
    Si algo falla, no se inserta ninguna fila. Devuelve el número de filas insertadas.
    """
    fecha_creacion = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    registros = []
    for fila in filas:
        tipo = fila.get("tipo")
        if tipo not in ("ingreso", "gasto"):
            raise ValueError(f"El tipo «{tipo}» no es válido. Usa ingreso o gasto.")
        try:
            valor = float(fila["valor"])
        except (ValueError, TypeError):
            raise ValueError("El valor debe ser un número.")
        if valor < 0:
            raise ValueError("El valor debe ser mayor o igual a cero.")
        registros.append(
            {
                "fecha": fila["fecha"],
                "tipo": tipo,
                "descripcion": fila["descripcion"],
                "valor": valor,
                "categoria": "por clasificar",
                "origen": "csv",
                "fecha_creacion": fecha_creacion,
            }
        )
    # Todas las filas son válidas: se insertan juntas, con el candado tomado.
    with _candado:
        for registro in registros:
            _movimientos.append({"id": _siguiente_id(), **registro})
    return len(registros)


def listar_movimientos_por_clasificar():
    """
    Devuelve los movimientos con categoria "por clasificar" (de cualquier mes),
    ordenados del más antiguo al más reciente. Cada uno es un diccionario.
    """
    with _candado:
        pendientes = [m for m in _movimientos if m["categoria"] == "por clasificar"]
        ordenados = sorted(pendientes, key=lambda m: (m["fecha"], m["id"]))
        return _copiar(ordenados)


def actualizar_categoria_movimiento(id_movimiento, categoria):
    """
    Cambia la categoría de un movimiento por su id.
    Devuelve True si el movimiento existía y se actualizó, False si no existe.
    No valida la categoría: eso lo hace models/reglas.py.
    """
    with _candado:
        for movimiento in _movimientos:
            if movimiento["id"] == id_movimiento:
                movimiento["categoria"] = categoria
                return True
        return False


# Se mantiene la llamada para no cambiar app.py ni los controladores.
crear_tablas_si_no_existen()

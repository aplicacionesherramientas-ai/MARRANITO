"""modelo de reglas: cálculos y validaciones del negocio.

No usa sqlite3. Solo recibe datos, valida y calcula resultados.
"""
import csv
import io
import math
import re
import unicodedata
from datetime import datetime


# Categorías que el usuario puede asignar a un movimiento "por clasificar"
# (SPEC.md, sección 6). "por clasificar" no se asigna a mano.
CATEGORIAS_ASIGNABLES = (
    "esenciales",
    "disfrute",
    "ahorro",
    "colchón",
    "renta fija",
    "renta variable",
    "imprevistos",
)

# Tipos de movimiento válidos (SPEC.md, sección 6).
TIPOS_VALIDOS = ("ingreso", "gasto")

# Columnas que el extracto CSV debe traer (SPEC.md, criterio 2.1 y 2.3).
COLUMNAS_CSV_REQUERIDAS = ("fecha", "descripcion", "valor", "saldo")

_PATRON_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Número con signo opcional y punto decimal, hasta dos decimales. Sin separador de miles.
_PATRON_VALOR = re.compile(r"^[+-]?\d+(\.\d{1,2})?$")


def validar_movimiento(fecha, tipo, descripcion, valor, categoria):
    """
    Valida que fecha, descripción, valor y categoría no estén vacíos,
    que el valor sea un número finito mayor o igual a cero, que el tipo sea
    ingreso o gasto y que la categoría sea una de CATEGORIAS_ASIGNABLES
    ("por clasificar" no se elige a mano).

    Devuelve (es_valido, mensaje_error). Si es válido, mensaje_error es None.
    Cumple el criterio 1.3 de SPEC.md.
    """
    if not fecha or not str(fecha).strip():
        return False, "La fecha es obligatoria."
    if not descripcion or not str(descripcion).strip():
        return False, "La descripción es obligatoria."
    if valor is None or str(valor).strip() == "":
        return False, "El valor es obligatorio."
    try:
        valor_numero = float(valor)
    except (ValueError, TypeError):
        return False, "El valor debe ser un número."
    if not math.isfinite(valor_numero):
        return False, "El valor debe ser un número."
    if valor_numero < 0:
        return False, "El valor debe ser mayor o igual a cero."
    if tipo not in TIPOS_VALIDOS:
        return False, "El tipo debe ser ingreso o gasto."
    if not categoria or not str(categoria).strip():
        return False, "La categoría es obligatoria."
    # "por clasificar" solo llega desde el extracto CSV (SPEC.md, sección 6).
    if categoria not in CATEGORIAS_ASIGNABLES:
        return False, "Elige una categoría válida."
    return True, None


def total_ingresos_del_mes(movimientos):
    """
    Calcula el total de ingresos del mes a partir de una lista de movimientos.

    Cada movimiento es un diccionario con claves 'tipo' y 'valor'.
    Suma solo los movimientos con tipo == 'ingreso'.
    Cumple el criterio 1.2 de SPEC.md.
    """
    total = 0.0
    for movimiento in movimientos:
        if movimiento.get("tipo") == "ingreso":
            try:
                total += float(movimiento.get("valor", 0) or 0)
            except (ValueError, TypeError):
                continue
    return total


# ---------------------------------------------------------------------------
# Historia 2: importación de extracto CSV
# ---------------------------------------------------------------------------

def _decodificar(contenido):
    """Convierte los bytes del archivo a texto. Prueba UTF-8 y, si falla, latin-1."""
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("latin-1")


def _normalizar_encabezado(texto):
    """Pasa a minúsculas, quita espacios y tildes: 'Descripción ' -> 'descripcion'."""
    sin_espacios = texto.strip().lower()
    descompuesto = unicodedata.normalize("NFKD", sin_espacios)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _fecha_valida(texto):
    """True si el texto es una fecha real en formato AAAA-MM-DD."""
    if not _PATRON_FECHA.match(texto):
        return False
    try:
        datetime.strptime(texto, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def validar_csv(nombre_archivo, contenido):
    """
    Valida el formato del extracto CSV antes de importar nada.

    Reglas:
    - El archivo debe llamarse *.csv.
    - Separador punto y coma (;).
    - Columnas obligatorias: fecha, descripcion, valor, saldo.
    - Fecha AAAA-MM-DD real; valor con punto decimal y hasta dos decimales.
    - Descripción no vacía.
    - Al menos una fila de movimientos.

    Devuelve (filas, mensaje_error). Si el archivo es válido, mensaje_error es None
    y filas es una lista de diccionarios con fecha (texto), descripcion (texto)
    y valor (número con signo: positivo = ingreso, negativo = gasto).
    Si no es válido, filas es None y mensaje_error explica el problema en español.
    Cumple los criterios 2.1 (formato) y 2.3 de SPEC.md.
    """
    if not nombre_archivo or not str(nombre_archivo).lower().endswith(".csv"):
        return None, "El archivo debe tener extensión .csv."
    if not contenido:
        return None, "El archivo está vacío."

    texto = _decodificar(contenido)
    if not texto.strip():
        return None, "El archivo está vacío."

    primera_linea = next((linea for linea in texto.splitlines() if linea.strip()), "")
    if ";" not in primera_linea:
        return None, (
            "El archivo no usa punto y coma (;) como separador. "
            "Revisa que el CSV esté separado por punto y coma."
        )

    lector = csv.reader(io.StringIO(texto), delimiter=";")
    encabezado = None
    filas = []
    for fila in lector:
        numero_linea = lector.line_num
        if not any(celda.strip() for celda in fila):
            continue
        if encabezado is None:
            encabezado = [_normalizar_encabezado(c) for c in fila]
            faltantes = [c for c in COLUMNAS_CSV_REQUERIDAS if c not in encabezado]
            if faltantes:
                return None, (
                    "Faltan columnas obligatorias en el archivo: "
                    + ", ".join(faltantes)
                    + ". Las columnas deben ser fecha, descripcion, valor y saldo."
                )
            continue

        if len(fila) != len(encabezado):
            return None, (
                f"Línea {numero_linea}: la fila tiene {len(fila)} columnas y el encabezado tiene "
                f"{len(encabezado)}. Revisa los punto y coma dentro de la descripción."
            )

        registro = dict(zip(encabezado, [celda.strip() for celda in fila]))

        fecha = registro["fecha"]
        if not _fecha_valida(fecha):
            return None, (
                f"Línea {numero_linea}: la fecha «{fecha}» no es válida. "
                "Usa el formato AAAA-MM-DD, por ejemplo 2026-12-05."
            )

        descripcion = registro["descripcion"]
        if not descripcion:
            return None, f"Línea {numero_linea}: falta la descripción."

        valor = registro["valor"]
        if not valor:
            return None, f"Línea {numero_linea}: falta el valor."
        if not _PATRON_VALOR.match(valor):
            if "," in valor:
                return None, (
                    f"Línea {numero_linea}: el valor «{valor}» usa coma. "
                    "Usa punto como separador decimal, por ejemplo -15000.50."
                )
            return None, (
                f"Línea {numero_linea}: el valor «{valor}» no es un número válido. "
                "Usa punto como separador decimal, por ejemplo -15000.50."
            )

        filas.append({
            "fecha": fecha,
            "descripcion": descripcion,
            "valor": float(valor),
        })

    if encabezado is None:
        return None, "El archivo está vacío."
    if not filas:
        return None, "El archivo no tiene movimientos, solo el encabezado."
    return filas, None


def mes_de_las_filas(filas):
    """
    Devuelve el mes (AAAA-MM) de la fecha más reciente de las filas importadas.
    Así la app abre el mes más nuevo del extracto. Devuelve None si no hay filas.
    """
    if not filas:
        return None
    return max(fila["fecha"] for fila in filas)[:7]


def preparar_filas_csv(filas):
    """
    Convierte las filas validadas por validar_csv (valor con signo) en filas listas
    para datos.insertar_movimientos_csv.

    Regla de signo (criterio 2.1 de SPEC.md):
    - valor mayor que cero -> tipo "ingreso".
    - valor cero o negativo -> tipo "gasto".
    - valor queda en positivo (valor absoluto).
    Fecha y descripción se mantienen tal como vienen.

    Devuelve una lista de diccionarios con fecha, descripcion, tipo y valor.
    """
    preparadas = []
    for fila in filas:
        valor_con_signo = float(fila["valor"])
        preparadas.append({
            "fecha": fila["fecha"],
            "descripcion": fila["descripcion"],
            "tipo": "ingreso" if valor_con_signo > 0 else "gasto",
            "valor": abs(valor_con_signo),
        })
    return preparadas


# ---------------------------------------------------------------------------
# Historia 2: asignar categoría a un movimiento "por clasificar"
# ---------------------------------------------------------------------------

def id_de_texto(texto):
    """Convierte el id que llega del formulario a entero. Devuelve None si no es un entero."""
    try:
        return int(str(texto).strip())
    except (ValueError, TypeError):
        return None


def validar_clasificacion(id_texto, categoria, por_clasificar):
    """
    Valida que la categoría sea una de CATEGORIAS_ASIGNABLES y que el movimiento
    exista y esté "por clasificar".

    por_clasificar es la lista de movimientos devuelta por
    datos.listar_movimientos_por_clasificar() (diccionarios con 'id').

    Devuelve (es_valido, mensaje_error). Si es válido, mensaje_error es None.
    Cumple el criterio 2.2 de SPEC.md.
    """
    categoria = (categoria or "").strip()
    if not categoria:
        return False, "Elige una categoría."
    if categoria not in CATEGORIAS_ASIGNABLES:
        return False, "La categoría no es válida."

    id_movimiento = id_de_texto(id_texto)
    if id_movimiento is None:
        return False, "El movimiento no es válido."

    ids_por_clasificar = {movimiento["id"] for movimiento in por_clasificar}
    if id_movimiento not in ids_por_clasificar:
        return False, "El movimiento no existe o ya tiene categoría."
    return True, None

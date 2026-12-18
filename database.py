import os
import sqlite3
import unicodedata
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "ventafacil.db")


def _parsear_datetime_registro(fecha_str):
    if isinstance(fecha_str, datetime):
        return fecha_str
    texto = str(fecha_str or "").strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%Y/%m/%d",
        "%d-%m-%Y",
    ):
        try:
            return datetime.strptime(texto, fmt)
        except ValueError:
            continue
    return None


def _parsear_fecha_registro(fecha_str):
    dt = _parsear_datetime_registro(fecha_str)
    return dt.date() if dt is not None else None


class FechaStr(str):
    """Cadena de fecha compatible también con llamadas .strftime() de objetos datetime."""

    def strftime(self, fmt):
        dt = _parsear_datetime_registro(self)
        if dt is not None:
            return dt.strftime(fmt)
        return str(self)

    def date(self):
        dt = _parsear_datetime_registro(self)
        return dt.date() if dt is not None else datetime.now().date()


class ResumenDict(dict):
    """Diccionario blindado: evita KeyError si una vista consulta una clave con otro alias."""

    def __missing__(self, key):
        k = str(key).lower()
        if any(
            w in k
            for w in (
                "lista",
                "ultimas",
                "recientes",
                "alertas",
                "items",
                "detalle",
                "top",
                "categorias",
                "metodos",
                "ventas",
                "gastos",
            )
        ):
            if any(
                num_w in k
                for num_w in (
                    "total",
                    "hoy",
                    "count",
                    "num",
                    "cantidad",
                    "efectivo",
                    "transfer",
                    "tarjet",
                )
            ):
                return (
                    0.0
                    if any(
                        f in k
                        for f in ("total", "hoy", "efectivo", "transfer", "tarjet")
                    )
                    else 0
                )
            return []
        if any(w in k for w in ("ticket", "num", "cant", "count", "prod", "stock")):
            return 0
        return 0.0


class ListaHoy(list):
    """Lista de registros del día que también responde a claves de resumen ('total', 'cantidad')."""

    def __init__(self, items=(), campo_suma="total"):
        super().__init__(items)
        self._campo_suma = campo_suma

    def _calcular_total(self):
        return round(
            sum(float(x.get(self._campo_suma, 0.0) or 0.0) for x in self), 2
        )

    def __getitem__(self, key):
        if isinstance(key, str):
            if key in ("total", "monto", "suma"):
                return self._calcular_total()
            if key in ("cantidad", "count", "tickets", "num"):
                return len(self)
            return 0.0
        return super().__getitem__(key)

    def get(self, key, default=None):
        if isinstance(key, str):
            if key in ("total", "monto", "suma"):
                return self._calcular_total()
            if key in ("cantidad", "count", "tickets", "num"):
                return len(self)
        return default


def get_connection():
    """Abre conexión optimizada a la base de datos única del proyecto."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def _columna_existe(cursor, tabla, columna):
    cursor.execute(f"PRAGMA table_info({tabla})")
    return any(fila[1] == columna for fila in cursor.fetchall())


def _insertar_fila_segura(cursor, tabla, mapa_valores):
    """Inspecciona la tabla real en SQLite y llena columnas nuevas, heredadas y NOT NULL."""
    cursor.execute(f"PRAGMA table_info({tabla})")
    info_cols = cursor.fetchall()
    columnas = []
    valores = []

    for col in info_cols:
        col_name = col[1]
        col_type = str(col[2] or "").upper()
        not_null = int(col[3] or 0)
        dflt_val = col[4]
        is_pk = int(col[5] or 0)

        if is_pk and col_name == "id":
            continue

        if col_name in mapa_valores and mapa_valores[col_name] is not None:
            columnas.append(col_name)
            valores.append(mapa_valores[col_name])
        elif not_null == 1 and dflt_val is None:
            columnas.append(col_name)
            if any(t in col_type for t in ("INT", "REAL", "NUM", "FLOAT", "DEC")):
                valores.append(0)
            else:
                valores.append("")

    placeholders = ", ".join(["?"] * len(columnas))
    sql = f"INSERT INTO {tabla} ({', '.join(columnas)}) VALUES ({placeholders})"
    cursor.execute(sql, valores)
    return cursor.lastrowid


def _migrar_esquema(cursor):
    """Agrega columnas faltantes y sincroniza nombres heredados sin borrar datos."""
    migraciones = [
        ("usuarios", "usuario", "TEXT DEFAULT ''"),
        ("usuarios", "password", "TEXT DEFAULT ''"),
        ("usuarios", "pin", "TEXT DEFAULT ''"),
        ("usuarios", "negocio", "TEXT DEFAULT 'Mi Negocio'"),
        ("usuarios", "rol", "TEXT DEFAULT 'admin'"),
        ("productos", "codigo", "TEXT DEFAULT ''"),
        ("productos", "categoria", "TEXT DEFAULT 'General'"),
        ("productos", "precio_compra", "REAL DEFAULT 0.0"),
        ("productos", "precio_venta", "REAL DEFAULT 0.0"),
        ("productos", "precio", "REAL DEFAULT 0.0"),
        ("productos", "stock", "INTEGER DEFAULT 0"),
        ("productos", "stock_minimo", "INTEGER DEFAULT 5"),
        ("productos", "imagen", "TEXT DEFAULT ''"),
        ("ventas", "metodo_pago", "TEXT DEFAULT 'Efectivo'"),
        ("ventas", "monto_recibido", "REAL DEFAULT 0.0"),
        ("ventas", "cambio", "REAL DEFAULT 0.0"),
        ("ventas", "comprobante", "TEXT DEFAULT ''"),
        ("ventas", "comprobante_img", "TEXT DEFAULT ''"),
        ("ventas", "usuario", "TEXT DEFAULT 'Admin'"),
        ("detalle_ventas", "producto_id", "INTEGER"),
        ("detalle_ventas", "nombre_producto", "TEXT DEFAULT 'Producto'"),
        ("detalle_ventas", "cantidad", "INTEGER DEFAULT 1"),
        ("detalle_ventas", "precio_unitario", "REAL DEFAULT 0.0"),
        ("detalle_ventas", "subtotal", "REAL DEFAULT 0.0"),
        ("gastos", "categoria", "TEXT DEFAULT 'General'"),
        ("gastos", "metodo_pago", "TEXT DEFAULT 'Efectivo'"),
        ("gastos", "usuario", "TEXT DEFAULT 'Admin'"),
        ("cierres_caja", "base_inicial", "REAL DEFAULT 0.0"),
        ("cierres_caja", "monto_inicial", "REAL DEFAULT 0.0"),
        ("cierres_caja", "total_ventas", "REAL DEFAULT 0.0"),
        ("cierres_caja", "ventas_efectivo", "REAL DEFAULT 0.0"),
        ("cierres_caja", "ventas_transferencia", "REAL DEFAULT 0.0"),
        ("cierres_caja", "ventas_tarjeta", "REAL DEFAULT 0.0"),
        ("cierres_caja", "gastos_totales", "REAL DEFAULT 0.0"),
        ("cierres_caja", "total_gastos", "REAL DEFAULT 0.0"),
        ("cierres_caja", "saldo_esperado", "REAL DEFAULT 0.0"),
        ("cierres_caja", "efectivo_contado", "REAL DEFAULT 0.0"),
        ("cierres_caja", "transferencia_contada", "REAL DEFAULT 0.0"),
        ("cierres_caja", "monto_contado", "REAL DEFAULT 0.0"),
        ("cierres_caja", "diferencia", "REAL DEFAULT 0.0"),
        ("cierres_caja", "usuario", "TEXT DEFAULT 'Admin'"),
        ("cierres_caja", "observaciones", "TEXT DEFAULT ''"),
    ]
    for tabla, columna, definicion in migraciones:
        if not _columna_existe(cursor, tabla, columna):
            cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")

    for col_alt in ("username", "correo", "email"):
        if _columna_existe(cursor, "usuarios", col_alt):
            cursor.execute(
                f"UPDATE usuarios SET usuario = {col_alt} WHERE (usuario IS NULL OR usuario = '') AND {col_alt} IS NOT NULL"
            )
    cursor.execute(
        "UPDATE usuarios SET usuario = nombre WHERE (usuario IS NULL OR usuario = '') AND nombre IS NOT NULL"
    )

    for pass_alt in ("pin", "clave"):
        if _columna_existe(cursor, "usuarios", pass_alt):
            cursor.execute(
                f"UPDATE usuarios SET password = {pass_alt} WHERE (password IS NULL OR password = '') AND {pass_alt} IS NOT NULL"
            )
    cursor.execute(
        "UPDATE usuarios SET pin = password WHERE (pin IS NULL OR pin = '') AND password IS NOT NULL"
    )

    cursor.execute(
        "UPDATE productos SET precio_venta = precio WHERE (precio_venta IS NULL OR precio_venta = 0) AND precio > 0"
    )
    cursor.execute(
        "UPDATE productos SET precio = precio_venta WHERE (precio IS NULL OR precio = 0) AND precio_venta > 0"
    )

    if _columna_existe(cursor, "ventas", "metodo"):
        cursor.execute(
            "UPDATE ventas SET metodo_pago = metodo WHERE (metodo_pago IS NULL OR metodo_pago = '') AND metodo IS NOT NULL"
        )


def init_db():
    """Inicializa tablas, migraciones e índices de alto rendimiento."""
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                usuario TEXT NOT NULL,
                password TEXT NOT NULL,
                pin TEXT DEFAULT '',
                rol TEXT DEFAULT 'admin',
                negocio TEXT DEFAULT 'Mi Negocio'
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT DEFAULT '',
                nombre TEXT NOT NULL,
                categoria TEXT DEFAULT 'General',
                precio_compra REAL DEFAULT 0.0,
                precio_venta REAL NOT NULL DEFAULT 0.0,
                precio REAL NOT NULL DEFAULT 0.0,
                stock INTEGER NOT NULL DEFAULT 0,
                stock_minimo INTEGER DEFAULT 5,
                imagen TEXT DEFAULT ''
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                total REAL NOT NULL DEFAULT 0.0,
                metodo_pago TEXT DEFAULT 'Efectivo',
                monto_recibido REAL DEFAULT 0.0,
                cambio REAL DEFAULT 0.0,
                comprobante TEXT DEFAULT '',
                comprobante_img TEXT DEFAULT '',
                usuario TEXT DEFAULT 'Admin'
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS detalle_ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venta_id INTEGER NOT NULL,
                producto_id INTEGER,
                nombre_producto TEXT NOT NULL,
                cantidad INTEGER NOT NULL DEFAULT 1,
                precio_unitario REAL NOT NULL DEFAULT 0.0,
                subtotal REAL NOT NULL DEFAULT 0.0,
                FOREIGN KEY (venta_id) REFERENCES ventas(id) ON DELETE CASCADE
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS gastos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                descripcion TEXT NOT NULL,
                categoria TEXT DEFAULT 'General',
                metodo_pago TEXT DEFAULT 'Efectivo',
                monto REAL NOT NULL DEFAULT 0.0,
                usuario TEXT DEFAULT 'Admin'
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS cierres_caja (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                base_inicial REAL DEFAULT 0.0,
                monto_inicial REAL DEFAULT 0.0,
                total_ventas REAL DEFAULT 0.0,
                ventas_efectivo REAL DEFAULT 0.0,
                ventas_transferencia REAL DEFAULT 0.0,
                ventas_tarjeta REAL DEFAULT 0.0,
                gastos_totales REAL DEFAULT 0.0,
                total_gastos REAL DEFAULT 0.0,
                saldo_esperado REAL DEFAULT 0.0,
                efectivo_contado REAL DEFAULT 0.0,
                transferencia_contada REAL DEFAULT 0.0,
                monto_contado REAL DEFAULT 0.0,
                diferencia REAL DEFAULT 0.0,
                usuario TEXT DEFAULT 'Admin',
                observaciones TEXT DEFAULT ''
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS configuracion (
                clave TEXT PRIMARY KEY,
                valor TEXT
            )
            """
        )

        _migrar_esquema(cursor)

        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_productos_nombre ON productos(nombre)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_productos_cat ON productos(categoria)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_detalle_venta_id ON detalle_ventas(venta_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_gastos_fecha ON gastos(fecha)"
        )

        conn.commit()


# ==============================================================================
# USUARIOS Y AUTENTICACIÓN
# ==============================================================================
def _normalizar_usuario(fila):
    u = ResumenDict(fila)
    usuario_val = (
        u.get("usuario")
        or u.get("username")
        or u.get("correo")
        or u.get("email")
        or u.get("nombre")
        or ""
    )
    u["usuario"] = usuario_val
    u["email"] = usuario_val
    pin_val = str(u.get("pin") or "").strip()
    pass_val = str(u.get("password") or u.get("clave") or pin_val).strip()
    u["password"] = pass_val
    u["pin"] = pin_val or pass_val
    u["rol"] = str(u.get("rol") or "admin").strip().lower()
    u["negocio"] = str(u.get("negocio") or "Mi Negocio").strip()
    return u


def existe_usuario():
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM usuarios")
        return cur.fetchone()[0] > 0


def registrar_usuario(
    nombre,
    usuario="",
    password="",
    rol="admin",
    negocio="Mi Negocio",
    pin=None,
    email=None,
):
    if isinstance(nombre, dict):
        d = nombre
        nombre = d.get("nombre", "Usuario")
        usuario = d.get(
            "usuario", d.get("username", d.get("email", d.get("correo", nombre)))
        )
        password = d.get("password", d.get("pin", ""))
        rol = d.get("rol", "admin")
        negocio = d.get("negocio", "Mi Negocio")
        pin = d.get("pin", password)

    contacto_fuente = usuario or email or nombre
    if pin is not None:
        pin_final = str(pin).strip()
        pass_final = str(password or pin_final).strip()
        usuario_final = str(contacto_fuente).strip()
    elif str(password).strip().lower() in ("admin", "cajero", "administrador"):
        pin_final = str(usuario).strip()
        pass_final = pin_final
        negocio = rol if rol not in ("admin", "cajero", "administrador") else negocio
        rol = str(password).strip().lower()
        usuario_final = str(nombre).strip()
    else:
        pass_final = str(password or usuario).strip()
        pin_final = str(pin or pass_final).strip()
        usuario_final = str(contacto_fuente).strip()

    try:
        with get_connection() as conn:
            cur = conn.cursor()
            mapa = {
                "nombre": str(nombre).strip(),
                "usuario": usuario_final,
                "username": usuario_final,
                "password": pass_final,
                "pin": pin_final,
                "clave": pass_final,
                "rol": str(rol or "admin").strip().lower(),
                "negocio": str(negocio or "Mi Negocio").strip(),
            }
            _insertar_fila_segura(cur, "usuarios", mapa)
            conn.commit()
            print(
                "[DB] Usuario guardado en:",
                DB_PATH,
                "| Total usuarios:",
                len(get_usuarios()),
            )
            return True, "Usuario registrado correctamente."
    except sqlite3.IntegrityError:
        return False, "El nombre de usuario ya existe."
    except Exception as e:
        return False, str(e)


def login_pin(pin, usuario=None):
    p_in = str(pin).strip()
    if not p_in:
        return None

    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM usuarios ORDER BY id ASC")
        for fila in cur.fetchall():
            u = _normalizar_usuario(fila)
            if u["pin"] == p_in or u["password"] == p_in:
                if usuario is None:
                    return u
                u_in = str(usuario).strip()
                if (
                    str(u.get("id")) == u_in
                    or u["usuario"] == u_in
                    or u.get("nombre") == u_in
                ):
                    return u
    return None


def autenticar_usuario(usuario, password):
    u_in = str(usuario).strip().lower()
    p_in = str(password).strip()
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM usuarios")
        for fila in cur.fetchall():
            u = _normalizar_usuario(fila)
            identificadores = {
                str(u.get("id") or "").strip().lower(),
                str(u.get("usuario") or "").strip().lower(),
                str(u.get("nombre") or "").strip().lower(),
            }
            if u_in in identificadores and (
                u["password"] == p_in or u["pin"] == p_in
            ):
                return u
        return None


def login_usuario(usuario, password):
    return autenticar_usuario(usuario, password)


def get_usuarios():
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM usuarios ORDER BY id ASC")
        return [_normalizar_usuario(f) for f in cur.fetchall()]


# ==============================================================================
# PRODUCTOS E INVENTARIO (CON PROTECCIÓN ESTRICTA ANTI-DUPLICADOS)
# ==============================================================================
def _normalizar_texto_clave(texto):
    """Normaliza nombres para detectar duplicados (sin tildes, minúsculas, espacios simples)."""
    t = " ".join(str(texto or "").strip().lower().split())
    return "".join(
        c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn"
    )


def _normalizar_producto(fila):
    prod = ResumenDict(fila)
    p_venta = float(prod.get("precio_venta") or prod.get("precio") or 0.0)
    prod["precio_venta"] = p_venta
    prod["precio"] = p_venta
    prod["precio_compra"] = float(prod.get("precio_compra") or 0.0)
    prod["stock"] = int(prod.get("stock") or 0)
    prod["stock_minimo"] = int(prod.get("stock_minimo") or 5)
    prod["categoria"] = prod.get("categoria") or "General"
    prod["imagen"] = prod.get("imagen") or ""
    prod["codigo"] = prod.get("codigo") or ""
    return prod


def get_productos():
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM productos ORDER BY nombre ASC")
        return [_normalizar_producto(f) for f in cur.fetchall()]


def get_categorias():
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT DISTINCT categoria FROM productos WHERE categoria IS NOT NULL AND categoria != '' ORDER BY categoria ASC"
        )
        return [fila["categoria"] for fila in cur.fetchall()]


def buscar_productos(termino=""):
    q = f"%{str(termino).strip()}%"
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM productos
            WHERE nombre LIKE ? OR categoria LIKE ? OR codigo LIKE ?
            ORDER BY nombre ASC
            """,
            (q, q, q),
        )
        return [_normalizar_producto(f) for f in cur.fetchall()]


def get_producto_por_id(producto_id):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM productos WHERE id = ?", (producto_id,))
        fila = cur.fetchone()
        return _normalizar_producto(fila) if fila else None


def buscar_producto_duplicado(nombre, codigo="", excluir_id=None):
    """Devuelve el producto existente si coincide el nombre normalizado o el código."""
    clave_nombre = _normalizar_texto_clave(nombre)
    clave_codigo = str(codigo or "").strip().lower()

    if not clave_nombre and not clave_codigo:
        return None

    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM productos ORDER BY id ASC")
        for fila in cur.fetchall():
            prod = _normalizar_producto(fila)
            if excluir_id is not None and int(prod["id"]) == int(excluir_id):
                continue

            if clave_nombre and _normalizar_texto_clave(prod["nombre"]) == clave_nombre:
                return prod

            cod_existente = str(prod.get("codigo") or "").strip().lower()
            if clave_codigo and cod_existente and cod_existente == clave_codigo:
                return prod

    return None


def agregar_producto(
    nombre,
    precio_venta=0.0,
    stock=0,
    categoria="General",
    precio_compra=0.0,
    imagen="",
    codigo="",
    stock_minimo=5,
    precio=None,
    **kwargs,
):
    if isinstance(nombre, dict):
        d = {**nombre, **kwargs}
        nombre = d.get("nombre", "Producto")
        precio_venta = d.get("precio_venta", d.get("precio", 0.0))
        stock = d.get("stock", d.get("cantidad", 0))
        categoria = d.get("categoria", "General")
        precio_compra = d.get(
            "precio_compra", d.get("precio_costo", d.get("costo", 0.0))
        )
        imagen = d.get("imagen", d.get("foto", ""))
        codigo = d.get("codigo", d.get("codigo_barras", ""))
        stock_minimo = d.get("stock_minimo", d.get("min_stock", 5))
    else:
        if "cantidad" in kwargs and not stock:
            stock = kwargs["cantidad"]
        if "precio_costo" in kwargs and not precio_compra:
            precio_compra = kwargs["precio_costo"]
        if "costo" in kwargs and not precio_compra:
            precio_compra = kwargs["costo"]
        if "foto" in kwargs and not imagen:
            imagen = kwargs["foto"]
        if "codigo_barras" in kwargs and not codigo:
            codigo = kwargs["codigo_barras"]
        if "min_stock" in kwargs:
            stock_minimo = kwargs["min_stock"]

    valor_venta = float(precio if precio is not None else precio_venta)
    costo_val = float(precio_compra or 0.0)
    stock_val = int(stock or 0)
    min_val = int(stock_minimo or 5)
    cod_str = str(codigo or "").strip()
    nom_str = " ".join(str(nombre).strip().split())
    cat_str = str(categoria or "General").strip()
    img_str = str(imagen or "").strip()

    duplicado = buscar_producto_duplicado(nom_str, codigo=cod_str)
    if duplicado is not None:
        raise ValueError(
            f"El producto '{duplicado['nombre']}' ya existe en el inventario."
        )

    with get_connection() as conn:
        cur = conn.cursor()
        mapa = {
            "codigo": cod_str,
            "codigo_barras": cod_str,
            "nombre": nom_str,
            "producto": nom_str,
            "categoria": cat_str,
            "precio_compra": costo_val,
            "precio_costo": costo_val,
            "costo": costo_val,
            "precio_venta": valor_venta,
            "precio": valor_venta,
            "stock": stock_val,
            "cantidad": stock_val,
            "stock_minimo": min_val,
            "min_stock": min_val,
            "imagen": img_str,
            "foto": img_str,
        }
        new_id = _insertar_fila_segura(cur, "productos", mapa)
        conn.commit()
        return new_id


def insert_producto(*args, **kwargs):
    """Alias compatible para agregar_producto con bloqueo de duplicados."""
    return agregar_producto(*args, **kwargs)


def actualizar_producto(
    producto_id,
    nombre=None,
    precio_venta=0.0,
    stock=0,
    categoria="General",
    precio_compra=0.0,
    imagen="",
    codigo="",
    stock_minimo=5,
    precio=None,
    **kwargs,
):
    if isinstance(producto_id, dict):
        d = {**producto_id, **kwargs}
        producto_id = d.get("id")
        nombre = d.get("nombre", "Producto")
        precio_venta = d.get("precio_venta", d.get("precio", 0.0))
        stock = d.get("stock", d.get("cantidad", 0))
        categoria = d.get("categoria", "General")
        precio_compra = d.get(
            "precio_compra", d.get("precio_costo", d.get("costo", 0.0))
        )
        imagen = d.get("imagen", d.get("foto", ""))
        codigo = d.get("codigo", d.get("codigo_barras", ""))
        stock_minimo = d.get("stock_minimo", d.get("min_stock", 5))
    elif isinstance(nombre, dict):
        d = {**nombre, **kwargs}
        nombre = d.get("nombre", "Producto")
        precio_venta = d.get("precio_venta", d.get("precio", 0.0))
        stock = d.get("stock", d.get("cantidad", 0))
        categoria = d.get("categoria", "General")
        precio_compra = d.get(
            "precio_compra", d.get("precio_costo", d.get("costo", 0.0))
        )
        imagen = d.get("imagen", d.get("foto", ""))
        codigo = d.get("codigo", d.get("codigo_barras", ""))
        stock_minimo = d.get("stock_minimo", d.get("min_stock", 5))
    else:
        if "cantidad" in kwargs and not stock:
            stock = kwargs["cantidad"]
        if "precio_costo" in kwargs and not precio_compra:
            precio_compra = kwargs["precio_costo"]
        if "costo" in kwargs and not precio_compra:
            precio_compra = kwargs["costo"]
        if "foto" in kwargs and not imagen:
            imagen = kwargs["foto"]
        if "codigo_barras" in kwargs and not codigo:
            codigo = kwargs["codigo_barras"]
        if "min_stock" in kwargs:
            stock_minimo = kwargs["min_stock"]

    valor_venta = float(precio if precio is not None else precio_venta)
    nom_str = " ".join(str(nombre).strip().split())
    cod_str = str(codigo or "").strip()

    duplicado = buscar_producto_duplicado(
        nom_str, codigo=cod_str, excluir_id=producto_id
    )
    if duplicado is not None:
        raise ValueError(
            f"Ya existe otro producto con el nombre '{duplicado['nombre']}'."
        )

    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE productos
            SET codigo = ?,
                nombre = ?,
                categoria = ?,
                precio_compra = ?,
                precio_venta = ?,
                precio = ?,
                stock = ?,
                stock_minimo = ?,
                imagen = ?
            WHERE id = ?
            """,
            (
                cod_str,
                nom_str,
                str(categoria or "General").strip(),
                float(precio_compra or 0.0),
                valor_venta,
                valor_venta,
                int(stock or 0),
                int(stock_minimo or 5),
                str(imagen or "").strip(),
                producto_id,
            ),
        )
        conn.commit()
        return cur.rowcount > 0


def update_producto(producto_id, *args, **kwargs):
    """Alias compatible para actualizar_producto con bloqueo de duplicados."""
    return actualizar_producto(producto_id, *args, **kwargs)


def actualizar_stock(producto_id, nuevo_stock):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE productos SET stock = ? WHERE id = ?",
            (max(0, int(nuevo_stock)), producto_id),
        )
        conn.commit()
        return cur.rowcount > 0


def descontar_stock_items(items):
    """Descuenta el stock de los productos del carrito (acepta dict o lista)."""
    if not items:
        return True

    with get_connection() as conn:
        cur = conn.cursor()
        if isinstance(items, dict):
            for k, v in items.items():
                if isinstance(v, dict):
                    pid = v.get("id") or v.get("producto_id") or k
                    cant = int(v.get("cantidad") or v.get("cant") or v.get("qty") or 1)
                else:
                    pid = k
                    cant = int(v or 1)
                if pid is not None:
                    cur.execute(
                        "UPDATE productos SET stock = MAX(0, stock - ?) WHERE id = ?",
                        (cant, pid),
                    )
        elif isinstance(items, (list, tuple)):
            for item in items:
                if not isinstance(item, dict):
                    continue
                pid = (
                    item.get("id")
                    or item.get("producto_id")
                    or item.get("product_id")
                )
                cant = int(
                    item.get("cantidad") or item.get("cant") or item.get("qty") or 1
                )
                if pid is not None:
                    cur.execute(
                        "UPDATE productos SET stock = MAX(0, stock - ?) WHERE id = ?",
                        (cant, pid),
                    )
        conn.commit()
    return True


def eliminar_producto(producto_id):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
        conn.commit()
        return cur.rowcount > 0


def delete_producto(producto_id):
    """Alias compatible para eliminar_producto."""
    return eliminar_producto(producto_id)


def get_productos_stock_bajo(limite=5):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM productos WHERE stock <= ? ORDER BY stock ASC, nombre ASC",
            (int(limite),),
        )
        return [_normalizar_producto(f) for f in cur.fetchall()]


# ==============================================================================
# VENTAS Y COBROS
# ==============================================================================
def _normalizar_venta(fila):
    v = ResumenDict(fila)
    metodo = (
        str(
            v.get("metodo_pago")
            or v.get("metodo")
            or v.get("forma_pago")
            or v.get("tipo_pago")
            or "Efectivo"
        ).strip()
        or "Efectivo"
    )
    v["metodo_pago"] = metodo
    v["metodo"] = metodo
    v["forma_pago"] = metodo
    v["tipo_pago"] = metodo
    total_val = float(v.get("total") or v.get("monto_total") or v.get("monto") or 0.0)
    v["total"] = total_val
    v["monto_total"] = total_val
    recibido_val = float(v.get("monto_recibido") or v.get("recibido") or total_val)
    v["monto_recibido"] = recibido_val
    v["recibido"] = recibido_val
    fecha_raw = str(v.get("fecha") or "").strip()
    v["fecha"] = FechaStr(fecha_raw)
    dt = _parsear_datetime_registro(fecha_raw)
    if dt is not None:
        v["fecha_obj"] = dt
        v["fecha_dt"] = dt
    return v


def registrar_venta(*args, **kwargs):
    """Guarda la venta, su detalle y descuenta stock sin importar el orden ni el esquema previo."""
    fuente_items = None
    numeros = []
    textos = []

    for arg in args:
        if arg is None:
            continue
        if isinstance(arg, dict):
            if "total" in arg and any(
                k in arg for k in ("items", "carrito", "productos", "detalles")
            ):
                kwargs = {**arg, **kwargs}
            else:
                fuente_items = arg
        elif isinstance(arg, (list, tuple)):
            fuente_items = arg
        elif isinstance(arg, (int, float)) and not isinstance(arg, bool):
            numeros.append(float(arg))
        elif isinstance(arg, str):
            textos.append(arg.strip())

    if fuente_items is None:
        fuente_items = (
            kwargs.get("items")
            or kwargs.get("carrito")
            or kwargs.get("productos")
            or kwargs.get("detalles")
            or kwargs.get("articulos")
            or []
        )

    lista_items = (
        list(fuente_items.values())
        if isinstance(fuente_items, dict)
        else list(fuente_items)
    )

    total = kwargs.get("total", kwargs.get("monto_total"))
    if total is None:
        total = numeros[0] if len(numeros) >= 1 else 0.0

    monto_recibido = kwargs.get(
        "monto_recibido",
        kwargs.get("efectivo_recibido", kwargs.get("recibido", kwargs.get("pago"))),
    )
    if monto_recibido is None:
        monto_recibido = numeros[1] if len(numeros) >= 2 else total

    cambio = kwargs.get("cambio", kwargs.get("vuelto"))
    if cambio is None:
        cambio = numeros[2] if len(numeros) >= 3 else 0.0

    metodo_pago = kwargs.get(
        "metodo_pago", kwargs.get("metodo", kwargs.get("forma_pago"))
    )
    usuario = kwargs.get("usuario", kwargs.get("cajero", kwargs.get("vendedor")))
    comprobante = str(
        kwargs.get("comprobante") or kwargs.get("referencia") or ""
    ).strip()
    comprobante_img = str(
        kwargs.get("comprobante_img") or kwargs.get("imagen_comprobante") or ""
    ).strip()

    metodos_conocidos = ("efectivo", "transfer", "tarjet", "deuna", "credito", "debito")
    for txt in textos:
        if not txt:
            continue
        if metodo_pago is None and any(m in txt.lower() for m in metodos_conocidos):
            metodo_pago = txt
        elif usuario is None:
            usuario = txt

    metodo_final = str(metodo_pago or "Efectivo").strip() or "Efectivo"
    usuario_final = str(usuario or "Admin").strip() or "Admin"
    total_final = round(float(total or 0.0), 2)
    recibido_final = round(float(monto_recibido or total_final or 0.0), 2)
    cambio_final = round(float(cambio or 0.0), 2)
    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        cur = conn.cursor()
        mapa_venta = {
            "fecha": fecha_actual,
            "total": total_final,
            "monto_total": total_final,
            "metodo_pago": metodo_final,
            "metodo": metodo_final,
            "forma_pago": metodo_final,
            "monto_recibido": recibido_final,
            "recibido": recibido_final,
            "pago": recibido_final,
            "cambio": cambio_final,
            "vuelto": cambio_final,
            "comprobante": comprobante,
            "comprobante_img": comprobante_img,
            "usuario": usuario_final,
            "cajero": usuario_final,
            "vendedor": usuario_final,
        }
        venta_id = _insertar_fila_segura(cur, "ventas", mapa_venta)

        for item in lista_items:
            if not isinstance(item, dict):
                continue
            pid = item.get("id") or item.get("producto_id") or item.get("product_id")
            nombre = (
                item.get("nombre")
                or item.get("nombre_producto")
                or item.get("producto")
                or item.get("name")
                or "Producto"
            )
            cant = int(item.get("cantidad") or item.get("cant") or item.get("qty") or 1)
            precio_u = float(
                item.get("precio_venta")
                or item.get("precio")
                or item.get("precio_unitario")
                or item.get("price")
                or 0.0
            )
            subtotal = round(float(item.get("subtotal") or (cant * precio_u)), 2)

            mapa_detalle = {
                "venta_id": venta_id,
                "producto_id": pid,
                "nombre_producto": str(nombre),
                "producto": str(nombre),
                "cantidad": cant,
                "precio_unitario": precio_u,
                "precio": precio_u,
                "subtotal": subtotal,
            }
            _insertar_fila_segura(cur, "detalle_ventas", mapa_detalle)

            if pid is not None:
                cur.execute(
                    "UPDATE productos SET stock = MAX(0, stock - ?) WHERE id = ?",
                    (cant, pid),
                )

        conn.commit()
        return venta_id


def insert_venta(*args, **kwargs):
    """Alias compatible para registrar_venta desde checkout.py."""
    return registrar_venta(*args, **kwargs)


def get_ventas(limite=100):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM ventas ORDER BY id DESC LIMIT ?", (int(limite),)
        )
        return [_normalizar_venta(f) for f in cur.fetchall()]


def get_ventas_hoy():
    hoy = datetime.now().date()
    resultados = []
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM ventas ORDER BY id DESC")
        for fila in cur.fetchall():
            v = _normalizar_venta(fila)
            fecha_reg = _parsear_fecha_registro(v.get("fecha", ""))
            if fecha_reg == hoy:
                resultados.append(v)
    return ListaHoy(resultados, campo_suma="total")


def get_detalle_venta(venta_id):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM detalle_ventas WHERE venta_id = ? ORDER BY id ASC",
            (venta_id,),
        )
        return [ResumenDict(f) for f in cur.fetchall()]


# ==============================================================================
# GASTOS Y EGRESOS
# ==============================================================================
def _normalizar_gasto(fila):
    g = ResumenDict(fila)
    g["monto"] = float(g.get("monto") or 0.0)
    g["categoria"] = g.get("categoria") or "General"
    g["metodo_pago"] = g.get("metodo_pago") or "Efectivo"
    fecha_raw = str(g.get("fecha") or "").strip()
    g["fecha"] = FechaStr(fecha_raw)
    return g


def registrar_gasto(
    descripcion, monto=0.0, categoria="General", metodo_pago="Efectivo", usuario="Admin"
):
    if isinstance(descripcion, dict):
        d = descripcion
        descripcion = d.get("descripcion", "Gasto")
        monto = d.get("monto", 0.0)
        categoria = d.get("categoria", "General")
        metodo_pago = d.get("metodo_pago", "Efectivo")
        usuario = d.get("usuario", "Admin")

    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        cur = conn.cursor()
        mapa = {
            "fecha": fecha_actual,
            "descripcion": str(descripcion).strip() or "Gasto operativo",
            "categoria": str(categoria or "General").strip(),
            "metodo_pago": str(metodo_pago or "Efectivo").strip(),
            "monto": round(float(monto or 0.0), 2),
            "usuario": str(usuario or "Admin").strip(),
        }
        gid = _insertar_fila_segura(cur, "gastos", mapa)
        conn.commit()
        return gid


def agregar_gasto(*args, **kwargs):
    return registrar_gasto(*args, **kwargs)


def insert_gasto(*args, **kwargs):
    return registrar_gasto(*args, **kwargs)


def get_gastos(limite=100):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM gastos ORDER BY id DESC LIMIT ?", (int(limite),))
        return [_normalizar_gasto(f) for f in cur.fetchall()]


def get_gastos_hoy():
    hoy = datetime.now().date()
    resultados = []
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM gastos ORDER BY id DESC")
        for fila in cur.fetchall():
            g = _normalizar_gasto(fila)
            fecha_reg = _parsear_fecha_registro(g.get("fecha", ""))
            if fecha_reg == hoy:
                resultados.append(g)
    return ListaHoy(resultados, campo_suma="monto")


def eliminar_gasto(gasto_id):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM gastos WHERE id = ?", (gasto_id,))
        conn.commit()
        return cur.rowcount > 0


# ==============================================================================
# CIERRES DE CAJA, DASHBOARD Y REPORTES POR PERIODO
# ==============================================================================
def registrar_cierre_caja(**kwargs):
    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    base = float(kwargs.get("base_inicial") or kwargs.get("monto_inicial") or 0.0)
    v_efec = float(kwargs.get("ventas_efectivo") or 0.0)
    v_transf = float(kwargs.get("ventas_transferencia") or 0.0)
    v_tarj = float(kwargs.get("ventas_tarjeta") or 0.0)
    tot_v = float(kwargs.get("total_ventas") or (v_efec + v_transf + v_tarj))
    gastos = float(kwargs.get("gastos_totales") or kwargs.get("total_gastos") or 0.0)
    efec_c = float(kwargs.get("efectivo_contado") or kwargs.get("monto_contado") or 0.0)
    transf_c = float(kwargs.get("transferencia_contada") or 0.0)
    dif = float(kwargs.get("diferencia") or 0.0)
    obs = str(kwargs.get("observaciones") or "").strip()
    usuario = str(kwargs.get("usuario") or "Admin").strip()

    with get_connection() as conn:
        cur = conn.cursor()
        mapa = {
            "fecha": fecha_actual,
            "base_inicial": round(base, 2),
            "monto_inicial": round(base, 2),
            "total_ventas": round(tot_v, 2),
            "ventas_efectivo": round(v_efec, 2),
            "ventas_transferencia": round(v_transf, 2),
            "ventas_tarjeta": round(v_tarj, 2),
            "gastos_totales": round(gastos, 2),
            "total_gastos": round(gastos, 2),
            "saldo_esperado": round(base + v_efec + v_transf - gastos, 2),
            "efectivo_contado": round(efec_c, 2),
            "transferencia_contada": round(transf_c, 2),
            "monto_contado": round(efec_c + transf_c, 2),
            "diferencia": round(dif, 2),
            "usuario": usuario,
            "observaciones": obs,
        }
        cid = _insertar_fila_segura(cur, "cierres_caja", mapa)
        conn.commit()
        return cid


def get_cierres_caja(limite=50):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM cierres_caja ORDER BY id DESC LIMIT ?", (int(limite),)
        )
        return [ResumenDict(f) for f in cur.fetchall()]


def get_resumen_hoy(limite_stock=5, **kwargs):
    limite = int(limite_stock or 5)
    ventas_hoy = get_ventas_hoy()
    gastos_hoy = get_gastos_hoy()
    productos = get_productos()
    bajos = [p for p in productos if int(p.get("stock") or 0) <= limite]

    total_ventas = sum(float(v.get("total", 0.0) or 0.0) for v in ventas_hoy)
    total_efec = sum(
        float(v.get("total", 0.0) or 0.0)
        for v in ventas_hoy
        if "efectivo" in str(v.get("metodo_pago", "Efectivo")).lower()
    )
    total_transf = sum(
        float(v.get("total", 0.0) or 0.0)
        for v in ventas_hoy
        if "transf" in str(v.get("metodo_pago", "")).lower()
    )
    total_gastos = sum(float(g.get("monto", 0.0) or 0.0) for g in gastos_hoy)

    return ResumenDict(
        {
            "total_hoy": round(total_ventas, 2),
            "ventas_hoy": round(total_ventas, 2),
            "total_ventas": round(total_ventas, 2),
            "tickets_hoy": len(ventas_hoy),
            "num_tickets": len(ventas_hoy),
            "efectivo_hoy": round(total_efec, 2),
            "transferencias_hoy": round(total_transf, 2),
            "gastos_hoy": round(total_gastos, 2),
            "total_gastos": round(total_gastos, 2),
            "utilidad_hoy": round(total_ventas - total_gastos, 2),
            "total_productos": len(productos),
            "stock_bajo_count": len(bajos),
            "alertas_stock": bajos,
            "ultimas_ventas": list(ventas_hoy[:10]),
        }
    )


def get_dashboard_resumen(limite_stock=5, **kwargs):
    """Devuelve el resumen completo del día con tipos exactos (números vs listas) para dashboard.py."""
    res = get_resumen_hoy(limite_stock=limite_stock, **kwargs)
    ventas_con_detalle = []

    for v in res.get("ultimas_ventas", []):
        v_item = ResumenDict(v)
        detalles = get_detalle_venta(v_item.get("id"))
        v_item["detalles"] = detalles
        v_item["items"] = detalles
        resumen_txt = ", ".join(
            f"{d.get('cantidad', 1)}x {d.get('nombre_producto', 'Producto')}"
            for d in detalles
        )
        v_item["resumen_productos"] = resumen_txt or "Venta general"
        ventas_con_detalle.append(v_item)

    bajos = res.get("alertas_stock", [])
    cant_bajos = len(bajos)
    total_prods = int(res.get("total_productos", 0) or 0)

    res["ultimas_ventas"] = ventas_con_detalle
    res["ventas_recientes"] = ventas_con_detalle
    res["lista_ventas"] = ventas_con_detalle
    res["alertas_stock"] = bajos
    res["productos_stock_bajo"] = bajos
    res["lista_stock_bajo"] = bajos

    res["stock_bajo"] = cant_bajos
    res["stock_bajo_count"] = cant_bajos
    res["cantidad_stock_bajo"] = cant_bajos
    res["productos"] = total_prods
    res["total_productos"] = total_prods
    res["productos_count"] = total_prods
    return res


def get_resumen_dashboard(limite_stock=5, **kwargs):
    return get_dashboard_resumen(limite_stock=limite_stock, **kwargs)


def get_resumen_cierre(**kwargs):
    """Alias de resumen del día para la vista de cierre de caja."""
    return get_dashboard_resumen(**kwargs)


def get_reporte_periodo(periodo="diario", fecha_inicio=None, fecha_fin=None, **kwargs):
    """Devuelve ventas, gastos, productos vendidos y totales filtrados por periodo."""
    hoy = datetime.now().date()
    p_str = str(periodo or "diario").strip().lower()

    if fecha_inicio is not None and fecha_fin is not None:
        inicio = _parsear_fecha_registro(fecha_inicio) or hoy
        fin = _parsear_fecha_registro(fecha_fin) or hoy
    elif "seman" in p_str or "7" in p_str:
        inicio = hoy - timedelta(days=6)
        fin = hoy
    elif "mens" in p_str or "mes" in p_str or "30" in p_str:
        inicio = hoy.replace(day=1)
        fin = hoy
    else:
        inicio = hoy
        fin = hoy

    ventas_filtradas = []
    filas_productos = []

    for v in get_ventas(limite=2000):
        dt = _parsear_datetime_registro(v.get("fecha", ""))
        if dt is not None and inicio <= dt.date() <= fin:
            v_item = ResumenDict(v)
            v_item["fecha"] = FechaStr(dt.strftime("%Y-%m-%d %H:%M:%S"))
            detalles = get_detalle_venta(v_item.get("id"))
            v_item["detalles"] = detalles
            v_item["items"] = detalles
            v_item["resumen_productos"] = (
                ", ".join(
                    f"{d.get('cantidad', 1)}x {d.get('nombre_producto', 'Producto')}"
                    for d in detalles
                )
                or "Venta general"
            )
            ventas_filtradas.append(v_item)

            if detalles:
                for d in detalles:
                    filas_productos.append(
                        {
                            "ticket_id": v_item.get("id", 0),
                            "fecha": dt.strftime("%d/%m/%Y"),
                            "hora": dt.strftime("%I:%M %p"),
                            "producto": d.get("nombre_producto", "Producto"),
                            "cantidad": int(d.get("cantidad", 1) or 1),
                            "precio_unitario": float(
                                d.get("precio_unitario", 0.0) or 0.0
                            ),
                            "metodo_pago": v_item.get("metodo_pago", "Efectivo"),
                            "comprobante": v_item.get("comprobante", ""),
                        }
                    )
            else:
                filas_productos.append(
                    {
                        "ticket_id": v_item.get("id", 0),
                        "fecha": dt.strftime("%d/%m/%Y"),
                        "hora": dt.strftime("%I:%M %p"),
                        "producto": "Venta en mostrador",
                        "cantidad": 1,
                        "precio_unitario": float(v_item.get("total", 0.0) or 0.0),
                        "metodo_pago": v_item.get("metodo_pago", "Efectivo"),
                        "comprobante": v_item.get("comprobante", ""),
                    }
                )

    gastos_filtrados = []
    for g in get_gastos(limite=2000):
        dt_g = _parsear_datetime_registro(g.get("fecha", ""))
        if dt_g is not None and inicio <= dt_g.date() <= fin:
            g_item = ResumenDict(g)
            g_item["fecha"] = FechaStr(dt_g.strftime("%Y-%m-%d %H:%M:%S"))
            gastos_filtrados.append(g_item)

    total_ventas = round(
        sum(float(v.get("total", 0.0) or 0.0) for v in ventas_filtradas), 2
    )
    total_efectivo = round(
        sum(
            float(v.get("total", 0.0) or 0.0)
            for v in ventas_filtradas
            if "efectivo" in str(v.get("metodo_pago", "Efectivo")).lower()
        ),
        2,
    )
    total_transferencia = round(
        sum(
            float(v.get("total", 0.0) or 0.0)
            for v in ventas_filtradas
            if "transf" in str(v.get("metodo_pago", "")).lower()
        ),
        2,
    )
    total_tarjeta = round(
        sum(
            float(v.get("total", 0.0) or 0.0)
            for v in ventas_filtradas
            if "tarjet" in str(v.get("metodo_pago", "")).lower()
        ),
        2,
    )
    total_gastos = round(
        sum(float(g.get("monto", 0.0) or 0.0) for g in gastos_filtrados), 2
    )
    balance = round(total_ventas - total_gastos, 2)

    return ResumenDict(
        {
            "periodo": p_str,
            "fecha_inicio": inicio.strftime("%Y-%m-%d"),
            "fecha_fin": fin.strftime("%Y-%m-%d"),
            "total_ventas": total_ventas,
            "ventas_total": total_ventas,
            "ventas_hoy": total_ventas,
            "cantidad_ventas": len(ventas_filtradas),
            "num_ventas": len(ventas_filtradas),
            "tickets": len(ventas_filtradas),
            "total_efectivo": total_efectivo,
            "ventas_efectivo": total_efectivo,
            "efectivo": total_efectivo,
            "total_transferencia": total_transferencia,
            "ventas_transferencia": total_transferencia,
            "transferencia": total_transferencia,
            "total_tarjeta": total_tarjeta,
            "ventas_tarjeta": total_tarjeta,
            "total_gastos": total_gastos,
            "gastos_periodo": total_gastos,
            "gastos_total": total_gastos,
            "gastos": total_gastos,
            "balance_neto": balance,
            "balance": balance,
            "utilidad": balance,
            "ventas": ventas_filtradas,
            "lista_ventas": ventas_filtradas,
            "lista_gastos": gastos_filtrados,
            "gastos_lista": gastos_filtrados,
            "filas_productos": filas_productos,
        }
    )


def get_reportes_periodo(*args, **kwargs):
    """Alias plural para get_reporte_periodo."""
    return get_reporte_periodo(*args, **kwargs)


def get_reportes_resumen(dias=30, **kwargs):
    """Alias de métricas para reportes."""
    return get_dashboard_resumen(**kwargs)
def get_tema(defecto="claro"):
    """Devuelve 'claro' u 'oscuro' desde la tabla configuracion."""
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT valor FROM configuracion WHERE clave = 'tema'")
            fila = cur.fetchone()
            if fila and fila["valor"] in ("claro", "oscuro"):
                return fila["valor"]
    except Exception:
        pass
    return defecto if defecto in ("claro", "oscuro") else "claro"


def set_tema(tema):
    """Guarda 'claro' u 'oscuro' en la tabla configuracion."""
    valor = "oscuro" if str(tema).strip().lower() == "oscuro" else "claro"
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO configuracion (clave, valor) VALUES ('tema', ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor
            """,
            (valor,),
        )
        conn.commit()
    return valor
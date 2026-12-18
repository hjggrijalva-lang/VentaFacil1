import os
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel, MDIcon
from kivymd.uix.button import MDFillRoundFlatButton, MDRoundFlatButton, MDIconButton
from kivymd.uix.textfield import MDTextField
from kivymd.uix.dialog import MDDialog
from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.image import Image, AsyncImage
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.app import App
from kivy.metrics import dp
import database
from theme_utils import get_paleta

try:
    import mobile_utils
except ImportError:
    mobile_utils = None


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOTE_RENDER = 12

CYAN_TECH = (0.020, 0.520, 0.800, 1)
CYAN_SOFT = (0.910, 0.965, 1.0, 1)
CYAN_SOFT_DARK = (0.08, 0.20, 0.30, 1)
AMBER_TECH = (0.880, 0.450, 0.050, 1)
AMBER_SOFT = (1.0, 0.950, 0.890, 1)
AMBER_SOFT_DARK = (0.28, 0.18, 0.06, 1)

ICONOS_CATEGORIA = {
    "granos": "food-variant",
    "cereal": "food-variant",
    "arroz": "food-variant",
    "azucar": "spoon-sugar",
    "azúcar": "spoon-sugar",
    "lácteo": "egg-outline",
    "lacteo": "egg-outline",
    "huevo": "egg-outline",
    "bebida": "bottle-soda-classic-outline",
    "refresco": "bottle-soda-classic-outline",
    "gaseosa": "bottle-soda-classic-outline",
    "jugo": "cup-water",
    "aceite": "bottle-tonic-outline",
    "condimento": "bottle-tonic-outline",
    "enlatado": "package-variant-closed",
    "conserva": "package-variant-closed",
    "panad": "bread-slice-outline",
    "galleta": "cookie-outline",
    "snack": "cookie-outline",
    "golosina": "candy-outline",
    "helado": "ice-cream",
    "milkshake": "cup-outline",
    "batido": "cup-outline",
    "postre": "ice-cream",
    "embutido": "food-steak",
    "carne": "food-steak",
    "fruta": "food-apple-outline",
    "verdura": "food-apple-outline",
    "limpieza": "spray-bottle",
    "aseo": "hand-wash-outline",
    "mascota": "paw-outline",
}


class POSScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.all_products = []
        self.cart = {}
        self.carrito = self.cart
        self.total = 0.0
        self.total_venta = 0.0
        self.dialog = None
        self._alertas_actuales = []
        self._categoria_activa = "Todas"

        self._necesita_recarga = True
        self._ultima_firma_catalogo = None
        self._evento_carga = None
        self._evento_lote = None
        self._cola_render = []
        self._modo_movil_actual = None

        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box = MDBoxLayout(orientation="vertical", md_bg_color=p["bg_canvas"])

        # ---------------------------------------------------------
        # 1. BARRA SUPERIOR COMPACTA CON NOTIFICACIONES DE STOCK
        # ---------------------------------------------------------
        self.header_box = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(62),
            padding=[dp(8), dp(8), dp(12), dp(8)],
            spacing=dp(4),
            md_bg_color=p["card_surface"],
        )
        self.btn_back = MDIconButton(
            icon="arrow-left",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.volver_atras(),
        )

        title_box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(2),
            pos_hint={"center_y": 0.5},
        )
        self.lbl_pos_titulo = MDLabel(
            text="Punto de Venta",
            font_style="H6",
            bold=True,
            shorten=True,
            shorten_from="right",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
        )
        self.lbl_operador = MDLabel(
            text="Operador en turno",
            font_style="Caption",
            shorten=True,
            shorten_from="right",
            theme_text_color="Custom",
            text_color=p["text_muted"],
        )
        title_box.add_widget(self.lbl_pos_titulo)
        title_box.add_widget(self.lbl_operador)

        bell_wrapper = FloatLayout(
            size_hint=(None, None),
            size=(dp(44), dp(44)),
            pos_hint={"center_y": 0.5},
        )
        self.btn_bell = MDIconButton(
            icon="bell-outline",
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            pos_hint={"center_x": 0.5, "center_y": 0.5},
            on_release=lambda x: self.mostrar_dialogo_alertas(),
        )
        self.badge_card = MDCard(
            size_hint=(None, None),
            size=(dp(19), dp(19)),
            radius=[dp(9.5)],
            elevation=0,
            padding=[0, 0, 0, 0],
            md_bg_color=p["coral_alert"],
            pos_hint={"right": 0.95, "top": 0.93},
            opacity=0,
        )
        self.lbl_badge_alertas = MDLabel(
            text="0",
            font_size="10sp",
            bold=True,
            halign="center",
            valign="center",
            theme_text_color="Custom",
            text_color=(1, 1, 1, 1),
        )
        self.badge_card.add_widget(self.lbl_badge_alertas)
        bell_wrapper.add_widget(self.btn_bell)
        bell_wrapper.add_widget(self.badge_card)

        self.btn_tema = MDIconButton(
            icon="white-balance-sunny" if es_oscuro else "weather-night",
            icon_size="20sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._alternar_tema(),
        )

        self.btn_cierre = MDRoundFlatButton(
            text="Cierre",
            font_size="12sp",
            line_color=p["border_subtle"],
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.ir_a_cierre_caja(),
        )

        self.btn_clear_order = MDIconButton(
            icon="trash-can-outline",
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.confirmar_limpiar_carrito(),
        )

        self.header_box.add_widget(self.btn_back)
        self.header_box.add_widget(title_box)
        self.header_box.add_widget(bell_wrapper)
        self.header_box.add_widget(self.btn_tema)
        self.header_box.add_widget(self.btn_cierre)
        self.header_box.add_widget(self.btn_clear_order)
        self.root_box.add_widget(self.header_box)

        # ---------------------------------------------------------
        # BANNER DE NOTIFICACIONES DE INVENTARIO EN TURNO
        # ---------------------------------------------------------
        self.banner_alertas = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=0,
            opacity=0,
            disabled=True,
            padding=[dp(14), 0, dp(14), 0],
            spacing=dp(8),
            radius=[0],
            elevation=0,
            md_bg_color=p["coral_soft"],
            on_release=lambda x: self.mostrar_dialogo_alertas(),
        )
        self.icon_banner_bell = MDIcon(
            icon="bell-ring-outline",
            size_hint_x=None,
            width=dp(18),
            font_size="17sp",
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            pos_hint={"center_y": 0.5},
        )
        self.lbl_banner_alertas = MDLabel(
            text="",
            font_style="Caption",
            bold=True,
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            shorten=True,
            shorten_from="right",
            pos_hint={"center_y": 0.5},
        )
        self.icon_banner_chev = MDIcon(
            icon="chevron-right",
            size_hint_x=None,
            width=dp(18),
            font_size="18sp",
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            pos_hint={"center_y": 0.5},
        )
        self.banner_alertas.add_widget(self.icon_banner_bell)
        self.banner_alertas.add_widget(self.lbl_banner_alertas)
        self.banner_alertas.add_widget(self.icon_banner_chev)
        self.root_box.add_widget(self.banner_alertas)

        # ---------------------------------------------------------
        # 2. CUERPO RESPONSIVO
        # ---------------------------------------------------------
        self.main_content = MDBoxLayout(
            orientation="vertical",
            padding=[dp(12), dp(10), dp(12), dp(12)],
            spacing=dp(12),
        )

        # --- PANEL CATÁLOGO ---
        self.left_panel = MDBoxLayout(
            orientation="vertical",
            spacing=dp(8),
        )

        self.search_field = MDTextField(
            hint_text="Buscar producto por nombre o categoría...",
            mode="round",
            icon_left="magnify",
            size_hint_y=None,
            height=dp(44),
            fill_color_normal=p["card_surface"],
        )
        self.search_field.bind(text=self.filtrar_productos)
        self.left_panel.add_widget(self.search_field)

        cats_scroll = MDScrollView(
            do_scroll_x=True,
            do_scroll_y=False,
            size_hint_y=None,
            height=dp(36),
            bar_width=0,
        )
        self.cats_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint_x=None,
            padding=[dp(2), dp(2), dp(2), dp(2)],
        )
        self.cats_row.bind(minimum_width=self.cats_row.setter("width"))
        cats_scroll.add_widget(self.cats_row)
        self.left_panel.add_widget(cats_scroll)

        catalog_scroll = MDScrollView(
            do_scroll_x=False, do_scroll_y=True, scroll_timeout=60
        )
        self.products_grid = MDGridLayout(
            cols=2,
            spacing=dp(10),
            padding=[dp(2), dp(2), dp(2), dp(10)],
            size_hint_y=None,
        )
        self.products_grid.bind(minimum_height=self.products_grid.setter("height"))
        catalog_scroll.add_widget(self.products_grid)
        self.left_panel.add_widget(catalog_scroll)

        # --- PANEL ORDEN ACTUAL ---
        self.right_card = MDCard(
            orientation="vertical",
            padding=[dp(12), dp(12), dp(12), dp(12)],
            spacing=dp(8),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
        )

        order_top = MDBoxLayout(
            orientation="horizontal", size_hint_y=None, height=dp(26)
        )
        self.lbl_orden_titulo = MDLabel(
            text="Orden Actual",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
        )
        self.lbl_items_count = MDLabel(
            text="0 art.",
            font_style="Caption",
            bold=True,
            halign="right",
            theme_text_color="Custom",
            text_color=p["text_muted"],
        )
        order_top.add_widget(self.lbl_orden_titulo)
        order_top.add_widget(self.lbl_items_count)
        self.right_card.add_widget(order_top)

        self.order_scroll = MDScrollView(
            do_scroll_x=False, do_scroll_y=True, scroll_timeout=60
        )
        self.order_list = MDBoxLayout(
            orientation="vertical",
            spacing=dp(6),
            size_hint_y=None,
            padding=[0, dp(2), 0, dp(2)],
        )
        self.order_list.bind(minimum_height=self.order_list.setter("height"))
        self.order_scroll.add_widget(self.order_list)
        self.right_card.add_widget(self.order_scroll)

        self.divider_orden = MDBoxLayout(
            size_hint_y=None, height=dp(1), md_bg_color=p["border_subtle"]
        )
        self.right_card.add_widget(self.divider_orden)

        bottom_pay_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(48),
        )
        total_box = MDBoxLayout(orientation="vertical", size_hint_x=0.40)
        self.lbl_total_etiqueta = MDLabel(
            text="Total a Pagar:",
            font_style="Caption",
            shorten=True,
            shorten_from="right",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(16),
        )
        self.lbl_total = MDLabel(
            text="$0.00",
            font_style="H5",
            bold=True,
            shorten=True,
            shorten_from="right",
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
            size_hint_y=None,
            height=dp(30),
        )
        total_box.add_widget(self.lbl_total_etiqueta)
        total_box.add_widget(self.lbl_total)

        self.btn_cobrar = MDFillRoundFlatButton(
            text="Cobrar Venta",
            icon="cash-register",
            font_size="13.5sp",
            size_hint=(0.60, None),
            height=dp(44),
            md_bg_color=p["emerald_brand"],
            text_color=(1, 1, 1, 1),
            pos_hint={"center_y": 0.5},
            on_release=self.ir_a_cobrar,
        )
        bottom_pay_row.add_widget(total_box)
        bottom_pay_row.add_widget(self.btn_cobrar)
        self.right_card.add_widget(bottom_pay_row)

        self.main_content.add_widget(self.left_panel)
        self.main_content.add_widget(self.right_card)
        self.root_box.add_widget(self.main_content)
        self.add_widget(self.root_box)

        Window.bind(width=self._adaptar_layout)
        self._adaptar_layout()
        self.actualizar_carrito_ui()

    def _alternar_tema(self):
        app = App.get_running_app()
        if app and hasattr(app, "alternar_tema"):
            app.alternar_tema()
        else:
            self.aplicar_tema()

    def aplicar_tema(self):
        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box.md_bg_color = p["bg_canvas"]
        self.header_box.md_bg_color = p["card_surface"]
        self.btn_back.text_color = p["navy_brand"]
        self.lbl_pos_titulo.text_color = p["navy_brand"]
        self.lbl_operador.text_color = p["text_muted"]
        self.btn_bell.text_color = p["coral_alert"]
        self.badge_card.md_bg_color = p["coral_alert"]
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]
        self.btn_cierre.line_color = p["border_subtle"]
        self.btn_cierre.text_color = p["navy_brand"]
        self.btn_clear_order.text_color = p["coral_alert"]

        self.banner_alertas.md_bg_color = p["coral_soft"]
        self.icon_banner_bell.text_color = p["coral_alert"]
        self.lbl_banner_alertas.text_color = p["coral_alert"]
        self.icon_banner_chev.text_color = p["coral_alert"]

        self.search_field.fill_color_normal = p["card_surface"]

        self.right_card.md_bg_color = p["card_surface"]
        self.right_card.line_color = p["border_subtle"]
        self.lbl_orden_titulo.text_color = p["navy_brand"]
        self.lbl_items_count.text_color = p["text_muted"]
        self.divider_orden.md_bg_color = p["border_subtle"]
        self.lbl_total_etiqueta.text_color = p["text_muted"]
        self.lbl_total.text_color = p["emerald_brand"]
        self.btn_cobrar.md_bg_color = p["emerald_brand"]

        self._construir_chips_categorias()
        if self.all_products:
            self.filtrar_productos()
        self.actualizar_carrito_ui()

    def _es_pantalla_movil(self):
        if mobile_utils and hasattr(mobile_utils, "es_pantalla_movil"):
            return mobile_utils.es_pantalla_movil()
        return Window.width < dp(760)

    def _adaptar_layout(self, *args):
        es_movil = self._es_pantalla_movil()
        if es_movil == self._modo_movil_actual:
            return
        self._modo_movil_actual = es_movil

        if es_movil:
            self.main_content.orientation = "vertical"
            self.left_panel.size_hint = (1, 0.56)
            self.right_card.size_hint = (1, 0.44)
            self.products_grid.cols = 2
        else:
            self.main_content.orientation = "horizontal"
            self.left_panel.size_hint = (0.61, 1)
            self.right_card.size_hint = (0.39, 1)
            self.products_grid.cols = 3

        if not self.cart:
            self.actualizar_carrito_ui()

    def invalidar_cache(self):
        self._necesita_recarga = True

    def on_pre_enter(self, *args):
        self.aplicar_tema()
        self._adaptar_layout()
        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None
        if usuario:
            rol_etiqueta = "Cajero" if usuario.get("rol") == "cajero" else "Administrador"
            self.lbl_operador.text = f"{usuario.get('nombre', 'Usuario')} • {rol_etiqueta}"
            self.btn_back.icon = (
                "logout" if usuario.get("rol") == "cajero" else "arrow-left"
            )
        else:
            self.lbl_operador.text = "Operador • Admin"
            self.btn_back.icon = "arrow-left"

        if self._necesita_recarga or not self.all_products:
            if self._evento_carga:
                self._evento_carga.cancel()
            self._evento_carga = Clock.schedule_once(self._cargar_catalogo_diferido, 0)
        else:
            self._actualizar_notificaciones_stock()

    def _cargar_catalogo_diferido(self, dt):
        self._evento_carga = None
        try:
            self.cargar_productos()
            self._necesita_recarga = False
        except Exception as e:
            self._mostrar_alerta("Error en catálogo", f"No se pudo cargar productos: {e}")

    def cargar_productos(self, forzar=False):
        nuevos_productos = database.get_productos() or []
        nueva_firma = tuple(
            (
                p.get("id"),
                p.get("nombre"),
                p.get("categoria"),
                p.get("precio_venta", p.get("precio")),
                p.get("stock"),
                p.get("imagen"),
            )
            for p in nuevos_productos
        )

        self.all_products = nuevos_productos
        self._actualizar_notificaciones_stock()
        self._construir_chips_categorias()

        if (
            not forzar
            and nueva_firma == self._ultima_firma_catalogo
            and self.products_grid.children
        ):
            return

        self._ultima_firma_catalogo = nueva_firma
        self.filtrar_productos()

    def _construir_chips_categorias(self):
        p = get_paleta()
        categorias_unicas = sorted(
            {
                str(prod.get("categoria") or "General").strip()
                for prod in self.all_products
                if str(prod.get("categoria") or "").strip()
            }
        )
        lista_cats = ["Todas"] + categorias_unicas
        if self._categoria_activa not in lista_cats:
            self._categoria_activa = "Todas"

        self.cats_row.clear_widgets()
        for cat in lista_cats:
            activa = cat == self._categoria_activa
            btn = MDFillRoundFlatButton(
                text=cat,
                font_size="11.5sp",
                size_hint=(None, None),
                height=dp(30),
                md_bg_color=p["emerald_brand"] if activa else p["card_surface"],
                text_color=(1, 1, 1, 1) if activa else p["navy_brand"],
                on_release=lambda x, c=cat: self._seleccionar_categoria(c),
            )
            self.cats_row.add_widget(btn)

    def _seleccionar_categoria(self, categoria):
        self._categoria_activa = categoria
        self._construir_chips_categorias()
        self.filtrar_productos()

    def _actualizar_notificaciones_stock(self):
        alertas = [p for p in self.all_products if int(p.get("stock", 0)) <= 5]
        alertas.sort(key=lambda item: int(item.get("stock", 0)))
        self._alertas_actuales = alertas

        cantidad = len(alertas)
        if cantidad > 0:
            self.lbl_badge_alertas.text = str(cantidad if cantidad <= 99 else "99+")
            self.badge_card.opacity = 1
            self.btn_bell.icon = "bell-ring-outline"
            agotados = sum(1 for a in alertas if int(a.get("stock", 0)) == 0)
            bajos = cantidad - agotados
            detalle = []
            if agotados:
                detalle.append(f"{agotados} agotado(s)")
            if bajos:
                detalle.append(f"{bajos} con stock bajo")
            self.lbl_banner_alertas.text = (
                f"Alertas de stock ({' • '.join(detalle)}) — Toca para revisar"
            )
            self.banner_alertas.height = dp(32)
            self.banner_alertas.opacity = 1
            self.banner_alertas.disabled = False
        else:
            self.lbl_badge_alertas.text = "0"
            self.badge_card.opacity = 0
            self.btn_bell.icon = "bell-outline"
            self.banner_alertas.height = 0
            self.banner_alertas.opacity = 0
            self.banner_alertas.disabled = True

    def mostrar_dialogo_alertas(self):
        p = get_paleta()
        if not self._alertas_actuales:
            self._mostrar_alerta(
                "Inventario al día",
                "Todos los productos tienen más de 5 unidades disponibles.",
            )
            return

        lineas = []
        for item in self._alertas_actuales:
            stock = int(item.get("stock", 0))
            estado = "AGOTADO" if stock == 0 else f"{stock} unid."
            lineas.append(f"• {item.get('nombre', 'Producto')} ({estado})")

        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None
        es_admin = not usuario or usuario.get("rol") != "cajero"

        if self.dialog:
            try:
                self.dialog.dismiss()
            except Exception:
                pass

        if es_admin:
            botones = [
                MDRoundFlatButton(
                    text="CERRAR",
                    on_release=lambda x: self.dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="IR A INVENTARIO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: (
                        self.dialog.dismiss(),
                        self._ir_a_inventario(),
                    ),
                ),
            ]
        else:
            botones = [
                MDFillRoundFlatButton(
                    text="ENTENDIDO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self.dialog.dismiss(),
                )
            ]

        self.dialog = MDDialog(
            title=f"Alertas de Stock ({len(self._alertas_actuales)})",
            text="\n".join(lineas),
            buttons=botones,
        )
        self.dialog.open()

    def _ir_a_inventario(self):
        if not self.manager:
            return
        if hasattr(self.manager, "ir_a"):
            self.manager.ir_a("inventory")
        else:
            self.manager.get_screen("inventory")
            self.manager.current = "inventory"

    def filtrar_productos(self, *args):
        query = self.search_field.text.strip().lower()
        cat_sel = self._categoria_activa

        filtrados = []
        for prod in self.all_products:
            cat_prod = str(prod.get("categoria") or "General").strip()
            if cat_sel != "Todas" and cat_prod.lower() != cat_sel.lower():
                continue
            if query:
                nom = str(prod.get("nombre", "")).lower()
                cod = str(prod.get("codigo", "")).lower()
                if (
                    query not in nom
                    and query not in cat_prod.lower()
                    and query not in cod
                ):
                    continue
            filtrados.append(prod)

        self._render_catalogo(filtrados)

    def _obtener_icono_respaldo(self, categoria, nombre=""):
        texto_busqueda = f"{categoria or ''} {nombre or ''}".lower()
        for clave, icono in ICONOS_CATEGORIA.items():
            if clave in texto_busqueda:
                return icono
        return "package-variant-closed"

    def _crear_widget_imagen(self, origen, size=None):
        if not origen:
            return None

        origen_str = str(origen).strip()
        extra_kwargs = {
            "pos_hint": {"center_x": 0.5, "center_y": 0.5},
            "fit_mode": "contain",
        }
        if size:
            extra_kwargs["size_hint"] = (None, None)
            extra_kwargs["size"] = size

        if origen_str.startswith(("http://", "https://")):
            return AsyncImage(source=origen_str, **extra_kwargs)

        nombre_archivo = os.path.basename(origen_str)
        posibles_rutas = [
            os.path.normpath(origen_str),
            os.path.join(BASE_DIR, os.path.normpath(origen_str)),
            os.path.join(BASE_DIR, "assets", nombre_archivo),
            os.path.join(BASE_DIR, "assets", "productos", nombre_archivo),
        ]

        ruta_valida = next((r for r in posibles_rutas if os.path.isfile(r)), None)
        if ruta_valida:
            return Image(source=ruta_valida, **extra_kwargs)

        return None

    def _crear_tarjeta_producto(self, prod):
        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"
        stock = int(prod.get("stock", 0))
        precio = float(prod.get("precio_venta", prod.get("precio", 0.0)))
        nombre_prod = str(prod.get("nombre", "Producto"))
        agotado = stock <= 0
        bajo = 0 < stock <= 5

        card_bg = (
            p["key_clear_bg"] if agotado else p["card_surface"]
        )
        card_border = (
            p["coral_border"] if agotado else p["border_subtle"]
        )

        card = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(156),
            padding=[dp(10), dp(8), dp(10), dp(10)],
            spacing=dp(4),
            radius=[dp(16)],
            elevation=0,
            ripple_behavior=not agotado,
            md_bg_color=card_bg,
            line_color=card_border,
            on_release=lambda x, item=prod: self.agregar_al_carrito(item),
        )

        top_row = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(22),
        )
        top_row.add_widget(MDBoxLayout())

        if agotado:
            pill_bg, pill_fg, pill_txt = p["coral_soft"], p["coral_alert"], "Agotado"
        elif bajo:
            pill_bg, pill_fg, pill_txt = (
                AMBER_SOFT_DARK if es_oscuro else AMBER_SOFT,
                AMBER_TECH,
                f"{stock} u.",
            )
        else:
            pill_bg, pill_fg, pill_txt = (
                p["emerald_soft"],
                p["emerald_brand"],
                f"{stock} u.",
            )

        stock_pill = MDCard(
            size_hint=(None, None),
            size=(dp(76), dp(20)),
            radius=[dp(10)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=pill_bg,
            pos_hint={"center_y": 0.5},
        )
        pill_center = AnchorLayout(anchor_x="center", anchor_y="center")
        pill_center.add_widget(
            MDLabel(
                text=pill_txt,
                font_size="10sp",
                bold=True,
                halign="center",
                valign="center",
                size_hint=(None, None),
                size=(dp(72), dp(18)),
                theme_text_color="Custom",
                text_color=pill_fg,
            )
        )
        stock_pill.add_widget(pill_center)
        top_row.add_widget(stock_pill)
        card.add_widget(top_row)

        media_box = MDCard(
            size_hint=(None, None),
            size=(dp(56), dp(56)),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["tab_shell_bg"] if agotado else p["bg_canvas"],
            pos_hint={"center_x": 0.5},
        )
        media_center = AnchorLayout(anchor_x="center", anchor_y="center")
        widget_img = self._crear_widget_imagen(
            prod.get("imagen", ""), size=(dp(48), dp(48))
        )
        if widget_img:
            if agotado:
                widget_img.opacity = 0.45
            media_center.add_widget(widget_img)
        else:
            media_center.add_widget(
                MDIcon(
                    icon=self._obtener_icono_respaldo(
                        prod.get("categoria"), nombre_prod
                    ),
                    halign="center",
                    valign="center",
                    font_size="28sp",
                    size_hint=(None, None),
                    size=(dp(32), dp(32)),
                    theme_text_color="Custom",
                    text_color=p["text_muted"] if agotado else p["navy_brand"],
                )
            )
        media_box.add_widget(media_center)
        card.add_widget(media_box)

        card.add_widget(
            MDLabel(
                text=nombre_prod,
                font_style="Subtitle2",
                bold=True,
                halign="center",
                shorten=True,
                shorten_from="right",
                theme_text_color="Custom",
                text_color=p["text_muted"] if agotado else p["navy_brand"],
                size_hint_y=None,
                height=dp(22),
            )
        )

        card.add_widget(
            MDLabel(
                text=f"${precio:.2f}",
                font_style="Subtitle1",
                bold=True,
                halign="center",
                theme_text_color="Custom",
                text_color=p["text_muted"] if agotado else p["emerald_brand"],
                size_hint_y=None,
                height=dp(22),
            )
        )
        return card

    def _render_catalogo(self, productos):
        p = get_paleta()
        if self._evento_lote:
            self._evento_lote.cancel()
            self._evento_lote = None

        self.products_grid.clear_widgets()

        if not productos:
            self.products_grid.add_widget(
                MDLabel(
                    text="No se encontraron productos en esta búsqueda.",
                    halign="center",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    size_hint_y=None,
                    height=dp(70),
                )
            )
            return

        self._cola_render = list(productos)
        self._procesar_lote_catalogo(0)

    def _procesar_lote_catalogo(self, dt):
        self._evento_lote = None
        lote = self._cola_render[:LOTE_RENDER]
        self._cola_render = self._cola_render[LOTE_RENDER:]

        for prod in lote:
            self.products_grid.add_widget(self._crear_tarjeta_producto(prod))

        if self._cola_render:
            self._evento_lote = Clock.schedule_once(
                self._procesar_lote_catalogo, 0.01
            )

    def agregar_al_carrito(self, prod):
        stock_disp = int(prod.get("stock", 0))
        nombre_prod = str(prod.get("nombre", "Producto"))
        if stock_disp <= 0:
            self._mostrar_alerta(
                "Sin Stock", f"El producto '{nombre_prod}' está agotado."
            )
            return

        pid = prod["id"]
        precio = float(prod.get("precio_venta", prod.get("precio", 0.0)))

        if pid in self.cart:
            if self.cart[pid]["cantidad"] >= stock_disp:
                self._mostrar_alerta(
                    "Stock Máximo",
                    f"Solo hay {stock_disp} unidad(es) disponible(s) de '{nombre_prod}'.",
                )
                return
            self.cart[pid]["cantidad"] += 1
        else:
            self.cart[pid] = {
                "id": pid,
                "nombre": nombre_prod,
                "precio": precio,
                "precio_venta": precio,
                "cantidad": 1,
                "stock": stock_disp,
                "imagen": prod.get("imagen", ""),
                "categoria": prod.get("categoria", "General"),
            }

        self.actualizar_carrito_ui()

    def cambiar_cantidad(self, pid, delta):
        if pid not in self.cart:
            return
        nueva_cant = self.cart[pid]["cantidad"] + delta
        if nueva_cant <= 0:
            del self.cart[pid]
        elif nueva_cant <= self.cart[pid]["stock"]:
            self.cart[pid]["cantidad"] = nueva_cant
        else:
            self._mostrar_alerta(
                "Stock Máximo",
                f"Solo hay {self.cart[pid]['stock']} unidad(es) disponible(s).",
            )
        self.actualizar_carrito_ui()

    def confirmar_limpiar_carrito(self):
        p = get_paleta()
        if not self.cart:
            return
        if len(self.cart) == 1:
            self.limpiar_carrito()
            return

        if self.dialog:
            try:
                self.dialog.dismiss()
            except Exception:
                pass
        self.dialog = MDDialog(
            title="Vaciar Orden Actual",
            text="¿Deseas quitar todos los productos de la orden en curso?",
            buttons=[
                MDRoundFlatButton(
                    text="CANCELAR",
                    on_release=lambda x: self.dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="VACIAR ORDEN",
                    md_bg_color=p["coral_alert"],
                    on_release=lambda x: (
                        self.dialog.dismiss(),
                        self.limpiar_carrito(),
                    ),
                ),
            ],
        )
        self.dialog.open()

    def limpiar_carrito(self):
        self.cart.clear()
        self.total = 0.0
        self.total_venta = 0.0
        self.actualizar_carrito_ui()

    def actualizar_carrito_ui(self):
        p = get_paleta()
        self.order_list.clear_widgets()

        if not self.cart:
            self.total = 0.0
            self.total_venta = 0.0
            self.lbl_total.text = "$0.00"
            self.lbl_items_count.text = "0 art."
            self.order_list.add_widget(
                MDLabel(
                    text="Toca un producto para agregarlo a la orden.",
                    halign="center",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    size_hint_y=None,
                    height=dp(44),
                )
            )
            return

        total_calc = 0.0
        total_unidades = 0

        for pid, item in self.cart.items():
            subtotal = float(item["precio"]) * int(item["cantidad"])
            total_calc += subtotal
            total_unidades += int(item["cantidad"])

            row = MDCard(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(52),
                padding=[dp(8), dp(4), dp(6), dp(4)],
                spacing=dp(6),
                radius=[dp(12)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["bg_canvas"],
                line_color=p["border_subtle"],
            )

            info = MDBoxLayout(
                orientation="vertical",
                spacing=dp(2),
                pos_hint={"center_y": 0.5},
            )
            info.add_widget(
                MDLabel(
                    text=str(item["nombre"]),
                    font_style="Subtitle2",
                    bold=True,
                    shorten=True,
                    shorten_from="right",
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                )
            )
            info.add_widget(
                MDLabel(
                    text=f"${float(item['precio']):.2f} c/u • Subt: ${subtotal:.2f}",
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                )
            )

            btn_menos = MDIconButton(
                icon="minus-circle-outline",
                icon_size="20sp",
                size_hint=(None, None),
                size=(dp(30), dp(30)),
                pos_hint={"center_y": 0.5},
                theme_text_color="Custom",
                text_color=p["coral_alert"],
                on_release=lambda x, item_id=pid: self.cambiar_cantidad(item_id, -1),
            )
            lbl_cant = MDLabel(
                text=str(item["cantidad"]),
                bold=True,
                halign="center",
                size_hint_x=None,
                width=dp(24),
                pos_hint={"center_y": 0.5},
                theme_text_color="Custom",
                text_color=p["navy_brand"],
            )
            btn_mas = MDIconButton(
                icon="plus-circle-outline",
                icon_size="20sp",
                size_hint=(None, None),
                size=(dp(30), dp(30)),
                pos_hint={"center_y": 0.5},
                theme_text_color="Custom",
                text_color=p["emerald_brand"],
                on_release=lambda x, item_id=pid: self.cambiar_cantidad(item_id, 1),
            )

            row.add_widget(info)
            row.add_widget(btn_menos)
            row.add_widget(lbl_cant)
            row.add_widget(btn_mas)
            self.order_list.add_widget(row)

        self.total = total_calc
        self.total_venta = total_calc
        self.lbl_total.text = f"${total_calc:.2f}"
        self.lbl_items_count.text = (
            f"{total_unidades} art." if total_unidades == 1 else f"{total_unidades} arts."
        )

    def _mostrar_alerta(self, titulo, mensaje):
        p = get_paleta()
        if self.dialog:
            try:
                self.dialog.dismiss()
            except Exception:
                pass
        self.dialog = MDDialog(
            title=titulo,
            text=mensaje,
            buttons=[
                MDFillRoundFlatButton(
                    text="ENTENDIDO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self.dialog.dismiss(),
                )
            ],
        )
        self.dialog.open()

    def ir_a_cobrar(self, *args):
        if not self.cart:
            self._mostrar_alerta(
                "Orden Vacía", "Agrega al menos un producto antes de cobrar."
            )
            return
        if not self.manager:
            return

        checkout_screen = self.manager.get_screen("checkout")
        if hasattr(checkout_screen, "cargar_orden"):
            checkout_screen.cargar_orden(list(self.cart.values()), self.total)
        if hasattr(self.manager, "ir_a"):
            self.manager.ir_a("checkout")
        else:
            self.manager.current = "checkout"

    def ir_a_cierre_caja(self):
        if not self.manager:
            return
        if hasattr(self.manager, "ir_a"):
            self.manager.ir_a("closure")
        elif self.manager.has_screen("closure"):
            self.manager.current = "closure"

    def volver_atras(self):
        if not self.manager:
            return
        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None
        if usuario and usuario.get("rol") == "cajero":
            if app:
                app.usuario_actual = None
            if self.manager.has_screen("login"):
                self.manager.current = "login"
        else:
            if hasattr(self.manager, "ir_a"):
                self.manager.ir_a("dashboard")
            elif self.manager.has_screen("dashboard"):
                self.manager.current = "dashboard"
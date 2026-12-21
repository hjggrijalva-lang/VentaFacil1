import os
import shutil
import time
import unicodedata
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel, MDIcon
from kivymd.uix.button import (
    MDFillRoundFlatButton,
    MDRoundFlatButton,
    MDFlatButton,
    MDIconButton,
)
from kivymd.uix.textfield import MDTextField
from kivymd.uix.dialog import MDDialog
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import Screen, NoTransition
from kivy.uix.image import Image
from kivy.uix.filechooser import FileChooserIconView
from kivy.clock import Clock
from kivy.app import App
from kivy.metrics import dp
import database
import mobile_utils
from theme_utils import get_paleta


CYAN_TECH = (0.020, 0.520, 0.800, 1)
CYAN_SOFT = (0.915, 0.968, 1.0, 1)
CYAN_SOFT_DARK = (0.08, 0.20, 0.30, 1)

CATEGORIAS_ABARROTES = [
    ("Granos y Cereales", "Granos", "food-variant"),
    ("Lácteos y Huevos", "Lácteos", "egg-outline"),
    ("Bebidas y Refrescos", "Bebidas", "bottle-soda-classic-outline"),
    ("Aceites y Condimentos", "Aceites", "bottle-tonic-outline"),
    ("Enlatados y Conservas", "Enlatados", "package-variant-closed"),
    ("Panadería y Galletas", "Panadería", "bread-slice-outline"),
    ("Snacks y Golosinas", "Snacks", "cookie-outline"),
    ("Embutidos y Carnes", "Carnes", "food-steak"),
    ("Frutas y Verduras", "Frutas", "food-apple-outline"),
    ("Limpieza del Hogar", "Limpieza", "spray-bottle"),
    ("Aseo Personal", "Aseo", "hand-wash-outline"),
    ("Alimento para Mascotas", "Mascotas", "paw-outline"),
    ("General / Otros", "Otros", "store-outline"),
]

ICONOS_POR_CATEGORIA = {cat.lower(): ico for cat, _, ico in CATEGORIAS_ABARROTES}


def _normalizar_nombre_producto(texto):
    """Normaliza texto (sin tildes, minúsculas y espacios simples) para evitar duplicados."""
    t = " ".join(str(texto or "").strip().lower().split())
    return "".join(
        c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn"
    )


class InventoryScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.all_products = []
        self.categoria_filtro = "Todas"
        self.solo_stock_bajo = False
        self.categoria_seleccionada = "Granos y Cereales"
        self.dialog = None
        self.cat_dialog = None
        self.confirm_dialog = None
        self.dup_dialog = None
        self.file_dialog = None
        self.camera_dialog = None
        self._cam_widget = None
        self.imagen_seleccionada = ""
        self._ultima_firma_render = None
        self._search_ev = None

        self.assets_dir = mobile_utils.get_subdir("assets", "productos")

        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box = MDBoxLayout(orientation="vertical", md_bg_color=p["bg_canvas"])

        # ======================================================================
        # 1. BARRA SUPERIOR COMPACTA PARA CELULAR
        # ======================================================================
        self.header_box = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(60),
            padding=[dp(8), dp(6), dp(12), dp(6)],
            spacing=dp(4),
            md_bg_color=p["card_surface"],
        )
        self.btn_back = MDIconButton(
            icon="arrow-left",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=self._volver_dashboard,
        )

        title_box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(1),
            pos_hint={"center_y": 0.5},
        )
        self.lbl_inv_titulo = MDLabel(
            text="Inventario y Precios",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            shorten=True,
        )
        self.lbl_sub_header = MDLabel(
            text="0 artículos • Valor: $0.00",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            shorten=True,
        )
        title_box.add_widget(self.lbl_inv_titulo)
        title_box.add_widget(self.lbl_sub_header)

        self.btn_tema = MDIconButton(
            icon="white-balance-sunny" if es_oscuro else "weather-night",
            icon_size="20sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._alternar_tema(),
        )

        self.btn_add = MDFillRoundFlatButton(
            text="+ Nuevo",
            font_size="12.5sp",
            md_bg_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.abrir_formulario_producto(None),
        )

        self.header_box.add_widget(self.btn_back)
        self.header_box.add_widget(title_box)
        self.header_box.add_widget(self.btn_tema)
        self.header_box.add_widget(self.btn_add)
        self.root_box.add_widget(self.header_box)

        # ======================================================================
        # 2. CONTENIDO PRINCIPAL MOBILE-FIRST
        # ======================================================================
        body = MDBoxLayout(
            orientation="vertical",
            padding=[dp(12), dp(10), dp(12), dp(10)],
            spacing=dp(10),
        )

        self.search_card = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(44),
            padding=[dp(12), 0, dp(4), 0],
            spacing=dp(8),
            radius=[dp(14)],
            elevation=0,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
        )
        self.icon_search = MDIcon(
            icon="magnify",
            size_hint_x=None,
            width=dp(20),
            font_size="20sp",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        self.search_card.add_widget(self.icon_search)

        self.search_field = TextInput(
            hint_text="Buscar producto o categoría...",
            multiline=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=p["navy_brand"],
            hint_text_color=p["text_muted"],
            cursor_color=p["emerald_brand"],
            font_size="14sp",
            padding=[0, dp(11), 0, dp(11)],
            size_hint_y=None,
            height=dp(42),
            pos_hint={"center_y": 0.5},
        )
        self.search_field.bind(text=self._on_search_text)
        self.search_card.add_widget(self.search_field)

        self.btn_clear_search = MDIconButton(
            icon="close-circle",
            icon_size="18sp",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint=(None, None),
            size=(dp(34), dp(34)),
            opacity=0,
            disabled=True,
            pos_hint={"center_y": 0.5},
            on_release=lambda x: setattr(self.search_field, "text", ""),
        )
        self.search_card.add_widget(self.btn_clear_search)
        body.add_widget(self.search_card)

        cat_scroll = MDScrollView(
            do_scroll_x=True,
            do_scroll_y=False,
            scroll_timeout=60,
            scroll_distance=dp(8),
            size_hint_y=None,
            height=dp(36),
        )
        self.cat_filter_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_x=None,
            padding=[dp(2), dp(2), dp(2), dp(2)],
        )
        self.cat_filter_row.bind(minimum_width=self.cat_filter_row.setter("width"))
        cat_scroll.add_widget(self.cat_filter_row)
        body.add_widget(cat_scroll)

        self._render_filtros_categoria()

        summary_bar = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(28),
            spacing=dp(8),
        )
        self.lbl_resumen_catalogo = MDLabel(
            text="0 productos",
            font_style="Caption",
            bold=True,
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        summary_bar.add_widget(self.lbl_resumen_catalogo)

        self.pill_stock_bajo = MDCard(
            size_hint=(None, None),
            size=(dp(120), dp(26)),
            radius=[dp(13)],
            elevation=0,
            md_bg_color=p["coral_soft"],
            line_color=p["coral_border"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._alternar_filtro_stock_bajo(),
        )
        sb_center = AnchorLayout(anchor_x="center", anchor_y="center")
        self.lbl_pill_stock = MDLabel(
            text="Stock bajo: 0",
            font_size="11sp",
            bold=True,
            halign="center",
            valign="center",
            size_hint=(None, None),
            size=(dp(110), dp(20)),
            theme_text_color="Custom",
            text_color=p["coral_alert"],
        )
        sb_center.add_widget(self.lbl_pill_stock)
        self.pill_stock_bajo.add_widget(sb_center)
        summary_bar.add_widget(self.pill_stock_bajo)
        body.add_widget(summary_bar)

        scroll = MDScrollView(scroll_timeout=60, scroll_distance=dp(8))
        self.product_list = MDBoxLayout(
            orientation="vertical",
            spacing=dp(9),
            size_hint_y=None,
            padding=[dp(2), dp(2), dp(2), dp(18)],
        )
        self.product_list.bind(minimum_height=self.product_list.setter("height"))
        scroll.add_widget(self.product_list)
        body.add_widget(scroll)

        self.root_box.add_widget(body)
        self.add_widget(self.root_box)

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
        self.lbl_inv_titulo.text_color = p["navy_brand"]
        self.lbl_sub_header.text_color = p["text_muted"]
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]
        self.btn_add.md_bg_color = p["emerald_brand"]

        self.search_card.md_bg_color = p["card_surface"]
        self.search_card.line_color = p["border_subtle"]
        self.icon_search.text_color = p["text_muted"]
        self.search_field.foreground_color = p["navy_brand"]
        self.search_field.hint_text_color = p["text_muted"]
        self.search_field.cursor_color = p["emerald_brand"]
        self.btn_clear_search.text_color = p["text_muted"]

        self.lbl_resumen_catalogo.text_color = p["text_muted"]
        self._aplicar_estilo_pildora_stock(p)
        self._render_filtros_categoria()
        self.filtrar_productos(forzar=True)

    def _aplicar_estilo_pildora_stock(self, p=None):
        if p is None:
            p = get_paleta()
        if self.solo_stock_bajo:
            self.pill_stock_bajo.md_bg_color = p["coral_alert"]
            self.pill_stock_bajo.line_color = p["coral_alert"]
            self.lbl_pill_stock.text_color = (1, 1, 1, 1)
        else:
            self.pill_stock_bajo.md_bg_color = p["coral_soft"]
            self.pill_stock_bajo.line_color = p["coral_border"]
            self.lbl_pill_stock.text_color = p["coral_alert"]

    def _volver_dashboard(self, *args):
        if self.manager:
            self.manager.transition = NoTransition()
            self.manager.current = "dashboard"

    # ==========================================================================
    # CHIPS DE CATEGORÍA
    # ==========================================================================
    def _render_filtros_categoria(self):
        p = get_paleta()
        self.cat_filter_row.clear_widgets()
        opciones = [("Todas", "Todas")] + [
            (nombre_full, etiqueta_corta)
            for nombre_full, etiqueta_corta, _ in CATEGORIAS_ABARROTES
        ]

        for cat_full, label_chip in opciones:
            activa = cat_full == self.categoria_filtro

            lbl = MDLabel(
                text=label_chip,
                font_size="12.5sp",
                bold=activa,
                halign="center",
                valign="center",
                shorten=False,
                size_hint=(None, None),
                theme_text_color="Custom",
                text_color=(1, 1, 1, 1) if activa else p["navy_brand"],
            )
            lbl.text_size = (None, None)
            lbl.texture_update()
            ancho_chip = max(dp(64), lbl.texture_size[0] + dp(26))
            lbl.size = (ancho_chip, dp(22))
            lbl.text_size = (ancho_chip, dp(22))

            chip = MDCard(
                size_hint=(None, None),
                size=(ancho_chip, dp(32)),
                radius=[dp(16)],
                elevation=0,
                md_bg_color=p["emerald_brand"] if activa else p["card_surface"],
                line_color=p["emerald_brand"] if activa else p["border_subtle"],
                pos_hint={"center_y": 0.5},
                on_release=lambda x, c=cat_full: self.seleccionar_filtro_categoria(c),
            )
            c_center = AnchorLayout(anchor_x="center", anchor_y="center")
            c_center.add_widget(lbl)
            chip.add_widget(c_center)
            self.cat_filter_row.add_widget(chip)

    def seleccionar_filtro_categoria(self, categoria):
        if self.categoria_filtro == categoria:
            return
        self.categoria_filtro = categoria
        self._render_filtros_categoria()
        self.filtrar_productos(forzar=True)

    def _alternar_filtro_stock_bajo(self):
        self.solo_stock_bajo = not self.solo_stock_bajo
        self._aplicar_estilo_pildora_stock()
        self.filtrar_productos(forzar=True)

    def _on_search_text(self, inst, valor):
        tiene_texto = bool(str(valor or "").strip())
        self.btn_clear_search.opacity = 1 if tiene_texto else 0
        self.btn_clear_search.disabled = not tiene_texto

        if self._search_ev:
            self._search_ev.cancel()
        self._search_ev = Clock.schedule_once(
            lambda dt: self.filtrar_productos(forzar=True), 0.12
        )

    def on_pre_enter(self, *args):
        self.aplicar_tema()

    def on_enter(self, *args):
        Clock.schedule_once(lambda dt: self.cargar_productos(forzar=False), 0.01)

    def cargar_productos(self, forzar=False):
        self.all_products = database.get_productos() or []
        self.filtrar_productos(forzar=forzar)

    def filtrar_productos(self, *args, forzar=False):
        query = self.search_field.text.strip().lower()
        filtrados = self.all_products

        total_catalogo = len(self.all_products)
        valor_total = sum(
            float(prod.get("precio_venta") or prod.get("precio") or 0.0)
            * max(0, int(prod.get("stock") or 0))
            for prod in self.all_products
        )
        self.lbl_sub_header.text = (
            f"{total_catalogo} artículos • Valor: ${valor_total:,.2f}"
        )

        total_bajos = sum(
            1 for prod in self.all_products if int(prod.get("stock") or 0) <= 5
        )
        self.lbl_pill_stock.text = f"Stock bajo: {total_bajos}"

        if self.categoria_filtro != "Todas":
            filtrados = [
                prod
                for prod in filtrados
                if (prod.get("categoria") or "General").strip().lower()
                == self.categoria_filtro.lower()
            ]

        if self.solo_stock_bajo:
            filtrados = [prod for prod in filtrados if int(prod.get("stock") or 0) <= 5]

        if query:
            filtrados = [
                prod
                for prod in filtrados
                if query in str(prod.get("nombre", "")).lower()
                or query in str(prod.get("categoria") or "").lower()
            ]

        self.lbl_resumen_catalogo.text = (
            f"{len(filtrados)} producto(s)"
            + (" • Stock bajo" if self.solo_stock_bajo else "")
        )

        firma = (
            get_paleta()["modo"],
            self.categoria_filtro,
            self.solo_stock_bajo,
            query,
            tuple(
                (
                    prod["id"],
                    prod["nombre"],
                    prod.get("categoria", ""),
                    prod.get("precio_venta", 0.0),
                    prod.get("precio_compra", prod.get("precio_costo", 0.0)),
                    prod.get("stock", 0),
                    prod.get("imagen", ""),
                )
                for prod in filtrados
            ),
        )
        if not forzar and firma == self._ultima_firma_render:
            return
        self._ultima_firma_render = firma

        self.render_lista(filtrados)

    def render_lista(self, productos):
        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"
        self.product_list.clear_widgets()

        if not productos:
            self.product_list.add_widget(
                MDCard(
                    orientation="vertical",
                    size_hint_y=None,
                    height=dp(82),
                    padding=dp(16),
                    radius=[dp(16)],
                    elevation=0,
                    line_color=p["border_subtle"],
                    md_bg_color=p["card_surface"],
                    children=[
                        MDLabel(
                            text="No hay productos con este filtro.\nToca '+ Nuevo' para agregar uno.",
                            halign="center",
                            valign="center",
                            theme_text_color="Custom",
                            text_color=p["text_muted"],
                        )
                    ],
                )
            )
            return

        for prod in productos:
            precio_venta = float(prod.get("precio_venta") or prod.get("precio") or 0.0)
            precio_costo = float(
                prod.get("precio_compra") or prod.get("precio_costo") or 0.0
            )
            stock = int(prod.get("stock") or 0)
            ruta_img = prod.get("imagen", "")
            categoria = str(prod.get("categoria") or "General")
            es_bajo = stock <= 5

            card = MDCard(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(72),
                padding=[dp(10), dp(8), dp(6), dp(8)],
                spacing=dp(10),
                radius=[dp(15)],
                elevation=0,
                line_color=p["coral_border"] if es_bajo else p["border_subtle"],
                md_bg_color=p["card_surface"],
                on_release=lambda x, item=prod: self.abrir_formulario_producto(item),
            )

            thumb_box = MDCard(
                size_hint=(None, None),
                size=(dp(46), dp(46)),
                radius=[dp(12)],
                elevation=0,
                md_bg_color=p["coral_soft"]
                if es_bajo
                else (CYAN_SOFT_DARK if es_oscuro else CYAN_SOFT),
                pos_hint={"center_y": 0.5},
            )
            if ruta_img and os.path.exists(ruta_img):
                thumb_box.add_widget(Image(source=ruta_img, fit_mode="contain"))
            else:
                icono_cat = ICONOS_POR_CATEGORIA.get(
                    categoria.lower(), "package-variant-closed"
                )
                icon_center = AnchorLayout(anchor_x="center", anchor_y="center")
                icon_center.add_widget(
                    MDIcon(
                        icon=icono_cat,
                        halign="center",
                        valign="center",
                        font_size="21sp",
                        size_hint=(None, None),
                        size=(dp(23), dp(23)),
                        theme_text_color="Custom",
                        text_color=p["coral_alert"] if es_bajo else CYAN_TECH,
                    )
                )
                thumb_box.add_widget(icon_center)

            info_col = MDBoxLayout(
                orientation="vertical",
                spacing=dp(3),
                pos_hint={"center_y": 0.5},
            )
            info_col.add_widget(
                MDLabel(
                    text=str(prod["nombre"]),
                    font_size="14.5sp",
                    bold=True,
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                    shorten=True,
                    size_hint_y=None,
                    height=dp(20),
                )
            )

            estado_stock = (
                "Agotado"
                if stock == 0
                else (f"{stock} uds • Bajo" if es_bajo else f"{stock} uds")
            )
            info_col.add_widget(
                MDLabel(
                    text=f"{categoria} • {estado_stock}",
                    font_size="12sp",
                    bold=es_bajo,
                    theme_text_color="Custom",
                    text_color=p["coral_alert"] if es_bajo else p["text_muted"],
                    shorten=True,
                    size_hint_y=None,
                    height=dp(17),
                )
            )

            price_col = MDBoxLayout(
                orientation="vertical",
                size_hint=(None, None),
                size=(dp(86), dp(42)),
                spacing=dp(2),
                pos_hint={"center_y": 0.5},
            )
            price_col.add_widget(
                MDLabel(
                    text=f"${precio_venta:.2f}",
                    font_size="14.5sp",
                    bold=True,
                    halign="right",
                    theme_text_color="Custom",
                    text_color=p["emerald_brand"],
                    size_hint_y=None,
                    height=dp(20),
                )
            )
            price_col.add_widget(
                MDLabel(
                    text=f"C: ${precio_costo:.2f}",
                    font_size="11sp",
                    halign="right",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    size_hint_y=None,
                    height=dp(16),
                )
            )

            btn_delete = MDIconButton(
                icon="trash-can-outline",
                icon_size="19sp",
                size_hint=(None, None),
                size=(dp(34), dp(34)),
                theme_text_color="Custom",
                text_color=p["coral_alert"],
                pos_hint={"center_y": 0.5},
                on_release=lambda x, item=prod: self.confirmar_eliminacion(item),
            )

            card.add_widget(thumb_box)
            card.add_widget(info_col)
            card.add_widget(price_col)
            card.add_widget(btn_delete)
            self.product_list.add_widget(card)

    def _buscar_duplicado_local(self, nombre, excluir_id=None):
        clave = _normalizar_nombre_producto(nombre)
        if not clave:
            return None
        for prod in self.all_products:
            if excluir_id is not None and int(prod["id"]) == int(excluir_id):
                continue
            if _normalizar_nombre_producto(prod.get("nombre", "")) == clave:
                return prod
        return None

    def confirmar_eliminacion(self, prod):
        p = get_paleta()

        def ejecutar_borrado(inst):
            ruta_img = prod.get("imagen", "")
            if (
                ruta_img
                and ruta_img.startswith(self.assets_dir)
                and os.path.exists(ruta_img)
            ):
                try:
                    os.remove(ruta_img)
                except OSError:
                    pass

            if hasattr(database, "delete_producto"):
                database.delete_producto(prod["id"])
            else:
                database.eliminar_producto(prod["id"])
            self.confirm_dialog.dismiss()
            self.cargar_productos(forzar=True)

        self.confirm_dialog = MDDialog(
            title="Eliminar Producto",
            text=f"¿Estás seguro de que deseas eliminar '{prod['nombre']}' del inventario?",
            md_bg_color=p["card_surface"],
            radius=[dp(18), dp(18), dp(18), dp(18)],
            size_hint_x=0.90,
            buttons=[
                MDFlatButton(
                    text="CANCELAR",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    on_release=lambda x: self.confirm_dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="ELIMINAR",
                    md_bg_color=p["coral_alert"],
                    text_color=(1, 1, 1, 1),
                    on_release=ejecutar_borrado,
                ),
            ],
        )
        self.confirm_dialog.open()

    # ==========================================================================
    # FOTO DEL PRODUCTO: TOMAR FOTO (CÁMARA) Y SUBIR DESDE GALERÍA
    # ==========================================================================
    def actualizar_preview_foto(self):
        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"
        if not hasattr(self, "preview_card"):
            return
        self.preview_card.clear_widgets()
        self.preview_card.md_bg_color = CYAN_SOFT_DARK if es_oscuro else CYAN_SOFT
        self.preview_card.line_color = p["border_subtle"]

        if self.imagen_seleccionada and os.path.exists(self.imagen_seleccionada):
            img = Image(source=self.imagen_seleccionada, fit_mode="contain")
            img.reload()
            self.preview_card.add_widget(img)
            if hasattr(self, "lbl_foto_estado"):
                self.lbl_foto_estado.text = os.path.basename(self.imagen_seleccionada)
        else:
            center = AnchorLayout(anchor_x="center", anchor_y="center")
            center.add_widget(
                MDIcon(
                    icon="camera-plus-outline",
                    font_size="24sp",
                    theme_text_color="Custom",
                    text_color=CYAN_TECH,
                )
            )
            self.preview_card.add_widget(center)
            if hasattr(self, "lbl_foto_estado"):
                self.lbl_foto_estado.text = "Sin foto • Usa Cámara o Galería"

    def quitar_foto(self, *args):
        self.imagen_seleccionada = ""
        self.actualizar_preview_foto()

    def _guardar_ruta_imagen_producto(self, ruta_origen, *args):
        if not ruta_origen or not os.path.exists(ruta_origen):
            return
        os.makedirs(self.assets_dir, exist_ok=True)
        ext = os.path.splitext(ruta_origen)[1].lower() or ".png"
        destino = os.path.join(
            self.assets_dir, f"prod_{int(time.time() * 1000)}{ext}"
        )
        try:
            shutil.copy2(ruta_origen, destino)
            self.imagen_seleccionada = destino
        except Exception:
            self.imagen_seleccionada = ruta_origen
        self.actualizar_preview_foto()

    def _abrir_selector_kivy_fallback(self):
        p = get_paleta()
        if self.file_dialog:
            try:
                self.file_dialog.dismiss()
            except Exception:
                pass

        inicio_dir = os.path.expanduser("~")
        for candidato in (
            os.path.join(inicio_dir, "Pictures"),
            os.path.join(inicio_dir, "Downloads"),
            self.assets_dir,
        ):
            if os.path.isdir(candidato):
                inicio_dir = candidato
                break

        chooser = FileChooserIconView(
            path=inicio_dir,
            filters=["*.png", "*.jpg", "*.jpeg", "*.webp"],
            size_hint_y=None,
            height=dp(280),
        )

        def elegir(inst):
            if chooser.selection and os.path.isfile(chooser.selection[0]):
                self._guardar_ruta_imagen_producto(chooser.selection[0])
            self.file_dialog.dismiss()

        self.file_dialog = MDDialog(
            title="Subir Foto desde Galería",
            type="custom",
            content_cls=chooser,
            md_bg_color=p["card_surface"],
            radius=[dp(18), dp(18), dp(18), dp(18)],
            size_hint_x=0.92,
            buttons=[
                MDFlatButton(
                    text="CANCELAR",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    on_release=lambda x: self.file_dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="USAR FOTO",
                    md_bg_color=p["emerald_brand"],
                    text_color=(1, 1, 1, 1),
                    on_release=elegir,
                ),
            ],
        )
        self.file_dialog.open()

    def seleccionar_foto(self, *args):
        mobile_utils.seleccionar_imagen_dispositivo(
            self._guardar_ruta_imagen_producto,
            fallback_kivy_fn=self._abrir_selector_kivy_fallback,
        )

    def _mostrar_aviso_sin_camara(self):
        p = get_paleta()
        if self.camera_dialog:
            try:
                self.camera_dialog.dismiss()
            except Exception:
                pass

        box = MDBoxLayout(
            orientation="vertical",
            padding=[dp(8), dp(12), dp(8), dp(8)],
            spacing=dp(6),
            size_hint_y=None,
            height=dp(90),
        )
        box.add_widget(
            MDLabel(
                text="No se detectó cámara activa en este dispositivo.",
                halign="center",
                theme_text_color="Custom",
                text_color=p["navy_brand"],
            )
        )
        box.add_widget(
            MDLabel(
                text="Puedes elegir una imagen desde Galería.",
                font_style="Caption",
                halign="center",
                theme_text_color="Custom",
                text_color=p["text_muted"],
            )
        )

        def ir_a_galeria(inst):
            self.camera_dialog.dismiss()
            self.seleccionar_foto()

        self.camera_dialog = MDDialog(
            title="Cámara de Producto",
            type="custom",
            content_cls=box,
            md_bg_color=p["card_surface"],
            radius=[dp(18), dp(18), dp(18), dp(18)],
            size_hint_x=0.90,
            buttons=[
                MDFlatButton(
                    text="CERRAR",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    on_release=lambda x: self.camera_dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="GALERÍA",
                    md_bg_color=p["emerald_brand"],
                    text_color=(1, 1, 1, 1),
                    on_release=ir_a_galeria,
                ),
            ],
        )
        self.camera_dialog.open()

    def _abrir_camara_kivy_fallback(self):
        p = get_paleta()
        if self.camera_dialog:
            try:
                self.camera_dialog.dismiss()
            except Exception:
                pass

        estado_cam = {
            "ev": None,
            "cap": None,
            "cam_widget": None,
            "frame_bgr": None,
        }

        box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(260),
        )

        try:
            import cv2
            from kivy.graphics.texture import Texture

            cap = None
            for idx in (0, 1, 2):
                prueba = (
                    cv2.VideoCapture(idx, cv2.CAP_DSHOW)
                    if os.name == "nt"
                    else cv2.VideoCapture(idx)
                )
                if prueba is not None and prueba.isOpened():
                    ok, frame = prueba.read()
                    if ok and frame is not None:
                        cap = prueba
                        estado_cam["frame_bgr"] = frame
                        break
                if prueba is not None:
                    prueba.release()

            if cap is not None:
                estado_cam["cap"] = cap
                visor_img = Image(fit_mode="contain")
                box.add_widget(visor_img)

                def _actualizar_frame_cv(dt):
                    c = estado_cam.get("cap")
                    if c is None or not c.isOpened():
                        return
                    ret, frame = c.read()
                    if ret and frame is not None:
                        estado_cam["frame_bgr"] = frame
                        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        volteado = cv2.flip(rgb, 0)
                        h, w, _ = volteado.shape
                        tex = visor_img.texture
                        if tex is None or tex.width != w or tex.height != h:
                            tex = Texture.create(size=(w, h), colorfmt="rgb")
                            visor_img.texture = tex
                        tex.blit_buffer(
                            volteado.tobytes(), colorfmt="rgb", bufferfmt="ubyte"
                        )
                        visor_img.canvas.ask_update()

                estado_cam["ev"] = Clock.schedule_interval(
                    _actualizar_frame_cv, 1.0 / 24.0
                )
        except Exception:
            pass

        if estado_cam["cap"] is None:
            try:
                from kivy.uix.camera import Camera

                for idx in (0, 1, 2):
                    cam = Camera(play=True, resolution=(640, 480), index=idx)
                    if (
                        getattr(cam, "_camera", None) is not None
                        or cam.texture is not None
                    ):
                        estado_cam["cam_widget"] = cam
                        self._cam_widget = cam
                        box.add_widget(cam)
                        break
                    cam.play = False
            except Exception:
                pass

        if estado_cam["cap"] is None and estado_cam["cam_widget"] is None:
            self._mostrar_aviso_sin_camara()
            return

        def _limpiar_recursos_camara():
            if estado_cam.get("ev") is not None:
                try:
                    estado_cam["ev"].cancel()
                except Exception:
                    pass
                estado_cam["ev"] = None
            if estado_cam.get("cap") is not None:
                try:
                    estado_cam["cap"].release()
                except Exception:
                    pass
                estado_cam["cap"] = None
            if estado_cam.get("cam_widget") is not None:
                try:
                    estado_cam["cam_widget"].play = False
                except Exception:
                    pass
                estado_cam["cam_widget"] = None
            self._cam_widget = None

        def capturar(inst):
            os.makedirs(self.assets_dir, exist_ok=True)
            destino = os.path.join(
                self.assets_dir, f"cam_{int(time.time() * 1000)}.png"
            )
            try:
                if estado_cam.get("cap") is not None:
                    import cv2

                    ret, frame = estado_cam["cap"].read()
                    frame_final = (
                        frame
                        if (ret and frame is not None)
                        else estado_cam.get("frame_bgr")
                    )
                    if frame_final is not None:
                        cv2.imwrite(destino, frame_final)
                elif estado_cam.get("cam_widget") is not None:
                    estado_cam["cam_widget"].export_to_png(destino)

                if os.path.exists(destino):
                    self._guardar_ruta_imagen_producto(destino)
            except Exception as e:
                print(f"[Inventory] Error capturando foto: {e}")
            finally:
                _limpiar_recursos_camara()
                if self.camera_dialog:
                    self.camera_dialog.dismiss()

        def cerrar_cam(*a):
            _limpiar_recursos_camara()
            if self.camera_dialog:
                self.camera_dialog.dismiss()

        self.camera_dialog = MDDialog(
            title="Cámara de Producto",
            type="custom",
            content_cls=box,
            md_bg_color=p["card_surface"],
            radius=[dp(18), dp(18), dp(18), dp(18)],
            size_hint_x=0.92,
            on_dismiss=lambda *a: _limpiar_recursos_camara(),
            buttons=[
                MDFlatButton(
                    text="CERRAR",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    on_release=cerrar_cam,
                ),
                MDFillRoundFlatButton(
                    text="CAPTURAR",
                    icon="camera",
                    md_bg_color=p["emerald_brand"],
                    text_color=(1, 1, 1, 1),
                    on_release=capturar,
                ),
            ],
        )
        self.camera_dialog.open()

    def abrir_camara_producto(self, *args):
        mobile_utils.tomar_foto_camara(
            self._guardar_ruta_imagen_producto,
            fallback_kivy_camera_fn=self._abrir_camara_kivy_fallback,
        )

    def abrir_selector_categoria(self, *args):
        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"
        if self.cat_dialog:
            try:
                self.cat_dialog.dismiss()
            except Exception:
                pass

        scroll = MDScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            size_hint_y=None,
            height=dp(290),
        )
        col = MDBoxLayout(
            orientation="vertical",
            spacing=dp(7),
            size_hint_y=None,
            padding=[dp(2), dp(4), dp(2), dp(8)],
        )
        col.bind(minimum_height=col.setter("height"))

        for cat_nombre, _, cat_ico in CATEGORIAS_ABARROTES:
            elegida = cat_nombre == self.categoria_seleccionada

            def elegir_cat(inst, c=cat_nombre):
                self.categoria_seleccionada = c
                if hasattr(self, "lbl_categoria_sel"):
                    self.lbl_categoria_sel.text = c
                self.cat_dialog.dismiss()

            fila = MDCard(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(44),
                padding=[dp(12), dp(4), dp(12), dp(4)],
                spacing=dp(10),
                radius=[dp(13)],
                elevation=0,
                md_bg_color=(
                    (0.08, 0.25, 0.18, 1) if es_oscuro else (0.91, 0.98, 0.95, 1)
                )
                if elegida
                else p["bg_canvas"],
                line_color=p["emerald_brand"] if elegida else p["border_subtle"],
                on_release=elegir_cat,
            )
            fila.add_widget(
                MDIcon(
                    icon=cat_ico,
                    size_hint_x=None,
                    width=dp(22),
                    theme_text_color="Custom",
                    text_color=p["emerald_brand"] if elegida else CYAN_TECH,
                    pos_hint={"center_y": 0.5},
                )
            )
            fila.add_widget(
                MDLabel(
                    text=cat_nombre,
                    font_style="Subtitle2",
                    bold=elegida,
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                    pos_hint={"center_y": 0.5},
                )
            )
            if elegida:
                fila.add_widget(
                    MDIcon(
                        icon="check-circle",
                        size_hint_x=None,
                        width=dp(20),
                        theme_text_color="Custom",
                        text_color=p["emerald_brand"],
                        pos_hint={"center_y": 0.5},
                    )
                )
            col.add_widget(fila)

        scroll.add_widget(col)
        self.cat_dialog = MDDialog(
            title="Seleccionar Categoría",
            type="custom",
            content_cls=scroll,
            md_bg_color=p["card_surface"],
            radius=[dp(18), dp(18), dp(18), dp(18)],
            size_hint_x=0.90,
            buttons=[
                MDFlatButton(
                    text="CERRAR",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    on_release=lambda x: self.cat_dialog.dismiss(),
                )
            ],
        )
        self.cat_dialog.open()

    def abrir_formulario_producto(self, prod=None):
        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"
        es_edicion = prod is not None
        self.imagen_seleccionada = prod.get("imagen", "") if es_edicion else ""
        self.categoria_seleccionada = (
            str(prod.get("categoria") or "Granos y Cereales")
            if es_edicion
            else "Granos y Cereales"
        )

        scroll = MDScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            size_hint_y=None,
            height=dp(375),
        )
        form = MDBoxLayout(
            orientation="vertical",
            spacing=dp(12),
            size_hint_y=None,
            padding=[dp(4), dp(6), dp(4), dp(10)],
        )
        form.bind(minimum_height=form.setter("height"))

        foto_card = MDCard(
            orientation="horizontal",
            spacing=dp(12),
            padding=[dp(10), dp(8), dp(10), dp(8)],
            radius=[dp(16)],
            elevation=0,
            md_bg_color=p["bg_canvas"],
            line_color=p["border_subtle"],
            size_hint_y=None,
            height=dp(90),
        )
        self.preview_card = MDCard(
            size_hint=(None, None),
            size=(dp(72), dp(72)),
            radius=[dp(14)],
            elevation=0,
            md_bg_color=CYAN_SOFT_DARK if es_oscuro else CYAN_SOFT,
            line_color=p["border_subtle"],
            pos_hint={"center_y": 0.5},
        )
        foto_card.add_widget(self.preview_card)

        foto_btns = MDBoxLayout(
            orientation="vertical",
            spacing=dp(6),
            pos_hint={"center_y": 0.5},
        )
        fila_acc = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(36),
        )
        btn_cam = MDRoundFlatButton(
            text="Cámara",
            icon="camera",
            font_size="12sp",
            line_color=CYAN_TECH,
            text_color=CYAN_TECH,
            pos_hint={"center_y": 0.5},
            on_release=self.abrir_camara_producto,
        )
        btn_gal = MDRoundFlatButton(
            text="Galería",
            icon="image-outline",
            font_size="12sp",
            line_color=p["emerald_brand"],
            text_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
            on_release=self.seleccionar_foto,
        )
        btn_rem = MDIconButton(
            icon="close-circle-outline",
            icon_size="20sp",
            size_hint=(None, None),
            size=(dp(32), dp(32)),
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            pos_hint={"center_y": 0.5},
            on_release=self.quitar_foto,
        )
        fila_acc.add_widget(btn_cam)
        fila_acc.add_widget(btn_gal)
        fila_acc.add_widget(btn_rem)

        self.lbl_foto_estado = MDLabel(
            text="Sin foto • Usa Cámara o Galería",
            font_style="Caption",
            shorten=True,
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(18),
        )
        foto_btns.add_widget(fila_acc)
        foto_btns.add_widget(self.lbl_foto_estado)
        foto_card.add_widget(foto_btns)
        form.add_widget(foto_card)

        self.actualizar_preview_foto()

        def _estilo_campo(campo):
            campo.line_color_normal = p["border_subtle"]
            campo.line_color_focus = p["emerald_brand"]
            campo.hint_text_color_normal = p["text_muted"]
            campo.hint_text_color_focus = p["emerald_brand"]
            campo.text_color_normal = p["navy_brand"]
            campo.text_color_focus = p["navy_brand"]
            if hasattr(campo, "fill_color_normal"):
                campo.fill_color_normal = p["bg_canvas"]
            if hasattr(campo, "fill_color_focus"):
                campo.fill_color_focus = p["card_surface"]
            return campo

        txt_nombre = _estilo_campo(
            MDTextField(
                hint_text="Nombre del producto",
                text=str(prod.get("nombre", "")) if es_edicion else "",
                mode="round",
                size_hint_y=None,
                height=dp(48),
            )
        )
        form.add_widget(txt_nombre)

        cat_card = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(46),
            padding=[dp(14), dp(4), dp(12), dp(4)],
            spacing=dp(10),
            radius=[dp(14)],
            elevation=0,
            md_bg_color=p["bg_canvas"],
            line_color=p["border_subtle"],
            on_release=self.abrir_selector_categoria,
        )
        cat_card.add_widget(
            MDIcon(
                icon="shape-outline",
                size_hint_x=None,
                width=dp(20),
                theme_text_color="Custom",
                text_color=CYAN_TECH,
                pos_hint={"center_y": 0.5},
            )
        )
        self.lbl_categoria_sel = MDLabel(
            text=self.categoria_seleccionada,
            font_style="Subtitle2",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        cat_card.add_widget(self.lbl_categoria_sel)
        cat_card.add_widget(
            MDIcon(
                icon="chevron-down",
                size_hint_x=None,
                width=dp(20),
                theme_text_color="Custom",
                text_color=p["text_muted"],
                pos_hint={"center_y": 0.5},
            )
        )
        form.add_widget(cat_card)

        precio_v_init = (
            float(prod.get("precio_venta") or prod.get("precio") or 0.0)
            if es_edicion
            else 0.0
        )
        precio_c_init = (
            float(prod.get("precio_compra") or prod.get("precio_costo") or 0.0)
            if es_edicion
            else 0.0
        )
        stock_init = int(prod.get("stock") or 0) if es_edicion else 0

        txt_precio_venta = _estilo_campo(
            MDTextField(
                hint_text="Precio de venta ($)",
                text=f"{precio_v_init:.2f}" if es_edicion else "",
                mode="round",
                input_filter="float",
                size_hint_y=None,
                height=dp(48),
            )
        )
        txt_precio_costo = _estilo_campo(
            MDTextField(
                hint_text="Precio de costo ($)",
                text=f"{precio_c_init:.2f}" if es_edicion else "",
                mode="round",
                input_filter="float",
                size_hint_y=None,
                height=dp(48),
            )
        )
        txt_stock = _estilo_campo(
            MDTextField(
                hint_text="Stock (unidades)",
                text=str(stock_init) if es_edicion else "",
                mode="round",
                input_filter="int",
                size_hint_y=None,
                height=dp(48),
            )
        )
        form.add_widget(txt_precio_venta)
        form.add_widget(txt_precio_costo)
        form.add_widget(txt_stock)

        scroll.add_widget(form)

        def _parse_float(t):
            try:
                return max(0.0, float((t or "").strip().replace(",", ".")))
            except ValueError:
                return 0.0

        def _parse_int(t):
            try:
                return max(0, int(float((t or "").strip())))
            except ValueError:
                return 0

        def guardar(inst):
            nombre = txt_nombre.text.strip()
            if not nombre:
                txt_nombre.error = True
                txt_nombre.helper_text = "Escribe un nombre"
                txt_nombre.helper_text_mode = "on_error"
                return
            p_venta = _parse_float(txt_precio_venta.text)
            p_costo = _parse_float(txt_precio_costo.text)
            stock_val = _parse_int(txt_stock.text)
            cat_val = self.categoria_seleccionada
            img_val = self.imagen_seleccionada

            duplicado = self._buscar_duplicado_local(
                nombre, excluir_id=prod["id"] if es_edicion else None
            )
            if duplicado and not es_edicion:
                self.dup_dialog = MDDialog(
                    title="Producto Duplicado",
                    text=f"Ya existe '{duplicado['nombre']}' en el inventario.",
                    md_bg_color=p["card_surface"],
                    radius=[dp(18), dp(18), dp(18), dp(18)],
                    buttons=[
                        MDFillRoundFlatButton(
                            text="ENTENDIDO",
                            md_bg_color=p["emerald_brand"],
                            text_color=(1, 1, 1, 1),
                            on_release=lambda x: self.dup_dialog.dismiss(),
                        )
                    ],
                )
                self.dup_dialog.open()
                return

            if es_edicion:
                if hasattr(database, "update_producto"):
                    database.update_producto(
                        prod["id"],
                        nombre=nombre,
                        precio_venta=p_venta,
                        stock=stock_val,
                        categoria=cat_val,
                        precio_compra=p_costo,
                        imagen=img_val,
                    )
                elif hasattr(database, "actualizar_producto"):
                    database.actualizar_producto(
                        prod["id"],
                        nombre=nombre,
                        precio_venta=p_venta,
                        stock=stock_val,
                        categoria=cat_val,
                        precio_compra=p_costo,
                        imagen=img_val,
                    )
            else:
                if hasattr(database, "insert_producto"):
                    database.insert_producto(
                        nombre=nombre,
                        precio_venta=p_venta,
                        stock=stock_val,
                        categoria=cat_val,
                        precio_compra=p_costo,
                        imagen=img_val,
                    )
                elif hasattr(database, "agregar_producto"):
                    database.agregar_producto(
                        nombre=nombre,
                        precio_venta=p_venta,
                        stock=stock_val,
                        categoria=cat_val,
                        precio_compra=p_costo,
                        imagen=img_val,
                    )

            self.dialog.dismiss()
            self.cargar_productos(forzar=True)

        self.dialog = MDDialog(
            title="Editar Producto" if es_edicion else "Nuevo Producto",
            type="custom",
            content_cls=scroll,
            md_bg_color=p["card_surface"],
            radius=[dp(18), dp(18), dp(18), dp(18)],
            size_hint_x=0.92,
            buttons=[
                MDFlatButton(
                    text="CANCELAR",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    on_release=lambda x: self.dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="GUARDAR",
                    md_bg_color=p["emerald_brand"],
                    text_color=(1, 1, 1, 1),
                    on_release=guardar,
                ),
            ],
        )
        self.dialog.open()
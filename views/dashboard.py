import traceback
from datetime import datetime
from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.anchorlayout import AnchorLayout
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.app import App
from kivy.metrics import dp

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel, MDIcon
from kivymd.uix.button import MDFillRoundFlatButton, MDRoundFlatButton, MDIconButton
from kivymd.uix.textfield import MDTextField
from kivymd.uix.dialog import MDDialog
from kivymd.uix.menu import MDDropdownMenu

import database
from theme_utils import get_paleta

try:
    import mobile_utils
except ImportError:
    mobile_utils = None


# Acentos fijos de categoría
CYAN_TECH = (0.020, 0.520, 0.800, 1)
CYAN_SOFT = (0.910, 0.965, 1.0, 1)
CYAN_SOFT_DARK = (0.08, 0.20, 0.30, 1)
AMBER_TECH = (0.920, 0.480, 0.060, 1)
AMBER_SOFT = (1.0, 0.955, 0.900, 1)
AMBER_SOFT_DARK = (0.28, 0.18, 0.06, 1)


class DashboardScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.dialog = None
        self._alertas_actuales = []
        self._ventas_cache = []
        self.filtro_metodo_actual = "Todas"
        self.menu_filtro_metodo = None
        self._evento_refresh = None
        self._modo_movil_actual = None
        self._accion_cards = []
        self._neutral_kpi_cards = []

        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box = MDBoxLayout(
            orientation="vertical",
            md_bg_color=p["bg_canvas"],
            padding=[dp(16), dp(12), dp(16), dp(12)],
            spacing=dp(12),
        )

        # ======================================================================
        # 1. CABECERA LIMPIA Y ALINEADA
        # ======================================================================
        self.header_card = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(66),
            padding=[dp(14), dp(8), dp(10), dp(8)],
            spacing=dp(12),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
        )

        self.avatar_badge = MDCard(
            size_hint=(None, None),
            size=(dp(42), dp(42)),
            radius=[dp(13)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["emerald_soft"],
            pos_hint={"center_y": 0.5},
        )
        av_center = AnchorLayout(anchor_x="center", anchor_y="center")
        self.icon_header_store = MDIcon(
            icon="storefront-outline",
            halign="center",
            valign="center",
            font_size="22sp",
            size_hint=(None, None),
            size=(dp(24), dp(24)),
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
        )
        av_center.add_widget(self.icon_header_store)
        self.avatar_badge.add_widget(av_center)

        user_info_box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(2),
            pos_hint={"center_y": 0.5},
        )
        self.lbl_saludo = MDLabel(
            text="¡Hola, Administrador!",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            shorten=True,
        )
        self.lbl_subtitulo = MDLabel(
            text="Administrador • Mi Negocio",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            shorten=True,
        )
        user_info_box.add_widget(self.lbl_saludo)
        user_info_box.add_widget(self.lbl_subtitulo)

        actions_top = MDBoxLayout(
            orientation="horizontal",
            size_hint_x=None,
            spacing=dp(4),
            pos_hint={"center_y": 0.5},
        )
        actions_top.bind(minimum_width=actions_top.setter("width"))

        self.btn_buscar = MDIconButton(
            icon="magnify",
            icon_size="21sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._abrir_busqueda_modal(),
        )

        self.btn_tema = MDIconButton(
            icon="white-balance-sunny" if es_oscuro else "weather-night",
            icon_size="20sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._alternar_tema(),
        )

        self.btn_reportes = MDRoundFlatButton(
            text="Reportes",
            icon="chart-bar",
            font_size="12sp",
            size_hint_x=None,
            line_color=(
                p["emerald_brand"][0],
                p["emerald_brand"][1],
                p["emerald_brand"][2],
                0.45,
            ),
            text_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.ir_a_pantalla("reports"),
        )

        bell_wrapper = FloatLayout(
            size_hint=(None, None),
            size=(dp(40), dp(40)),
            pos_hint={"center_y": 0.5},
        )
        self.btn_bell = MDIconButton(
            icon="bell-outline",
            icon_size="21sp",
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            pos_hint={"center_x": 0.5, "center_y": 0.5},
            on_release=lambda x: self.mostrar_dialogo_alertas(),
        )
        self.badge_card = MDCard(
            size_hint=(None, None),
            size=(dp(18), dp(18)),
            radius=[dp(9)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["coral_alert"],
            pos_hint={"right": 0.95, "top": 0.92},
            opacity=0,
        )
        badge_center = AnchorLayout(anchor_x="center", anchor_y="center")
        self.lbl_badge_alertas = MDLabel(
            text="0",
            font_size="10sp",
            bold=True,
            halign="center",
            valign="center",
            size_hint=(None, None),
            size=(dp(16), dp(14)),
            theme_text_color="Custom",
            text_color=(1, 1, 1, 1),
        )
        badge_center.add_widget(self.lbl_badge_alertas)
        self.badge_card.add_widget(badge_center)
        bell_wrapper.add_widget(self.btn_bell)
        bell_wrapper.add_widget(self.badge_card)

        self.btn_refresh = MDIconButton(
            icon="refresh",
            icon_size="20sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.actualizar_dashboard(),
        )

        self.btn_logout = MDIconButton(
            icon="power",
            icon_size="21sp",
            theme_text_color="Custom",
            text_color=p["coral_alert"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.cerrar_sesion(),
        )

        actions_top.add_widget(self.btn_buscar)
        actions_top.add_widget(self.btn_tema)
        actions_top.add_widget(self.btn_reportes)
        actions_top.add_widget(bell_wrapper)
        actions_top.add_widget(self.btn_refresh)
        actions_top.add_widget(self.btn_logout)

        self.header_card.add_widget(self.avatar_badge)
        self.header_card.add_widget(user_info_box)
        self.header_card.add_widget(actions_top)
        self.root_box.add_widget(self.header_card)

        # ======================================================================
        # BANNER COMPACTO DE ALERTA DE STOCK (CLICABLE EN TODO EL RECUADRO)
        # ======================================================================
        self.banner_alertas = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=0,
            opacity=0,
            disabled=True,
            padding=[dp(12), 0, dp(10), 0],
            spacing=dp(8),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["coral_soft"],
            line_color=p["coral_border"],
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

        # ======================================================================
        # 2. TARJETAS KPI EN UNA SOLA LÍNEA (CLICABLES EN TODO EL RECUADRO)
        # ======================================================================
        self.kpi_grid = MDGridLayout(
            cols=4,
            spacing=dp(10),
            size_hint_y=None,
            height=dp(116),
        )

        self.card_ventas = MDCard(
            orientation="vertical",
            padding=[dp(12), dp(10), dp(10), dp(10)],
            spacing=dp(6),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["emerald_brand"],
            line_color=p["emerald_brand"],
            on_release=lambda x: self.ir_a_pantalla("reports"),
        )
        top_v = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(22),
            spacing=dp(6),
        )
        top_v.add_widget(
            MDIcon(
                icon="cash-register",
                size_hint_x=None,
                width=dp(18),
                font_size="17sp",
                theme_text_color="Custom",
                text_color=(1, 1, 1, 0.95),
                pos_hint={"center_y": 0.5},
            )
        )
        top_v.add_widget(
            MDLabel(
                text="Ventas Hoy",
                font_size="12.5sp",
                bold=True,
                shorten=False,
                theme_text_color="Custom",
                text_color=(1, 1, 1, 0.96),
                pos_hint={"center_y": 0.5},
            )
        )

        self.lbl_ventas_hoy = MDLabel(
            text="$0.00",
            font_style="H5",
            bold=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 1),
        )
        self.lbl_ventas_sub = MDLabel(
            text="0 venta(s) hoy",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=(1, 1, 1, 0.92),
            size_hint_y=None,
            height=dp(16),
            shorten=True,
        )
        self.card_ventas.add_widget(top_v)
        self.card_ventas.add_widget(self.lbl_ventas_hoy)
        self.card_ventas.add_widget(self.lbl_ventas_sub)

        card_gastos, self.lbl_gastos_hoy, self.lbl_gastos_sub = self._crear_kpi_card(
            titulo="Gastos Hoy",
            valor_inicial="$0.00",
            subtitulo_inicial="Egresos del día",
            icono="receipt-text-outline",
            accent_getter=lambda pal: AMBER_TECH,
            valor_color_getter=lambda pal: AMBER_TECH,
            on_click=lambda x: self.ir_a_pantalla("expenses"),
        )

        card_prods, self.lbl_total_productos, self.lbl_prods_sub = self._crear_kpi_card(
            titulo="Productos",
            valor_inicial="0",
            subtitulo_inicial="En catálogo",
            icono="cube-outline",
            accent_getter=lambda pal: CYAN_TECH,
            valor_color_getter=lambda pal: pal["navy_brand"],
            on_click=lambda x: self.ir_a_pantalla("inventory"),
        )

        card_stock, self.lbl_stock_bajo, self.lbl_stock_sub = self._crear_kpi_card(
            titulo="Stock Bajo",
            valor_inicial="0",
            subtitulo_inicial="≤ 5 unidades",
            icono="alert-circle-outline",
            accent_getter=lambda pal: pal["coral_alert"],
            valor_color_getter=lambda pal: pal["coral_alert"],
            on_click=lambda x: self.mostrar_dialogo_alertas(),
        )

        self.kpi_grid.add_widget(self.card_ventas)
        self.kpi_grid.add_widget(card_gastos)
        self.kpi_grid.add_widget(card_prods)
        self.kpi_grid.add_widget(card_stock)
        self.root_box.add_widget(self.kpi_grid)

        # ======================================================================
        # 3. ACCIONES RÁPIDAS (CLICABLES EN TODO EL RECUADRO)
        # ======================================================================
        acciones_header = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(22),
        )
        self.lbl_acciones_titulo = MDLabel(
            text="Acciones Rápidas",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
        )
        acciones_header.add_widget(self.lbl_acciones_titulo)
        self.root_box.add_widget(acciones_header)

        self.acciones_grid = MDGridLayout(
            cols=4,
            spacing=dp(10),
            size_hint_y=None,
            height=dp(98),
        )

        self.acciones_grid.add_widget(
            self._crear_accion_card(
                titulo="Nueva Venta",
                icono="cart-plus",
                card_bg_getter=lambda pal: (0.08, 0.22, 0.38, 1)
                if pal["modo"] == "oscuro"
                else pal["navy_brand"],
                badge_bg_getter=lambda pal: pal["emerald_badge_bg"],
                icon_color_getter=lambda pal: (0.35, 0.96, 0.58, 1),
                text_color_getter=lambda pal: (1, 1, 1, 1),
                border_color_getter=lambda pal: pal["border_subtle"]
                if pal["modo"] == "oscuro"
                else pal["navy_brand"],
                destino="pos",
            )
        )
        self.acciones_grid.add_widget(
            self._crear_accion_card(
                titulo="Inventario",
                icono="cube-outline",
                card_bg_getter=lambda pal: pal["card_surface"],
                badge_bg_getter=lambda pal: CYAN_SOFT_DARK
                if pal["modo"] == "oscuro"
                else CYAN_SOFT,
                icon_color_getter=lambda pal: CYAN_TECH,
                text_color_getter=lambda pal: pal["navy_brand"],
                border_color_getter=lambda pal: pal["border_subtle"],
                destino="inventory",
            )
        )
        self.acciones_grid.add_widget(
            self._crear_accion_card(
                titulo="Gastos",
                icono="receipt-text-outline",
                card_bg_getter=lambda pal: pal["card_surface"],
                badge_bg_getter=lambda pal: AMBER_SOFT_DARK
                if pal["modo"] == "oscuro"
                else AMBER_SOFT,
                icon_color_getter=lambda pal: AMBER_TECH,
                text_color_getter=lambda pal: pal["navy_brand"],
                border_color_getter=lambda pal: pal["border_subtle"],
                destino="expenses",
            )
        )
        self.acciones_grid.add_widget(
            self._crear_accion_card(
                titulo="Cierre Caja",
                icono="shield-lock-outline",
                card_bg_getter=lambda pal: pal["card_surface"],
                badge_bg_getter=lambda pal: pal["emerald_soft"],
                icon_color_getter=lambda pal: pal["emerald_brand"],
                text_color_getter=lambda pal: pal["navy_brand"],
                border_color_getter=lambda pal: pal["border_subtle"],
                destino="closure",
            )
        )
        self.root_box.add_widget(self.acciones_grid)

        # ======================================================================
        # 4. ÚLTIMAS VENTAS (MENÚ DESPLEGABLE CLICABLE EN TODA LA CÁPSULA)
        # ======================================================================
        ventas_header = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(30),
            spacing=dp(8),
        )
        self.lbl_ultimas_titulo = MDLabel(
            text="Últimas Ventas",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        ventas_header.add_widget(self.lbl_ultimas_titulo)

        self.btn_filtro_ventas = MDCard(
            orientation="horizontal",
            size_hint=(None, None),
            size=(dp(116), dp(28)),
            padding=[dp(12), 0, dp(8), 0],
            spacing=dp(4),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.abrir_menu_filtro_ventas(self.btn_filtro_ventas),
        )
        self.lbl_filtro_ventas = MDLabel(
            text="Todas",
            font_size="12sp",
            bold=True,
            valign="center",
            shorten=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
        )
        self.ico_filtro = MDIcon(
            icon="chevron-down",
            size_hint_x=None,
            width=dp(18),
            font_size="17sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.btn_filtro_ventas.add_widget(self.lbl_filtro_ventas)
        self.btn_filtro_ventas.add_widget(self.ico_filtro)
        ventas_header.add_widget(self.btn_filtro_ventas)

        self.balance_pill = MDCard(
            size_hint=(None, None),
            size=(dp(166), dp(28)),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["emerald_soft"],
            pos_hint={"center_y": 0.5},
        )
        bal_center = AnchorLayout(anchor_x="center", anchor_y="center")
        self.lbl_balance_hoy = MDLabel(
            text="Balance Hoy: $0.00",
            font_style="Caption",
            bold=True,
            halign="center",
            valign="center",
            size_hint=(None, None),
            size=(dp(156), dp(20)),
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
        )
        bal_center.add_widget(self.lbl_balance_hoy)
        self.balance_pill.add_widget(bal_center)
        ventas_header.add_widget(self.balance_pill)
        self.root_box.add_widget(ventas_header)

        ventas_scroll = MDScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            scroll_timeout=60,
        )
        self.ultimas_ventas_list = MDBoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None,
            padding=[0, dp(2), 0, dp(8)],
        )
        self.ultimas_ventas_list.bind(
            minimum_height=self.ultimas_ventas_list.setter("height")
        )
        ventas_scroll.add_widget(self.ultimas_ventas_list)
        self.root_box.add_widget(ventas_scroll)

        self.add_widget(self.root_box)
        Window.bind(width=self._adaptar_layout)
        self._adaptar_layout()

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
        self.header_card.md_bg_color = p["card_surface"]
        self.header_card.line_color = p["border_subtle"]
        self.avatar_badge.md_bg_color = p["emerald_soft"]
        self.icon_header_store.text_color = p["emerald_brand"]

        self.lbl_saludo.text_color = p["navy_brand"]
        self.lbl_subtitulo.text_color = p["text_muted"]
        self.lbl_acciones_titulo.text_color = p["navy_brand"]
        self.lbl_ultimas_titulo.text_color = p["navy_brand"]

        self.btn_buscar.text_color = p["navy_brand"]
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]
        self.btn_reportes.text_color = p["emerald_brand"]
        self.btn_reportes.line_color = (
            p["emerald_brand"][0],
            p["emerald_brand"][1],
            p["emerald_brand"][2],
            0.45,
        )
        self.btn_bell.text_color = p["coral_alert"]
        self.badge_card.md_bg_color = p["coral_alert"]
        self.btn_refresh.text_color = p["navy_brand"]
        self.btn_logout.text_color = p["coral_alert"]

        self.banner_alertas.md_bg_color = p["coral_soft"]
        self.banner_alertas.line_color = p["coral_border"]
        self.icon_banner_bell.text_color = p["coral_alert"]
        self.lbl_banner_alertas.text_color = p["coral_alert"]
        self.icon_banner_chev.text_color = p["coral_alert"]

        self.card_ventas.md_bg_color = p["emerald_brand"]
        self.card_ventas.line_color = p["emerald_brand"]

        for k_info in self._neutral_kpi_cards:
            k_info["card"].md_bg_color = p["card_surface"]
            k_info["card"].line_color = p["border_subtle"]
            k_info["icon"].text_color = k_info["accent_getter"](p)
            k_info["titulo"].text_color = p["text_muted"]
            k_info["valor"].text_color = k_info["valor_color_getter"](p)
            k_info["sub"].text_color = p["text_muted"]

        for a_info in self._accion_cards:
            a_info["card"].md_bg_color = a_info["card_bg_getter"](p)
            a_info["card"].line_color = a_info["border_color_getter"](p)
            a_info["badge"].md_bg_color = a_info["badge_bg_getter"](p)
            a_info["icon"].text_color = a_info["icon_color_getter"](p)
            a_info["label"].text_color = a_info["text_color_getter"](p)

        self.btn_filtro_ventas.md_bg_color = p["card_surface"]
        self.btn_filtro_ventas.line_color = p["border_subtle"]
        self.lbl_filtro_ventas.text_color = p["navy_brand"]
        self.ico_filtro.text_color = p["navy_brand"]

        if self._ventas_cache or self.ultimas_ventas_list.children:
            self._render_ultimas_ventas()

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
            self.kpi_grid.cols = 2
            self.kpi_grid.height = dp(240)
            self.acciones_grid.cols = 2
            self.acciones_grid.height = dp(202)
        else:
            self.kpi_grid.cols = 4
            self.kpi_grid.height = dp(116)
            self.acciones_grid.cols = 4
            self.acciones_grid.height = dp(98)

    def _crear_kpi_card(
        self,
        titulo,
        valor_inicial,
        subtitulo_inicial,
        icono,
        accent_getter,
        valor_color_getter,
        on_click,
    ):
        p = get_paleta()
        card = MDCard(
            orientation="vertical",
            padding=[dp(12), dp(10), dp(10), dp(10)],
            spacing=dp(6),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            on_release=on_click,
        )

        top_row = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(22),
            spacing=dp(6),
        )
        ico_w = MDIcon(
            icon=icono,
            size_hint_x=None,
            width=dp(18),
            font_size="17sp",
            theme_text_color="Custom",
            text_color=accent_getter(p),
            pos_hint={"center_y": 0.5},
        )
        lbl_tit = MDLabel(
            text=titulo,
            font_size="12.5sp",
            bold=True,
            shorten=False,
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        top_row.add_widget(ico_w)
        top_row.add_widget(lbl_tit)

        lbl_valor = MDLabel(
            text=valor_inicial,
            font_style="H5",
            bold=True,
            theme_text_color="Custom",
            text_color=valor_color_getter(p),
        )

        lbl_sub = MDLabel(
            text=subtitulo_inicial,
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(16),
            shorten=True,
        )

        card.add_widget(top_row)
        card.add_widget(lbl_valor)
        card.add_widget(lbl_sub)

        self._neutral_kpi_cards.append(
            {
                "card": card,
                "icon": ico_w,
                "titulo": lbl_tit,
                "valor": lbl_valor,
                "sub": lbl_sub,
                "accent_getter": accent_getter,
                "valor_color_getter": valor_color_getter,
            }
        )
        return card, lbl_valor, lbl_sub

    def _crear_accion_card(
        self,
        titulo,
        icono,
        card_bg_getter,
        badge_bg_getter,
        icon_color_getter,
        text_color_getter,
        border_color_getter,
        destino,
    ):
        p = get_paleta()
        card = MDCard(
            orientation="vertical",
            padding=[dp(10), dp(12), dp(10), dp(10)],
            spacing=dp(6),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            line_color=border_color_getter(p),
            md_bg_color=card_bg_getter(p),
            on_release=lambda x, dest=destino: self.ir_a_pantalla(dest),
        )

        badge_wrapper = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint_y=None,
            height=dp(44),
        )
        badge = MDCard(
            size_hint=(None, None),
            size=(dp(44), dp(44)),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=badge_bg_getter(p),
        )
        b_center = AnchorLayout(anchor_x="center", anchor_y="center")
        ico_w = MDIcon(
            icon=icono,
            halign="center",
            valign="center",
            font_size="22sp",
            size_hint=(None, None),
            size=(dp(24), dp(24)),
            theme_text_color="Custom",
            text_color=icon_color_getter(p),
        )
        b_center.add_widget(ico_w)
        badge.add_widget(b_center)
        badge_wrapper.add_widget(badge)

        lbl = MDLabel(
            text=titulo,
            font_style="Subtitle2",
            bold=True,
            halign="center",
            theme_text_color="Custom",
            text_color=text_color_getter(p),
            size_hint_y=None,
            height=dp(20),
            shorten=True,
        )

        card.add_widget(badge_wrapper)
        card.add_widget(lbl)

        self._accion_cards.append(
            {
                "card": card,
                "badge": badge,
                "icon": ico_w,
                "label": lbl,
                "card_bg_getter": card_bg_getter,
                "badge_bg_getter": badge_bg_getter,
                "icon_color_getter": icon_color_getter,
                "text_color_getter": text_color_getter,
                "border_color_getter": border_color_getter,
            }
        )
        return card

    def on_pre_enter(self, *args):
        self.aplicar_tema()
        self._adaptar_layout()
        self._actualizar_encabezado_usuario()

        if self._evento_refresh:
            self._evento_refresh.cancel()
        self._evento_refresh = Clock.schedule_once(
            lambda dt: self.actualizar_dashboard(), 0.02
        )

    def _actualizar_encabezado_usuario(self):
        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None

        if usuario:
            nombre_completo = str(usuario.get("nombre") or "Usuario").strip()
            primer_nombre = nombre_completo.split()[0] if nombre_completo else "Usuario"
            rol_raw = str(usuario.get("rol") or "admin").strip().lower()
            rol_texto = "Cajero" if rol_raw == "cajero" else "Administrador"
            negocio = str(usuario.get("negocio") or "Mi Negocio").strip()
            self.lbl_saludo.text = f"¡Hola, {primer_nombre}!"
            self.lbl_subtitulo.text = f"{rol_texto} • {negocio}"
        else:
            usuarios = database.get_usuarios()
            if usuarios:
                u0 = usuarios[0]
                primer_nombre = str(u0.get("nombre") or "Administrador").split()[0]
                rol_raw = str(u0.get("rol") or "admin").lower()
                rol_texto = "Cajero" if rol_raw == "cajero" else "Administrador"
                negocio = str(u0.get("negocio") or "Mi Negocio")
                self.lbl_saludo.text = f"¡Hola, {primer_nombre}!"
                self.lbl_subtitulo.text = f"{rol_texto} • {negocio}"
            else:
                self.lbl_saludo.text = "¡Hola, Administrador!"
                self.lbl_subtitulo.text = "Administrador • Mi Negocio"

    def actualizar_dashboard(self):
        self._evento_refresh = None
        p = get_paleta()
        try:
            resumen = database.get_dashboard_resumen(limite_stock=5, limite_ventas=25)

            ventas_hoy = float(resumen["ventas_hoy"])
            tickets_hoy = int(resumen["tickets_hoy"])
            gastos_hoy = float(resumen["gastos_hoy"])
            total_productos = int(resumen["total_productos"])
            stock_bajo = int(resumen["stock_bajo"])
            balance_hoy = float(resumen["balance_hoy"])

            self.lbl_ventas_hoy.text = f"${ventas_hoy:.2f}"
            self.lbl_ventas_sub.text = f"{tickets_hoy} venta(s) hoy"

            self.lbl_gastos_hoy.text = f"${gastos_hoy:.2f}"
            self.lbl_gastos_sub.text = "Egresos del día"

            self.lbl_total_productos.text = str(total_productos)
            self.lbl_prods_sub.text = "En catálogo"

            self.lbl_stock_bajo.text = str(stock_bajo)
            self.lbl_stock_sub.text = "≤ 5 unidades"

            signo_bal = "-" if balance_hoy < 0 else ""
            self.lbl_balance_hoy.text = f"Balance Hoy: {signo_bal}${abs(balance_hoy):.2f}"
            if balance_hoy < 0:
                self.lbl_balance_hoy.text_color = p["coral_alert"]
                self.balance_pill.md_bg_color = p["coral_soft"]
            else:
                self.lbl_balance_hoy.text_color = p["emerald_brand"]
                self.balance_pill.md_bg_color = p["emerald_soft"]

            self._aplicar_alertas_ui(resumen["alertas"])
            self._ventas_cache = list(resumen["ultimas_ventas"] or [])
            self._render_ultimas_ventas()
        except Exception as e:
            self._mostrar_dialogo("Error al actualizar Dashboard", str(e))

    def _abrir_busqueda_modal(self):
        p = get_paleta()
        self._cerrar_dialogo()
        campo_busqueda = MDTextField(
            hint_text="Nombre o código del producto...",
            mode="rectangle",
        )
        lbl_resultado = MDLabel(
            text="Escribe para consultar precio y disponibilidad.",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
        )

        def al_escribir(instancia, texto):
            termino = str(texto or "").strip()
            if not termino:
                lbl_resultado.text = "Escribe para consultar precio y disponibilidad."
                return
            resultados = database.buscar_productos(termino)
            if not resultados:
                lbl_resultado.text = f"Sin resultados para '{termino}'."
                return
            lineas = []
            for prod in resultados[:5]:
                precio = float(prod.get("precio_venta") or prod.get("precio") or 0.0)
                stock = int(prod.get("stock") or 0)
                estado = "AGOTADO" if stock == 0 else f"Stock: {stock}"
                lineas.append(f"• {prod.get('nombre', 'Producto')} — ${precio:.2f} ({estado})")
            lbl_resultado.text = "\n".join(lineas)

        campo_busqueda.bind(text=al_escribir)

        box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(10),
            size_hint_y=None,
            height=dp(155),
            padding=[0, dp(6), 0, 0],
        )
        box.add_widget(campo_busqueda)
        box.add_widget(lbl_resultado)

        self.dialog = MDDialog(
            title="Consulta Rápida de Producto",
            type="custom",
            content_cls=box,
            buttons=[
                MDRoundFlatButton(
                    text="CERRAR",
                    on_release=lambda x: self._cerrar_dialogo(),
                ),
                MDFillRoundFlatButton(
                    text="IR A COBRAR",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: (
                        self._cerrar_dialogo(),
                        self.ir_a_pantalla("pos"),
                    ),
                ),
            ],
        )
        self.dialog.open()

    def abrir_menu_filtro_ventas(self, caller):
        opciones = ["Todas", "Efectivo", "Transferencia"]
        items = [
            {
                "text": opcion,
                "viewclass": "OneLineListItem",
                "height": dp(44),
                "on_release": lambda x=opcion: self.seleccionar_filtro_ventas(x),
            }
            for opcion in opciones
        ]
        if self.menu_filtro_metodo:
            self.menu_filtro_metodo.dismiss()
        self.menu_filtro_metodo = MDDropdownMenu(
            caller=caller,
            items=items,
            width_mult=2.6,
            radius=[dp(12)],
        )
        self.menu_filtro_metodo.open()

    def seleccionar_filtro_ventas(self, opcion):
        if self.menu_filtro_metodo:
            self.menu_filtro_metodo.dismiss()
        self.filtro_metodo_actual = opcion
        self.lbl_filtro_ventas.text = opcion

        anchos = {
            "Todas": dp(116),
            "Efectivo": dp(122),
            "Transferencia": dp(152),
        }
        self.btn_filtro_ventas.width = anchos.get(opcion, dp(122))
        self._render_ultimas_ventas()

    def _aplicar_alertas_ui(self, alertas):
        self._alertas_actuales = list(alertas or [])
        cantidad = len(self._alertas_actuales)
        if cantidad > 0:
            self.lbl_badge_alertas.text = str(cantidad if cantidad <= 99 else "99+")
            self.badge_card.opacity = 1
            self.btn_bell.icon = "bell-ring-outline"
            self.lbl_banner_alertas.text = (
                f"Alerta de inventario: {cantidad} producto(s) con stock bajo o agotado"
            )
            self.banner_alertas.height = dp(36)
            self.banner_alertas.opacity = 1
            self.banner_alertas.disabled = False
        else:
            self.lbl_badge_alertas.text = "0"
            self.badge_card.opacity = 0
            self.btn_bell.icon = "bell-outline"
            self.banner_alertas.height = 0
            self.banner_alertas.opacity = 0
            self.banner_alertas.disabled = True

    def _formatear_fecha_venta(self, fecha_str):
        texto = str(fecha_str or "").strip()
        if not texto:
            return "Hoy"
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(texto[:19], fmt)
                return dt.strftime("%d/%m/%Y • %I:%M %p")
            except ValueError:
                continue
        return texto

    def _render_ultimas_ventas(self):
        p = get_paleta()
        self.ultimas_ventas_list.clear_widgets()
        filtro_actual = self.filtro_metodo_actual.lower()

        ventas_filtradas = []
        for v in self._ventas_cache:
            metodo = str(v.get("metodo_pago") or "Efectivo").strip().lower()
            if filtro_actual == "todas" or filtro_actual in metodo:
                ventas_filtradas.append(v)

        if not ventas_filtradas:
            self.ultimas_ventas_list.add_widget(
                MDCard(
                    orientation="vertical",
                    size_hint_y=None,
                    height=dp(58),
                    padding=[dp(14), dp(10), dp(14), dp(10)],
                    radius=[dp(16)],
                    elevation=0,
                    ripple_behavior=False,
                    md_bg_color=p["card_surface"],
                    line_color=p["border_subtle"],
                )
            )
            self.ultimas_ventas_list.children[-1].add_widget(
                MDLabel(
                    text="No hay ventas registradas para este filtro hoy.",
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                )
            )
            return

        for v in ventas_filtradas[:10]:
            metodo = str(v.get("metodo_pago") or "Efectivo").strip()
            total = float(v.get("total") or 0.0)
            vid = v.get("id", 0)
            fecha_fmt = self._formatear_fecha_venta(v.get("fecha"))
            es_transf = "transf" in metodo.lower()

            row_card = MDCard(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(60),
                padding=[dp(12), dp(8), dp(12), dp(8)],
                spacing=dp(10),
                radius=[dp(16)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["card_surface"],
                line_color=p["border_subtle"],
            )

            ico_box = MDCard(
                size_hint=(None, None),
                size=(dp(38), dp(38)),
                radius=[dp(12)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=CYAN_SOFT_DARK
                if (es_transf and p["modo"] == "oscuro")
                else (CYAN_SOFT if es_transf else p["emerald_soft"]),
                pos_hint={"center_y": 0.5},
            )
            ic_center = AnchorLayout(anchor_x="center", anchor_y="center")
            ic_center.add_widget(
                MDIcon(
                    icon="bank-transfer" if es_transf else "check-circle-outline",
                    halign="center",
                    valign="center",
                    font_size="20sp",
                    size_hint=(None, None),
                    size=(dp(22), dp(22)),
                    theme_text_color="Custom",
                    text_color=CYAN_TECH if es_transf else p["emerald_brand"],
                )
            )
            ico_box.add_widget(ic_center)

            info_box = MDBoxLayout(
                orientation="vertical",
                spacing=dp(2),
                pos_hint={"center_y": 0.5},
            )
            info_box.add_widget(
                MDLabel(
                    text=f"#{int(vid or 0):04d} • {metodo}",
                    font_style="Subtitle2",
                    bold=True,
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                    shorten=True,
                )
            )
            info_box.add_widget(
                MDLabel(
                    text=fecha_fmt,
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    shorten=True,
                )
            )

            monto_pill = MDCard(
                size_hint=(None, None),
                size=(dp(92), dp(30)),
                radius=[dp(12)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["emerald_soft"],
                pos_hint={"center_y": 0.5},
            )
            m_center = AnchorLayout(anchor_x="center", anchor_y="center")
            m_center.add_widget(
                MDLabel(
                    text=f"+${total:.2f}",
                    font_style="Subtitle2",
                    bold=True,
                    halign="center",
                    valign="center",
                    size_hint=(None, None),
                    size=(dp(84), dp(22)),
                    theme_text_color="Custom",
                    text_color=p["emerald_brand"],
                )
            )
            monto_pill.add_widget(m_center)

            row_card.add_widget(ico_box)
            row_card.add_widget(info_box)
            row_card.add_widget(monto_pill)
            self.ultimas_ventas_list.add_widget(row_card)

    def mostrar_dialogo_alertas(self):
        p = get_paleta()
        self._cerrar_dialogo()
        if not self._alertas_actuales:
            self._mostrar_dialogo(
                "Inventario al día",
                "No hay productos con stock bajo o agotado en este momento.",
            )
            return

        lineas = []
        for item in self._alertas_actuales[:10]:
            nombre = item.get("nombre", "Producto")
            stock = int(item.get("stock") or 0)
            estado = "AGOTADO" if stock == 0 else f"{stock} und."
            lineas.append(f"• {nombre}: {estado}")

        self.dialog = MDDialog(
            title="Alertas de Stock Bajo",
            text="\n".join(lineas),
            buttons=[
                MDRoundFlatButton(
                    text="CERRAR",
                    on_release=lambda x: self._cerrar_dialogo(),
                ),
                MDFillRoundFlatButton(
                    text="IR A INVENTARIO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: (
                        self._cerrar_dialogo(),
                        self.ir_a_pantalla("inventory"),
                    ),
                ),
            ],
        )
        self.dialog.open()

    def _mostrar_dialogo(self, titulo, mensaje):
        p = get_paleta()
        self._cerrar_dialogo()
        self.dialog = MDDialog(
            title=titulo,
            text=mensaje,
            buttons=[
                MDFillRoundFlatButton(
                    text="ENTENDIDO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self._cerrar_dialogo(),
                )
            ],
        )
        self.dialog.open()

    def _cerrar_dialogo(self):
        if self.dialog:
            try:
                self.dialog.dismiss()
            except Exception:
                pass
            self.dialog = None

    def cerrar_sesion(self):
        app = App.get_running_app()
        if app:
            app.usuario_actual = None
        self.ir_a_pantalla("login")

    def ir_a_pantalla(self, nombre):
        if not self.manager:
            return
        try:
            if hasattr(self.manager, "ir_a"):
                self.manager.ir_a(nombre)
            elif self.manager.has_screen(nombre):
                self.manager.current = nombre
        except Exception as e:
            print(f"[Dashboard] Error navegando a '{nombre}': {e}")
            print(traceback.format_exc())
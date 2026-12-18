import datetime
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel, MDIcon
from kivymd.uix.textfield import MDTextField
from kivymd.uix.button import MDFillRoundFlatButton, MDRoundFlatButton, MDIconButton
from kivymd.uix.dialog import MDDialog
from kivy.uix.screenmanager import Screen
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.app import App
from kivy.metrics import dp
import database
from theme_utils import get_paleta

try:
    import mobile_utils
except ImportError:
    mobile_utils = None


CYAN_TECH = (0.020, 0.520, 0.800, 1)
AMBER_TECH = (0.920, 0.480, 0.060, 1)


class CampoCuadreRapido(MDTextField):
    """Campo numérico que se limpia al tocarlo para escribir directo sin borrar."""

    def __init__(self, valor_defecto="0.00", on_value_change=None, **kwargs):
        super().__init__(**kwargs)
        self._valor_defecto = valor_defecto
        self._valor_previo = valor_defecto
        self._on_value_change = on_value_change
        self.bind(focus=self._al_cambiar_foco)

    def _al_cambiar_foco(self, instance, tiene_foco):
        if tiene_foco:
            self._valor_previo = self.text.strip() or self._valor_defecto
            Clock.schedule_once(self._limpiar_al_enfocar, 0.01)
        else:
            texto = self.text.strip()
            if not texto or texto == ".":
                self.text = self._valor_previo
            else:
                try:
                    val = float(texto)
                    self.text = f"{max(0.0, val):.2f}"
                except ValueError:
                    self.text = self._valor_previo
            if self._on_value_change:
                self._on_value_change()

    def _limpiar_al_enfocar(self, dt):
        if self.focus:
            self.text = ""


class ClosureScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.ventas_efec = 0.0
        self.ventas_transf = 0.0
        self.total_ventas = 0.0
        self.tickets_hoy = 0

        self.gastos_efec = 0.0
        self.gastos_transf = 0.0
        self.total_gastos = 0.0
        self.gastos_hoy_lista = []

        self.efectivo_esperado = 0.0
        self.transf_esperada = 0.0

        self.reporte_dialog = None
        self.gasto_dialog = None
        self._bloqueando_eventos = False
        self._modo_movil_actual = None

        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box = MDBoxLayout(
            orientation="vertical", md_bg_color=p["bg_canvas"]
        )

        # ---------------------------------------------------------
        # 1. ENCABEZADO SUPERIOR
        # ---------------------------------------------------------
        self.header_box = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(64),
            padding=[dp(8), dp(8), dp(14), dp(8)],
            spacing=dp(6),
            md_bg_color=p["card_surface"],
        )

        self.btn_back = MDIconButton(
            icon="arrow-left",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.volver_segun_rol(),
        )

        title_box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(2),
            pos_hint={"center_y": 0.5},
        )
        self.lbl_titulo = MDLabel(
            text="Cierre y Arqueo de Caja",
            font_style="H6",
            bold=True,
            shorten=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
        )
        self.lbl_subtitulo = MDLabel(
            text="Administrador • VentaFácil",
            font_style="Caption",
            shorten=True,
            theme_text_color="Custom",
            text_color=p["text_muted"],
        )
        title_box.add_widget(self.lbl_titulo)
        title_box.add_widget(self.lbl_subtitulo)

        self.btn_auto_cuadrar = MDRoundFlatButton(
            text="Cuadre Perfecto",
            icon="check-decagram",
            font_size="12sp",
            size_hint_x=None,
            line_color=p["emerald_brand"],
            text_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.aplicar_cuadre_perfecto(),
        )

        self.btn_tema = MDIconButton(
            icon="white-balance-sunny" if es_oscuro else "weather-night",
            icon_size="20sp",
            size_hint=(None, None),
            size=(dp(38), dp(38)),
            pos_hint={"center_y": 0.5},
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            on_release=lambda x: self._alternar_tema(),
        )

        self.btn_refresh = MDIconButton(
            icon="refresh",
            size_hint=(None, None),
            size=(dp(38), dp(38)),
            pos_hint={"center_y": 0.5},
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            on_release=lambda x: self.cargar_datos_dia(auto_cuadrar=True),
        )

        self.header_box.add_widget(self.btn_back)
        self.header_box.add_widget(title_box)
        self.header_box.add_widget(self.btn_auto_cuadrar)
        self.header_box.add_widget(self.btn_tema)
        self.header_box.add_widget(self.btn_refresh)
        self.root_box.add_widget(self.header_box)

        # ---------------------------------------------------------
        # 2. CONTENIDO PRINCIPAL DESPLAZABLE
        # ---------------------------------------------------------
        scroll = MDScrollView(
            do_scroll_x=False, do_scroll_y=True, scroll_timeout=60
        )
        self.body = MDBoxLayout(
            orientation="vertical",
            padding=[dp(16), dp(12), dp(16), dp(18)],
            spacing=dp(12),
            size_hint_y=None,
        )
        self.body.bind(minimum_height=self.body.setter("height"))

        # --- TARJETAS KPI SUPERIORES ---
        self.kpi_grid = MDGridLayout(
            cols=4,
            spacing=dp(10),
            size_hint_y=None,
            height=dp(112),
        )

        (
            self.card_efec,
            self.lbl_kpi_efec,
            self.lbl_kpi_efec_sub,
            self._ico_efec,
            self._tit_efec,
        ) = self._crear_kpi_card(
            "Ventas Efectivo",
            "$0.00",
            "0 ticket(s) hoy",
            "cash",
            p["emerald_brand"],
            destacada=True,
        )
        (
            self.card_transf,
            self.lbl_kpi_transf,
            self.lbl_kpi_transf_sub,
            self._ico_transf,
            self._tit_transf,
        ) = self._crear_kpi_card(
            "Transferencias",
            "$0.00",
            "Pagos bancarios",
            "bank-transfer",
            CYAN_TECH,
        )
        (
            self.card_gastos,
            self.lbl_kpi_gastos,
            self.lbl_kpi_gastos_sub,
            self._ico_gastos,
            self._tit_gastos,
        ) = self._crear_kpi_card(
            "Gastos Hoy",
            "$0.00",
            "Efec: $0.00 • Transf: $0.00",
            "receipt-text-outline",
            AMBER_TECH,
        )
        (
            self.card_total,
            self.lbl_kpi_total,
            self.lbl_kpi_total_sub,
            self._ico_total,
            self._tit_total,
        ) = self._crear_kpi_card(
            "Total Vendido",
            "$0.00",
            "Efectivo + Transf.",
            "cash-register",
            p["navy_brand"],
        )

        self.kpi_grid.add_widget(self.card_efec)
        self.kpi_grid.add_widget(self.card_transf)
        self.kpi_grid.add_widget(self.card_gastos)
        self.kpi_grid.add_widget(self.card_total)
        self.body.add_widget(self.kpi_grid)

        # ---------------------------------------------------------
        # 3. RESUMEN DE FUSIÓN: INGRESOS + BASE - GASTOS DEL TURNO
        # ---------------------------------------------------------
        self.fusion_card = MDCard(
            orientation="vertical",
            padding=[dp(14), dp(12), dp(14), dp(12)],
            spacing=dp(10),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            size_hint_y=None,
        )
        self.fusion_card.bind(minimum_height=self.fusion_card.setter("height"))

        fusion_top = MDBoxLayout(
            orientation="horizontal", size_hint_y=None, height=dp(30)
        )
        self.lbl_fusion_titulo = MDLabel(
            text="Resumen del Turno (Base + Ventas - Gastos)",
            font_style="Subtitle1",
            bold=True,
            shorten=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.btn_add_gasto = MDRoundFlatButton(
            text="+ Gasto Rápido",
            font_size="12sp",
            line_color=AMBER_TECH,
            text_color=AMBER_TECH,
            pos_hint={"center_y": 0.5},
            on_release=self.abrir_dialogo_gasto_rapido,
        )
        fusion_top.add_widget(self.lbl_fusion_titulo)
        fusion_top.add_widget(self.btn_add_gasto)
        self.fusion_card.add_widget(fusion_top)

        self.resumen_pills_grid = MDGridLayout(
            cols=3,
            spacing=dp(10),
            size_hint_y=None,
            height=dp(78),
        )

        (
            self.pill_ef,
            self.lbl_res_efec_val,
            self.lbl_res_efec_det,
            self._tit_res_ef,
        ) = self._crear_mini_resumen(
            titulo="Efectivo Esperado",
            valor="$10.00",
            detalle="Base $10.00 + $0.00 - $0.00",
            bg=p["emerald_soft"],
            color_titulo=p["emerald_brand"],
        )
        (
            self.pill_tr,
            self.lbl_res_transf_val,
            self.lbl_res_transf_det,
            self._tit_res_tr,
        ) = self._crear_mini_resumen(
            titulo="Banco / Transf.",
            valor="$0.00",
            detalle="Ventas $0.00 - Gastos $0.00",
            bg=p["key_bg"],
            color_titulo=CYAN_TECH,
        )
        (
            self.pill_nt,
            self.lbl_res_neto_val,
            self.lbl_res_neto_det,
            self._tit_res_nt,
        ) = self._crear_mini_resumen(
            titulo="Flujo Neto Día",
            valor="$0.00",
            detalle="Ventas $0.00 - Gastos $0.00",
            bg=p["bg_canvas"],
            color_titulo=p["navy_brand"],
        )

        self.resumen_pills_grid.add_widget(self.pill_ef)
        self.resumen_pills_grid.add_widget(self.pill_tr)
        self.resumen_pills_grid.add_widget(self.pill_nt)
        self.fusion_card.add_widget(self.resumen_pills_grid)

        self.gastos_lista_box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(4),
            size_hint_y=None,
        )
        self.gastos_lista_box.bind(
            minimum_height=self.gastos_lista_box.setter("height")
        )
        self.fusion_card.add_widget(self.gastos_lista_box)

        self.body.add_widget(self.fusion_card)

        # ---------------------------------------------------------
        # 4. CONTEO FÍSICO RÁPIDO
        # ---------------------------------------------------------
        self.arqueo_card = MDCard(
            orientation="vertical",
            padding=[dp(14), dp(14), dp(14), dp(14)],
            spacing=dp(12),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            size_hint_y=None,
        )
        self.arqueo_card.bind(minimum_height=self.arqueo_card.setter("height"))

        self.lbl_sec1 = MDLabel(
            text="1. Conteo Físico de Efectivo en Cajón",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
            size_hint_y=None,
            height=dp(22),
        )
        self.arqueo_card.add_widget(self.lbl_sec1)

        self.efec_inputs_grid = MDGridLayout(
            cols=2,
            spacing=dp(14),
            size_hint_y=None,
            height=dp(112),
        )

        col_base = MDBoxLayout(orientation="vertical", spacing=dp(6))
        self.lbl_col_base = MDLabel(
            text="Base / Fondo inicial en caja ($)",
            font_style="Caption",
            bold=True,
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(16),
        )
        col_base.add_widget(self.lbl_col_base)

        row_base = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(4),
            size_hint_y=None,
            height=dp(48),
        )
        self.txt_base = CampoCuadreRapido(
            valor_defecto="10.00",
            on_value_change=self.recalcular_cuadre,
            hint_text="Escribe base...",
            text="10.00",
            icon_left="cash-register",
            mode="round",
            input_filter="float",
            size_hint_y=None,
            height=dp(46),
        )
        self.txt_base.bind(text=self.on_cambio_valores)
        self.btn_clear_base = MDIconButton(
            icon="close-circle-outline",
            icon_size="19sp",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._poner_cero_campo(self.txt_base),
        )
        row_base.add_widget(self.txt_base)
        row_base.add_widget(self.btn_clear_base)
        col_base.add_widget(row_base)
        col_base.add_widget(MDBoxLayout(size_hint_y=None, height=dp(32)))

        col_efec = MDBoxLayout(orientation="vertical", spacing=dp(6))
        self.lbl_col_efec = MDLabel(
            text="Efectivo físico contado ($)",
            font_style="Caption",
            bold=True,
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
            size_hint_y=None,
            height=dp(16),
        )
        col_efec.add_widget(self.lbl_col_efec)

        row_efec = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint_y=None,
            height=dp(48),
        )
        self.txt_efectivo = CampoCuadreRapido(
            valor_defecto="0.00",
            on_value_change=self.recalcular_cuadre,
            hint_text="Escribe monto...",
            text="0.00",
            icon_left="cash",
            mode="round",
            input_filter="float",
            size_hint_y=None,
            height=dp(46),
        )
        self.txt_efectivo.bind(text=self.on_cambio_valores)

        self.btn_clear_efec = MDIconButton(
            icon="close-circle-outline",
            icon_size="19sp",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._poner_cero_campo(self.txt_efectivo),
        )

        self.btn_exacto_efec = MDRoundFlatButton(
            text="Exacto ($10.00)",
            font_size="12sp",
            line_color=p["emerald_brand"],
            text_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.cuadrar_efectivo_exacto(),
        )
        row_efec.add_widget(self.txt_efectivo)
        row_efec.add_widget(self.btn_clear_efec)
        row_efec.add_widget(self.btn_exacto_efec)
        col_efec.add_widget(row_efec)

        quick_cash_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint_y=None,
            height=dp(32),
        )
        self.lbl_sumar_rapido = MDLabel(
            text="Sumar:",
            font_style="Caption",
            bold=True,
            size_hint_x=None,
            width=dp(46),
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        quick_cash_row.add_widget(self.lbl_sumar_rapido)

        self._btns_billete = []
        for monto_billete in (1, 5, 10, 20):
            b_btn = MDRoundFlatButton(
                text=f"+${monto_billete}",
                font_size="11.5sp",
                line_color=p["border_subtle"],
                text_color=p["navy_brand"],
                pos_hint={"center_y": 0.5},
                on_release=lambda x, m=monto_billete: self._sumar_efectivo(m),
            )
            self._btns_billete.append(b_btn)
            quick_cash_row.add_widget(b_btn)

        self.btn_cero_efec = MDRoundFlatButton(
            text="Cero",
            font_size="11.5sp",
            line_color=p["coral_border"],
            text_color=p["coral_alert"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._poner_cero_campo(self.txt_efectivo),
        )
        quick_cash_row.add_widget(self.btn_cero_efec)
        col_efec.add_widget(quick_cash_row)

        self.efec_inputs_grid.add_widget(col_base)
        self.efec_inputs_grid.add_widget(col_efec)
        self.arqueo_card.add_widget(self.efec_inputs_grid)

        self.res_efec_box = MDCard(
            orientation="horizontal",
            padding=[dp(12), dp(8), dp(12), dp(8)],
            radius=[dp(12)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["emerald_soft"],
            size_hint_y=None,
            height=dp(44),
        )
        self.lbl_efec_esperado = MDLabel(
            text="Efectivo esperado: $10.00",
            font_style="Caption",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.lbl_dif_efec = MDLabel(
            text="Cuadrado ($0.00)",
            font_style="Subtitle2",
            bold=True,
            halign="right",
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.res_efec_box.add_widget(self.lbl_efec_esperado)
        self.res_efec_box.add_widget(self.lbl_dif_efec)
        self.arqueo_card.add_widget(self.res_efec_box)

        # ---------------------------------------------------------
        # SECCIÓN 2: TRANSFERENCIAS BANCARIAS
        # ---------------------------------------------------------
        self.lbl_sec2 = MDLabel(
            text="2. Arqueo de Transferencias Bancarias ($)",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=CYAN_TECH,
            size_hint_y=None,
            height=dp(24),
        )
        self.arqueo_card.add_widget(self.lbl_sec2)

        transf_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(48),
        )
        self.txt_transferencia = CampoCuadreRapido(
            valor_defecto="0.00",
            on_value_change=self.recalcular_cuadre,
            hint_text="Transferencias verificadas ($)",
            text="0.00",
            icon_left="bank-check",
            mode="round",
            input_filter="float",
            size_hint_y=None,
            height=dp(46),
        )
        self.txt_transferencia.bind(text=self.on_cambio_valores)

        self.btn_clear_transf = MDIconButton(
            icon="close-circle-outline",
            icon_size="19sp",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._poner_cero_campo(self.txt_transferencia),
        )

        self.btn_exacto_transf = MDRoundFlatButton(
            text="Exacto ($0.00)",
            font_size="12sp",
            line_color=CYAN_TECH,
            text_color=CYAN_TECH,
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.cuadrar_transferencia_exacta(),
        )
        transf_row.add_widget(self.txt_transferencia)
        transf_row.add_widget(self.btn_clear_transf)
        transf_row.add_widget(self.btn_exacto_transf)
        self.arqueo_card.add_widget(transf_row)

        self.res_transf_box = MDCard(
            orientation="horizontal",
            padding=[dp(12), dp(8), dp(12), dp(8)],
            radius=[dp(12)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["emerald_soft"],
            size_hint_y=None,
            height=dp(44),
        )
        self.lbl_transf_esperada = MDLabel(
            text="Transferencias esperadas: $0.00",
            font_style="Caption",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.lbl_dif_transf = MDLabel(
            text="Cuadrado ($0.00)",
            font_style="Subtitle2",
            bold=True,
            halign="right",
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.res_transf_box.add_widget(self.lbl_transf_esperada)
        self.res_transf_box.add_widget(self.lbl_dif_transf)
        self.arqueo_card.add_widget(self.res_transf_box)

        self.balance_card = MDCard(
            orientation="horizontal",
            padding=[dp(14), dp(10), dp(14), dp(10)],
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["emerald_soft"],
            size_hint_y=None,
            height=dp(50),
        )
        self.lbl_total_fisico_vs_esp = MDLabel(
            text="Arqueo Total ($10.00 / $10.00):",
            font_style="Subtitle2",
            bold=True,
            size_hint_x=0.55,
            shorten=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.lbl_balance_general = MDLabel(
            text="CUADRE PERFECTO ($0.00)",
            font_style="Subtitle2",
            bold=True,
            halign="right",
            size_hint_x=0.45,
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.balance_card.add_widget(self.lbl_total_fisico_vs_esp)
        self.balance_card.add_widget(self.lbl_balance_general)
        self.arqueo_card.add_widget(self.balance_card)

        self.txt_observaciones = MDTextField(
            hint_text="Observaciones del cierre (opcional)",
            icon_left="note-text-outline",
            mode="round",
            size_hint_y=None,
            height=dp(46),
        )
        self.arqueo_card.add_widget(self.txt_observaciones)
        self.body.add_widget(self.arqueo_card)

        scroll.add_widget(self.body)
        self.root_box.add_widget(scroll)

        # ---------------------------------------------------------
        # 5. BARRA INFERIOR FIJA
        # ---------------------------------------------------------
        self.footer_box = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(68),
            padding=[dp(16), dp(10), dp(16), dp(10)],
            md_bg_color=p["card_surface"],
        )
        self.btn_cerrar_caja = MDFillRoundFlatButton(
            text="REALIZAR CIERRE DE CAJA Y VER REPORTE",
            icon="check-circle",
            font_size="14sp",
            size_hint=(1, None),
            height=dp(48),
            md_bg_color=p["emerald_brand"],
            text_color=(1, 1, 1, 1),
            on_release=self.realizar_cierre_y_mostrar,
        )
        self.footer_box.add_widget(self.btn_cerrar_caja)
        self.root_box.add_widget(self.footer_box)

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
        self.header_box.md_bg_color = p["card_surface"]
        self.btn_back.text_color = p["navy_brand"]
        self.lbl_titulo.text_color = p["navy_brand"]
        self.lbl_subtitulo.text_color = p["text_muted"]
        self.btn_auto_cuadrar.line_color = p["emerald_brand"]
        self.btn_auto_cuadrar.text_color = p["emerald_brand"]
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]
        self.btn_refresh.text_color = p["navy_brand"]

        # KPI 1 destacada
        self.card_efec.md_bg_color = p["emerald_brand"]
        self.card_efec.line_color = p["emerald_brand"]
        self._ico_efec.text_color = (1, 1, 1, 0.95)
        self._tit_efec.text_color = (1, 1, 1, 0.95)
        self.lbl_kpi_efec.text_color = (1, 1, 1, 1)
        self.lbl_kpi_efec_sub.text_color = (1, 1, 1, 0.90)

        # KPIs 2, 3 y 4
        for card, ico, tit, val_lbl, sub_lbl, acc in [
            (
                self.card_transf,
                self._ico_transf,
                self._tit_transf,
                self.lbl_kpi_transf,
                self.lbl_kpi_transf_sub,
                CYAN_TECH,
            ),
            (
                self.card_gastos,
                self._ico_gastos,
                self._tit_gastos,
                self.lbl_kpi_gastos,
                self.lbl_kpi_gastos_sub,
                AMBER_TECH,
            ),
            (
                self.card_total,
                self._ico_total,
                self._tit_total,
                self.lbl_kpi_total,
                self.lbl_kpi_total_sub,
                p["navy_brand"],
            ),
        ]:
            card.md_bg_color = p["card_surface"]
            card.line_color = p["border_subtle"]
            ico.text_color = acc
            tit.text_color = p["text_muted"]
            val_lbl.text_color = acc
            sub_lbl.text_color = p["text_muted"]

        # Resumen del turno
        self.fusion_card.md_bg_color = p["card_surface"]
        self.fusion_card.line_color = p["border_subtle"]
        self.lbl_fusion_titulo.text_color = p["navy_brand"]

        self.pill_ef.md_bg_color = p["emerald_soft"]
        self._tit_res_ef.text_color = p["emerald_brand"]
        self.lbl_res_efec_val.text_color = p["navy_brand"]
        self.lbl_res_efec_det.text_color = p["text_muted"]

        self.pill_tr.md_bg_color = p["key_bg"]
        self._tit_res_tr.text_color = CYAN_TECH
        self.lbl_res_transf_val.text_color = p["navy_brand"]
        self.lbl_res_transf_det.text_color = p["text_muted"]

        self.pill_nt.md_bg_color = p["bg_canvas"]
        self._tit_res_nt.text_color = p["navy_brand"]
        self.lbl_res_neto_val.text_color = p["navy_brand"]
        self.lbl_res_neto_det.text_color = p["text_muted"]

        # Arqueo
        self.arqueo_card.md_bg_color = p["card_surface"]
        self.arqueo_card.line_color = p["border_subtle"]
        self.lbl_sec1.text_color = p["emerald_brand"]
        self.lbl_col_base.text_color = p["text_muted"]
        self.lbl_col_efec.text_color = p["emerald_brand"]
        self.lbl_sumar_rapido.text_color = p["text_muted"]
        self.btn_clear_base.text_color = p["text_muted"]
        self.btn_clear_efec.text_color = p["text_muted"]
        self.btn_exacto_efec.line_color = p["emerald_brand"]
        self.btn_exacto_efec.text_color = p["emerald_brand"]

        for b_btn in self._btns_billete:
            b_btn.line_color = p["border_subtle"]
            b_btn.text_color = p["navy_brand"]

        self.btn_cero_efec.line_color = p["coral_border"]
        self.btn_cero_efec.text_color = p["coral_alert"]

        self.lbl_sec2.text_color = CYAN_TECH
        self.btn_clear_transf.text_color = p["text_muted"]
        self.btn_exacto_transf.line_color = CYAN_TECH
        self.btn_exacto_transf.text_color = CYAN_TECH

        self.footer_box.md_bg_color = p["card_surface"]
        self.btn_cerrar_caja.md_bg_color = p["emerald_brand"]

        self._render_gastos_turno()
        self.recalcular_cuadre()

    def _es_cajero(self):
        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None
        return bool(usuario and str(usuario.get("rol", "")).lower() == "cajero")

    def _navegar_a(self, destino):
        if not self.manager:
            return
        if hasattr(self.manager, "ir_a"):
            self.manager.ir_a(destino)
        elif destino in self.manager.screen_names:
            self.manager.current = destino

    def volver_segun_rol(self):
        destino = "pos" if self._es_cajero() else "dashboard"
        self._navegar_a(destino)

    def cerrar_turno_cajero(self):
        if self.manager and "pos" in self.manager.screen_names:
            pos_screen = self.manager.get_screen("pos")
            if hasattr(pos_screen, "limpiar_carrito"):
                pos_screen.limpiar_carrito()
        app = App.get_running_app()
        if app and hasattr(app, "usuario_actual"):
            app.usuario_actual = None
        self._navegar_a("login")

    def _crear_kpi_card(
        self, titulo, valor, subtitulo, icono, accent_color, destacada=False
    ):
        card = MDCard(
            orientation="vertical",
            padding=[dp(12), dp(10), dp(10), dp(10)],
            spacing=dp(4),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=accent_color if destacada else get_paleta()["card_surface"],
            line_color=accent_color if destacada else get_paleta()["border_subtle"],
        )
        top = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(22),
            spacing=dp(6),
        )
        ico = MDIcon(
            icon=icono,
            size_hint_x=None,
            width=dp(18),
            font_size="17sp",
            theme_text_color="Custom",
            text_color=(1, 1, 1, 0.95) if destacada else accent_color,
            pos_hint={"center_y": 0.5},
        )
        tit = MDLabel(
            text=titulo,
            font_size="12.5sp",
            bold=True,
            shorten=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 0.95) if destacada else get_paleta()["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        top.add_widget(ico)
        top.add_widget(tit)

        lbl_val = MDLabel(
            text=valor,
            font_style="H5",
            bold=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 1) if destacada else accent_color,
        )
        lbl_sub = MDLabel(
            text=subtitulo,
            font_style="Caption",
            shorten=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 0.90) if destacada else get_paleta()["text_muted"],
            size_hint_y=None,
            height=dp(16),
        )
        card.add_widget(top)
        card.add_widget(lbl_val)
        card.add_widget(lbl_sub)
        return card, lbl_val, lbl_sub, ico, tit

    def _crear_mini_resumen(self, titulo, valor, detalle, bg, color_titulo):
        p = get_paleta()
        box = MDCard(
            orientation="vertical",
            padding=[dp(12), dp(10), dp(12), dp(10)],
            spacing=dp(4),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=bg,
        )
        tit = MDLabel(
            text=titulo,
            font_size="11.5sp",
            bold=True,
            shorten=True,
            theme_text_color="Custom",
            text_color=color_titulo,
            size_hint_y=None,
            height=dp(16),
        )
        lbl_v = MDLabel(
            text=valor,
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            size_hint_y=None,
            height=dp(22),
        )
        lbl_d = MDLabel(
            text=detalle,
            font_size="10.5sp",
            shorten=True,
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(15),
        )
        box.add_widget(tit)
        box.add_widget(lbl_v)
        box.add_widget(lbl_d)
        return box, lbl_v, lbl_d, tit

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
            self.kpi_grid.height = dp(232)
            self.resumen_pills_grid.cols = 1
            self.resumen_pills_grid.height = dp(246)
            self.efec_inputs_grid.cols = 1
            self.efec_inputs_grid.height = dp(184)
        else:
            self.kpi_grid.cols = 4
            self.kpi_grid.height = dp(112)
            self.resumen_pills_grid.cols = 3
            self.resumen_pills_grid.height = dp(78)
            self.efec_inputs_grid.cols = 2
            self.efec_inputs_grid.height = dp(112)

    def _poner_cero_campo(self, campo):
        self._bloqueando_eventos = True
        campo._valor_previo = "0.00"
        campo.text = "0.00"
        self._bloqueando_eventos = False
        self.recalcular_cuadre()

    def _sumar_efectivo(self, cantidad):
        actual = self._float_seguro(self.txt_efectivo.text)
        nuevo = round(actual + float(cantidad), 2)
        self._bloqueando_eventos = True
        self.txt_efectivo._valor_previo = f"{nuevo:.2f}"
        self.txt_efectivo.text = f"{nuevo:.2f}"
        self._bloqueando_eventos = False
        self.recalcular_cuadre()

    def _float_seguro(self, texto):
        try:
            val = float((texto or "").strip())
            return val if val >= 0 else 0.0
        except ValueError:
            return 0.0

    def on_pre_enter(self, *args):
        self.aplicar_tema()
        self._adaptar_layout()
        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None
        fecha_hoy = datetime.date.today().strftime("%d/%m/%Y")
        if usuario:
            rol = "Cajero" if usuario.get("rol") == "cajero" else "Administrador"
            nombre = usuario.get("nombre", "Usuario")
            negocio = usuario.get("negocio", "VentaFácil")
            self.lbl_subtitulo.text = f"{nombre} ({rol}) • {negocio} • {fecha_hoy}"
        else:
            self.lbl_subtitulo.text = f"Administrador • VentaFácil • {fecha_hoy}"

        self.cargar_datos_dia(auto_cuadrar=True)

    def cargar_datos_dia(self, auto_cuadrar=True):
        self.ventas_efec = 0.0
        self.ventas_transf = 0.0
        self.tickets_hoy = 0

        try:
            ventas = (
                database.get_ventas_hoy()
                if hasattr(database, "get_ventas_hoy")
                else []
            )
            for v in ventas or []:
                self.tickets_hoy += 1
                if isinstance(v, dict):
                    monto = float(v.get("total", 0.0) or 0.0)
                    metodo = str(v.get("metodo_pago") or "Efectivo")
                else:
                    monto = float(v[2] if len(v) > 2 else 0.0)
                    metodo = str(v[3] if len(v) > 3 else "Efectivo")

                if "transf" in metodo.lower():
                    self.ventas_transf += monto
                else:
                    self.ventas_efec += monto
        except Exception as e:
            print(f"[Closure] Aviso cargando ventas hoy: {e}")

        self.total_ventas = round(self.ventas_efec + self.ventas_transf, 2)

        self.gastos_hoy_lista = []
        self.gastos_efec = 0.0
        self.gastos_transf = 0.0

        try:
            gastos_raw = (
                database.get_gastos_hoy()
                if hasattr(database, "get_gastos_hoy")
                else []
            )
            for g in gastos_raw or []:
                if isinstance(g, dict):
                    item = g
                else:
                    item = {
                        "descripcion": g[1] if len(g) > 1 else "Gasto",
                        "monto": float(g[2] if len(g) > 2 else 0.0),
                        "categoria": g[3] if len(g) > 3 else "General",
                        "metodo_pago": g[4] if len(g) > 4 else "Efectivo",
                    }
                self.gastos_hoy_lista.append(item)
                monto = float(item.get("monto", 0.0) or 0.0)
                metodo_g = str(item.get("metodo_pago") or "Efectivo").lower()
                if "transf" in metodo_g:
                    self.gastos_transf += monto
                else:
                    self.gastos_efec += monto
        except Exception as e:
            print(f"[Closure] Aviso cargando gastos hoy: {e}")

        self.total_gastos = round(self.gastos_efec + self.gastos_transf, 2)

        self.lbl_kpi_efec.text = f"${self.ventas_efec:.2f}"
        self.lbl_kpi_efec_sub.text = (
            f"{self.tickets_hoy} ticket(s) hoy"
            if self.tickets_hoy == 1
            else f"{self.tickets_hoy} tickets hoy"
        )
        self.lbl_kpi_transf.text = f"${self.ventas_transf:.2f}"
        self.lbl_kpi_gastos.text = f"${self.total_gastos:.2f}"
        self.lbl_kpi_gastos_sub.text = (
            f"Efec: ${self.gastos_efec:.2f} • Transf: ${self.gastos_transf:.2f}"
        )
        self.lbl_kpi_total.text = f"${self.total_ventas:.2f}"

        self._render_gastos_turno()

        if auto_cuadrar:
            self.aplicar_cuadre_perfecto()
        else:
            self.recalcular_cuadre()

    def _render_gastos_turno(self):
        p = get_paleta()
        self.gastos_lista_box.clear_widgets()
        if not self.gastos_hoy_lista:
            self.gastos_lista_box.add_widget(
                MDLabel(
                    text="Sin gastos registrados hoy.",
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    size_hint_y=None,
                    height=dp(18),
                )
            )
            return

        for g in self.gastos_hoy_lista[:5]:
            desc = str(g.get("descripcion", "Gasto"))
            monto = float(g.get("monto", 0.0) or 0.0)
            metodo = str(g.get("metodo_pago", "Efectivo"))
            fila = MDBoxLayout(
                orientation="horizontal", size_hint_y=None, height=dp(20)
            )
            fila.add_widget(
                MDLabel(
                    text=f"• {desc} ({metodo})",
                    font_style="Caption",
                    shorten=True,
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                )
            )
            fila.add_widget(
                MDLabel(
                    text=f"-${monto:.2f}",
                    font_style="Caption",
                    bold=True,
                    halign="right",
                    size_hint_x=None,
                    width=dp(70),
                    theme_text_color="Custom",
                    text_color=p["coral_alert"],
                )
            )
            self.gastos_lista_box.add_widget(fila)

    def on_cambio_valores(self, instance, value):
        if not self._bloqueando_eventos:
            self.recalcular_cuadre()

    def aplicar_cuadre_perfecto(self):
        base = self._float_seguro(self.txt_base.text)
        efec_esp = round(base + self.ventas_efec - self.gastos_efec, 2)
        transf_esp = round(self.ventas_transf - self.gastos_transf, 2)

        self._bloqueando_eventos = True
        self.txt_efectivo._valor_previo = f"{efec_esp:.2f}"
        self.txt_efectivo.text = f"{efec_esp:.2f}"
        self.txt_transferencia._valor_previo = f"{transf_esp:.2f}"
        self.txt_transferencia.text = f"{transf_esp:.2f}"
        self._bloqueando_eventos = False
        self.recalcular_cuadre()

    def cuadrar_efectivo_exacto(self):
        base = self._float_seguro(self.txt_base.text)
        efec_esp = round(base + self.ventas_efec - self.gastos_efec, 2)
        self._bloqueando_eventos = True
        self.txt_efectivo._valor_previo = f"{efec_esp:.2f}"
        self.txt_efectivo.text = f"{efec_esp:.2f}"
        self._bloqueando_eventos = False
        self.recalcular_cuadre()

    def cuadrar_transferencia_exacta(self):
        transf_esp = round(self.ventas_transf - self.gastos_transf, 2)
        self._bloqueando_eventos = True
        self.txt_transferencia._valor_previo = f"{transf_esp:.2f}"
        self.txt_transferencia.text = f"{transf_esp:.2f}"
        self._bloqueando_eventos = False
        self.recalcular_cuadre()

    def recalcular_cuadre(self):
        p = get_paleta()
        base = self._float_seguro(self.txt_base.text)
        efec_contado = self._float_seguro(self.txt_efectivo.text)
        transf_contada = self._float_seguro(self.txt_transferencia.text)

        self.efectivo_esperado = round(base + self.ventas_efec - self.gastos_efec, 2)
        self.transf_esperada = round(self.ventas_transf - self.gastos_transf, 2)
        flujo_neto = round(self.total_ventas - self.total_gastos, 2)

        self.lbl_res_efec_val.text = f"${self.efectivo_esperado:.2f}"
        self.lbl_res_efec_det.text = (
            f"Base ${base:.2f} + ${self.ventas_efec:.2f} - ${self.gastos_efec:.2f}"
        )
        self.lbl_res_transf_val.text = f"${self.transf_esperada:.2f}"
        self.lbl_res_transf_det.text = (
            f"Ventas ${self.ventas_transf:.2f} - Gastos ${self.gastos_transf:.2f}"
        )
        self.lbl_res_neto_val.text = f"${flujo_neto:.2f}"
        self.lbl_res_neto_det.text = (
            f"Ventas ${self.total_ventas:.2f} - Gastos ${self.total_gastos:.2f}"
        )

        self.btn_exacto_efec.text = f"Exacto (${self.efectivo_esperado:.2f})"
        self.btn_exacto_transf.text = f"Exacto (${self.transf_esperada:.2f})"

        dif_efec = round(efec_contado - self.efectivo_esperado, 2)
        self.lbl_efec_esperado.text = (
            f"Efectivo esperado: ${self.efectivo_esperado:.2f}"
        )
        if abs(dif_efec) < 0.005:
            self.lbl_dif_efec.text = "Cuadrado ($0.00)"
            self.lbl_dif_efec.text_color = p["emerald_brand"]
            self.res_efec_box.md_bg_color = p["emerald_soft"]
        elif dif_efec > 0:
            self.lbl_dif_efec.text = f"Sobrante (+${dif_efec:.2f})"
            self.lbl_dif_efec.text_color = CYAN_TECH
            self.res_efec_box.md_bg_color = p["key_bg"]
        else:
            self.lbl_dif_efec.text = f"Faltante (-${abs(dif_efec):.2f})"
            self.lbl_dif_efec.text_color = p["coral_alert"]
            self.res_efec_box.md_bg_color = p["coral_soft"]

        dif_transf = round(transf_contada - self.transf_esperada, 2)
        self.lbl_transf_esperada.text = (
            f"Transferencias esperadas: ${self.transf_esperada:.2f}"
        )
        if abs(dif_transf) < 0.005:
            self.lbl_dif_transf.text = "Cuadrado ($0.00)"
            self.lbl_dif_transf.text_color = p["emerald_brand"]
            self.res_transf_box.md_bg_color = p["emerald_soft"]
        elif dif_transf > 0:
            self.lbl_dif_transf.text = f"Sobrante (+${dif_transf:.2f})"
            self.lbl_dif_transf.text_color = CYAN_TECH
            self.res_transf_box.md_bg_color = p["key_bg"]
        else:
            self.lbl_dif_transf.text = f"Faltante (-${abs(dif_transf):.2f})"
            self.lbl_dif_transf.text_color = p["coral_alert"]
            self.res_transf_box.md_bg_color = p["coral_soft"]

        total_contado = round(efec_contado + transf_contada, 2)
        total_esperado = round(self.efectivo_esperado + self.transf_esperada, 2)
        dif_total = round(total_contado - total_esperado, 2)

        self.lbl_total_fisico_vs_esp.text = (
            f"Arqueo Total (${total_contado:.2f} / ${total_esperado:.2f}):"
        )
        if abs(dif_total) < 0.005:
            self.lbl_balance_general.text = "CUADRE PERFECTO ($0.00)"
            self.lbl_balance_general.text_color = p["emerald_brand"]
            self.balance_card.md_bg_color = p["emerald_soft"]
        elif dif_total > 0:
            self.lbl_balance_general.text = f"SOBRANTE (+${dif_total:.2f})"
            self.lbl_balance_general.text_color = CYAN_TECH
            self.balance_card.md_bg_color = p["key_bg"]
        else:
            self.lbl_balance_general.text = f"FALTANTE (-${abs(dif_total):.2f})"
            self.lbl_balance_general.text_color = p["coral_alert"]
            self.balance_card.md_bg_color = p["coral_soft"]

    def abrir_dialogo_gasto_rapido(self, *args):
        p = get_paleta()
        if self.gasto_dialog:
            try:
                self.gasto_dialog.dismiss()
            except Exception:
                pass

        box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(10),
            size_hint_y=None,
            height=dp(160),
        )
        txt_desc = MDTextField(
            hint_text="Descripción (ej. Fundas, hielo, taxi)",
            mode="round",
            size_hint_y=None,
            height=dp(48),
        )
        txt_monto = MDTextField(
            hint_text="Monto ($)",
            mode="round",
            input_filter="float",
            size_hint_y=None,
            height=dp(48),
        )
        metodo_sel = ["Efectivo"]
        row_m = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(40),
        )
        btn_e = MDFillRoundFlatButton(
            text="Efectivo",
            md_bg_color=p["emerald_brand"],
            text_color=(1, 1, 1, 1),
        )
        btn_t = MDRoundFlatButton(
            text="Transferencia",
            line_color=CYAN_TECH,
            text_color=CYAN_TECH,
        )

        def set_m(m):
            metodo_sel[0] = m
            if m == "Efectivo":
                btn_e.md_bg_color = p["emerald_brand"]
                btn_e.text_color = (1, 1, 1, 1)
                btn_t.text_color = CYAN_TECH
            else:
                btn_t.md_bg_color = CYAN_TECH
                btn_t.text_color = (1, 1, 1, 1)
                btn_e.md_bg_color = p["key_bg"]
                btn_e.text_color = p["navy_brand"]

        btn_e.bind(on_release=lambda x: set_m("Efectivo"))
        btn_t.bind(on_release=lambda x: set_m("Transferencia"))
        row_m.add_widget(btn_e)
        row_m.add_widget(btn_t)

        box.add_widget(txt_desc)
        box.add_widget(txt_monto)
        box.add_widget(row_m)

        def guardar_g(*a):
            desc = txt_desc.text.strip()
            monto = self._float_seguro(txt_monto.text)
            if not desc or monto <= 0:
                return
            if hasattr(database, "insert_gasto"):
                database.insert_gasto(
                    desc,
                    monto,
                    categoria="General",
                    metodo_pago=metodo_sel[0],
                )
            self.gasto_dialog.dismiss()
            self.cargar_datos_dia(auto_cuadrar=False)

        self.gasto_dialog = MDDialog(
            title="Registrar Gasto del Turno",
            type="custom",
            content_cls=box,
            size_hint_x=0.90,
            buttons=[
                MDRoundFlatButton(
                    text="CANCELAR",
                    on_release=lambda x: self.gasto_dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="GUARDAR",
                    md_bg_color=p["emerald_brand"],
                    on_release=guardar_g,
                ),
            ],
        )
        self.gasto_dialog.open()

    def realizar_cierre_y_mostrar(self, *args):
        p = get_paleta()
        self.recalcular_cuadre()

        base = self._float_seguro(self.txt_base.text)
        efec_contado = self._float_seguro(self.txt_efectivo.text)
        transf_contado = self._float_seguro(self.txt_transferencia.text)
        obs = self.txt_observaciones.text.strip()

        dif_efec = round(efec_contado - self.efectivo_esperado, 2)
        dif_transf = round(transf_contado - self.transf_esperada, 2)
        total_contado = round(efec_contado + transf_contada, 2)
        total_esperado = round(self.efectivo_esperado + self.transf_esperada, 2)
        dif_total = round(total_contado - total_esperado, 2)

        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None
        operador = usuario.get("nombre", "Operador") if usuario else "Administrador"
        ahora_str = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")

        try:
            if hasattr(database, "registrar_cierre_caja"):
                database.registrar_cierre_caja(
                    base_inicial=base,
                    ventas_efectivo=self.ventas_efec,
                    ventas_transferencia=self.ventas_transf,
                    gastos_efectivo=self.gastos_efec,
                    gastos_transferencia=self.gastos_transf,
                    efectivo_esperado=self.efectivo_esperado,
                    efectivo_contado=efec_contado,
                    transferencia_esperada=self.transf_esperada,
                    transferencia_contada=transf_contado,
                    diferencia=dif_total,
                    observaciones=obs,
                    operador=operador,
                )
        except Exception as e:
            print(f"[Closure] Aviso guardando cierre: {e}")

        resumen_txt = (
            f"Fecha/Hora: {ahora_str}\n"
            f"Operador: {operador}\n"
            f"----------------------------------------\n"
            f"Ventas Efectivo: ${self.ventas_efec:.2f} | Gastos Efec: -${self.gastos_efec:.2f}\n"
            f"Ventas Transf.:  ${self.ventas_transf:.2f} | Gastos Transf.: -${self.gastos_transf:.2f}\n"
            f"Base Inicial:    ${base:.2f}\n"
            f"----------------------------------------\n"
            f"Efectivo Contado: ${efec_contado:.2f} (Esp. ${self.efectivo_esperado:.2f} | Dif: {dif_efec:+.2f})\n"
            f"Transf. Contada:  ${transf_contado:.2f} (Esp. ${self.transf_esperada:.2f} | Dif: {dif_transf:+.2f})\n"
            f"Diferencia Total: ${dif_total:+.2f}"
        )
        if obs:
            resumen_txt += f"\nObs.: {obs}"

        if self.reporte_dialog:
            try:
                self.reporte_dialog.dismiss()
            except Exception:
                pass

        es_cajero = self._es_cajero()
        botones = [
            MDRoundFlatButton(
                text="VOLVER",
                on_release=lambda x: (
                    self.reporte_dialog.dismiss(),
                    self.volver_segun_rol(),
                ),
            )
        ]
        if es_cajero:
            botones.append(
                MDFillRoundFlatButton(
                    text="CERRAR TURNO",
                    md_bg_color=p["coral_alert"],
                    on_release=lambda x: (
                        self.reporte_dialog.dismiss(),
                        self.cerrar_turno_cajero(),
                    ),
                )
            )
        else:
            botones.append(
                MDFillRoundFlatButton(
                    text="LISTO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self.reporte_dialog.dismiss(),
                )
            )

        self.reporte_dialog = MDDialog(
            title="Cierre de Caja Registrado",
            text=resumen_txt,
            size_hint_x=0.92,
            buttons=botones,
        )
        self.reporte_dialog.open()
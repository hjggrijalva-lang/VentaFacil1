import datetime
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel
from kivymd.uix.button import (
    MDFillRoundFlatButton,
    MDRoundFlatButton,
    MDFlatButton,
    MDIconButton,
)
from kivymd.uix.textfield import MDTextField
from kivymd.uix.dialog import MDDialog
from kivy.uix.screenmanager import Screen
from kivy.app import App
from kivy.metrics import dp
import database
from theme_utils import get_paleta


CATEGORIAS_GASTO = [
    "Mercadería",
    "Insumos",
    "Servicios",
    "Transporte",
    "Mantenimiento",
    "General",
]

AMBER_TECH = (0.90, 0.51, 0.12, 1)
EXPENSE_BTN_RED = (0.88, 0.35, 0.25, 1)
TRANSF_BLUE = (0.13, 0.52, 0.89, 1)


class ExpensesScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.categoria_seleccionada = "General"
        self.metodo_pago = "Efectivo"
        self.dialog = None
        self.confirm_dialog = None

        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box = MDBoxLayout(
            orientation="vertical", md_bg_color=p["bg_canvas"]
        )

        # ---------------------------------------------------------
        # 1. BARRA SUPERIOR (Header)
        # ---------------------------------------------------------
        self.header_box = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(60),
            padding=[dp(8), dp(6), dp(10), dp(6)],
            spacing=dp(6),
            md_bg_color=p["card_surface"],
        )
        self.btn_back = MDIconButton(
            icon="arrow-left",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.volver_atras(),
        )
        self.lbl_title = MDLabel(
            text="Registro de Gastos",
            font_style="H6",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
        )
        self.btn_tema = MDIconButton(
            icon="white-balance-sunny" if es_oscuro else "weather-night",
            icon_size="20sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._alternar_tema(),
        )
        self.header_box.add_widget(self.btn_back)
        self.header_box.add_widget(self.lbl_title)
        self.header_box.add_widget(self.btn_tema)
        self.root_box.add_widget(self.header_box)

        # ---------------------------------------------------------
        # 2. CONTENIDO DESPLAZABLE PARA CELULAR
        # ---------------------------------------------------------
        scroll = MDScrollView(do_scroll_x=False, do_scroll_y=True)
        body = MDBoxLayout(
            orientation="vertical",
            padding=[dp(14), dp(12), dp(14), dp(24)],
            spacing=dp(12),
            size_hint_y=None,
        )
        body.bind(minimum_height=body.setter("height"))

        # --- TARJETA RESUMEN DE GASTOS DEL DÍA ---
        self.summary_card = MDCard(
            orientation="vertical",
            padding=[dp(18), dp(14), dp(18), dp(14)],
            spacing=dp(2),
            radius=[dp(16)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=AMBER_TECH,
            size_hint_y=None,
            height=dp(110),
        )
        self.summary_card.add_widget(
            MDLabel(
                text="Total Gastos de Hoy",
                font_style="Subtitle2",
                theme_text_color="Custom",
                text_color=(1, 1, 1, 0.92),
                size_hint_y=None,
                height=dp(20),
            )
        )
        self.lbl_total_hoy = MDLabel(
            text="$0.00",
            font_style="H4",
            bold=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 1),
            size_hint_y=None,
            height=dp(42),
        )
        self.lbl_desglose_hoy = MDLabel(
            text="Efectivo: $0.00  •  Transferencia: $0.00",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=(1, 1, 1, 0.90),
            size_hint_y=None,
            height=dp(18),
        )
        self.summary_card.add_widget(self.lbl_total_hoy)
        self.summary_card.add_widget(self.lbl_desglose_hoy)
        body.add_widget(self.summary_card)

        # --- TARJETA FORMULARIO DE NUEVO GASTO ---
        self.form_card = MDCard(
            orientation="vertical",
            padding=[dp(16), dp(14), dp(16), dp(14)],
            spacing=dp(10),
            radius=[dp(16)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            size_hint_y=None,
        )
        self.form_card.bind(minimum_height=self.form_card.setter("height"))

        self.lbl_form_titulo = MDLabel(
            text="Nuevo Egreso / Salida",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            size_hint_y=None,
            height=dp(24),
        )
        self.form_card.add_widget(self.lbl_form_titulo)

        self.input_descripcion = MDTextField(
            hint_text="Descripción (ej. Compra de fundas, hielo, luz)",
            mode="round",
            icon_left="text-box-outline",
            size_hint_y=None,
            height=dp(48),
            fill_color_normal=p["bg_canvas"],
        )
        self.form_card.add_widget(self.input_descripcion)

        self.input_monto = MDTextField(
            hint_text="Monto del gasto ($)",
            mode="round",
            icon_left="currency-usd",
            input_filter="float",
            size_hint_y=None,
            height=dp(48),
            fill_color_normal=p["bg_canvas"],
        )
        self.form_card.add_widget(self.input_monto)

        self.lbl_cat_etiqueta = MDLabel(
            text="Categoría",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(18),
        )
        self.form_card.add_widget(self.lbl_cat_etiqueta)

        cat_scroll = MDScrollView(
            do_scroll_x=True,
            do_scroll_y=False,
            size_hint_y=None,
            height=dp(38),
        )
        self.cat_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_x=None,
        )
        self.cat_row.bind(minimum_width=self.cat_row.setter("width"))
        cat_scroll.add_widget(self.cat_row)
        self.form_card.add_widget(cat_scroll)
        self._render_categorias()

        self.lbl_pago_etiqueta = MDLabel(
            text="Pagado con",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(18),
        )
        self.form_card.add_widget(self.lbl_pago_etiqueta)

        pay_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_y=None,
            height=dp(42),
        )
        self.btn_efec = MDFillRoundFlatButton(
            text="Efectivo",
            icon="cash",
            size_hint_x=0.48,
            height=dp(40),
            on_release=lambda x: self.seleccionar_metodo("Efectivo"),
        )
        self.btn_transf = MDFillRoundFlatButton(
            text="Transferencia",
            icon="bank-transfer",
            size_hint_x=0.52,
            height=dp(40),
            on_release=lambda x: self.seleccionar_metodo("Transferencia"),
        )
        pay_row.add_widget(self.btn_efec)
        pay_row.add_widget(self.btn_transf)
        self.form_card.add_widget(pay_row)
        self._aplicar_estilo_metodo(p)

        self.btn_guardar = MDFillRoundFlatButton(
            text="REGISTRAR GASTO",
            icon="plus-circle-outline",
            font_size="14sp",
            size_hint=(1, None),
            height=dp(48),
            md_bg_color=EXPENSE_BTN_RED,
            on_release=self.guardar_gasto,
        )
        self.form_card.add_widget(self.btn_guardar)
        body.add_widget(self.form_card)

        # --- HISTORIAL DE GASTOS RECIENTES ---
        self.lbl_historial_titulo = MDLabel(
            text="Historial de Gastos",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            size_hint_y=None,
            height=dp(26),
        )
        body.add_widget(self.lbl_historial_titulo)

        self.list_card = MDCard(
            orientation="vertical",
            padding=[dp(12), dp(8), dp(8), dp(8)],
            radius=[dp(16)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            size_hint_y=None,
        )
        self.list_card.bind(minimum_height=self.list_card.setter("height"))

        self.expenses_list = MDBoxLayout(
            orientation="vertical",
            spacing=dp(4),
            size_hint_y=None,
        )
        self.expenses_list.bind(minimum_height=self.expenses_list.setter("height"))
        self.list_card.add_widget(self.expenses_list)
        body.add_widget(self.list_card)

        scroll.add_widget(body)
        self.root_box.add_widget(scroll)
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
        self.lbl_title.text_color = p["navy_brand"]
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]

        self.form_card.md_bg_color = p["card_surface"]
        self.form_card.line_color = p["border_subtle"]
        self.lbl_form_titulo.text_color = p["navy_brand"]
        self.input_descripcion.fill_color_normal = p["bg_canvas"]
        self.input_monto.fill_color_normal = p["bg_canvas"]
        self.lbl_cat_etiqueta.text_color = p["text_muted"]
        self.lbl_pago_etiqueta.text_color = p["text_muted"]
        self.lbl_historial_titulo.text_color = p["navy_brand"]

        self.list_card.md_bg_color = p["card_surface"]
        self.list_card.line_color = p["border_subtle"]

        self._render_categorias()
        self._aplicar_estilo_metodo(p)
        self.refresh_expenses()

    # ---------------------------------------------------------
    # CONTROLES DE CATEGORÍA Y MÉTODO DE PAGO
    # ---------------------------------------------------------
    def _render_categorias(self):
        p = get_paleta()
        self.cat_row.clear_widgets()
        for cat in CATEGORIAS_GASTO:
            activa = cat == self.categoria_seleccionada
            if activa:
                btn = MDFillRoundFlatButton(
                    text=cat,
                    font_size="12sp",
                    md_bg_color=AMBER_TECH,
                    text_color=(1, 1, 1, 1),
                    on_release=lambda x, c=cat: self.seleccionar_categoria(c),
                )
            else:
                btn = MDRoundFlatButton(
                    text=cat,
                    font_size="12sp",
                    line_color=p["border_subtle"],
                    text_color=p["navy_brand"],
                    on_release=lambda x, c=cat: self.seleccionar_categoria(c),
                )
            self.cat_row.add_widget(btn)

    def seleccionar_categoria(self, cat):
        self.categoria_seleccionada = cat
        self._render_categorias()

    def _aplicar_estilo_metodo(self, p=None):
        if p is None:
            p = get_paleta()
        inactivo_bg = p["key_bg"]
        inactivo_fg = p["navy_brand"]

        if self.metodo_pago == "Efectivo":
            self.btn_efec.md_bg_color = p["emerald_brand"]
            self.btn_efec.text_color = (1, 1, 1, 1)
            self.btn_transf.md_bg_color = inactivo_bg
            self.btn_transf.text_color = inactivo_fg
        else:
            self.btn_transf.md_bg_color = TRANSF_BLUE
            self.btn_transf.text_color = (1, 1, 1, 1)
            self.btn_efec.md_bg_color = inactivo_bg
            self.btn_efec.text_color = inactivo_fg

    def seleccionar_metodo(self, metodo):
        self.metodo_pago = metodo
        self._aplicar_estilo_metodo()

    # ---------------------------------------------------------
    # CARGA, REGISTRO Y ELIMINACIÓN DE GASTOS
    # ---------------------------------------------------------
    def on_pre_enter(self, *args):
        self.aplicar_tema()

    def refresh_expenses(self):
        p = get_paleta()
        gastos = database.get_gastos() or []
        hoy = datetime.date.today()

        total_hoy = 0.0
        efec_hoy = 0.0
        transf_hoy = 0.0

        for g in gastos:
            f = g.get("fecha")
            fecha_gasto = f.date() if isinstance(f, datetime.datetime) else f
            if fecha_gasto == hoy:
                monto = float(g.get("monto", 0.0))
                metodo = (g.get("metodo_pago") or "Efectivo").lower()
                total_hoy += monto
                if "transf" in metodo:
                    transf_hoy += monto
                else:
                    efec_hoy += monto

        self.lbl_total_hoy.text = f"${total_hoy:.2f}"
        self.lbl_desglose_hoy.text = (
            f"Efectivo: ${efec_hoy:.2f}  •  Transferencia: ${transf_hoy:.2f}"
        )

        self.expenses_list.clear_widgets()
        recientes = gastos[:25]

        if not recientes:
            self.expenses_list.add_widget(
                MDLabel(
                    text="No hay gastos registrados aún.",
                    font_style="Body2",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    halign="center",
                    size_hint_y=None,
                    height=dp(65),
                )
            )
            return

        hoy_str = hoy.strftime("%Y-%m-%d")
        for idx, g in enumerate(recientes):
            desc = str(g.get("descripcion", g.get("desc", "Gasto")))
            cat = str(g.get("categoria", "General"))
            monto = float(g.get("monto", 0.0))
            metodo = str(g.get("metodo_pago", "Efectivo"))
            fecha_obj = g.get("fecha")

            if isinstance(fecha_obj, datetime.datetime):
                if fecha_obj.strftime("%Y-%m-%d") == hoy_str:
                    fecha_txt = f"Hoy, {fecha_obj.strftime('%I:%M %p')}"
                else:
                    fecha_txt = fecha_obj.strftime("%d/%m/%Y • %I:%M %p")
            else:
                fecha_txt = str(fecha_obj)

            row = MDBoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(58),
                padding=[dp(4), dp(4), dp(2), dp(4)],
                spacing=dp(6),
            )

            info_box = MDBoxLayout(
                orientation="vertical", size_hint_x=0.62, spacing=dp(2)
            )
            info_box.add_widget(
                MDLabel(
                    text=desc,
                    font_style="Subtitle2",
                    bold=True,
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                    shorten=True,
                )
            )
            info_box.add_widget(
                MDLabel(
                    text=f"{cat} • {metodo} • {fecha_txt}",
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    shorten=True,
                )
            )

            lbl_monto = MDLabel(
                text=f"-${monto:.2f}",
                font_style="Subtitle1",
                bold=True,
                halign="right",
                size_hint_x=0.28,
                theme_text_color="Custom",
                text_color=p["coral_alert"],
            )

            btn_del = MDIconButton(
                icon="trash-can-outline",
                icon_size="20sp",
                size_hint=(None, None),
                size=(dp(34), dp(34)),
                theme_text_color="Custom",
                text_color=p["text_muted"],
                pos_hint={"center_y": 0.5},
                on_release=lambda x, item=g: self.confirmar_eliminar(item),
            )

            row.add_widget(info_box)
            row.add_widget(lbl_monto)
            row.add_widget(btn_del)
            self.expenses_list.add_widget(row)

            if idx < len(recientes) - 1:
                self.expenses_list.add_widget(
                    MDBoxLayout(
                        size_hint_y=None,
                        height=dp(1),
                        md_bg_color=p["border_subtle"],
                    )
                )

    def guardar_gasto(self, *args):
        desc = self.input_descripcion.text.strip()
        monto_txt = self.input_monto.text.strip().replace(",", ".")

        if not desc:
            self._mostrar_alerta(
                "Falta descripción", "Ingresa el motivo o descripción del gasto."
            )
            return

        try:
            monto = float(monto_txt) if monto_txt else 0.0
        except ValueError:
            monto = 0.0

        if monto <= 0:
            self._mostrar_alerta("Monto inválido", "Ingresa un monto mayor a $0.00.")
            return

        database.insert_gasto(
            desc,
            monto,
            categoria=self.categoria_seleccionada,
            metodo_pago=self.metodo_pago,
        )

        self.input_descripcion.text = ""
        self.input_monto.text = ""
        self.refresh_expenses()

    def confirmar_eliminar(self, item):
        p = get_paleta()
        desc = item.get("descripcion", item.get("desc", "este gasto"))

        def borrar(inst):
            database.delete_gasto(item["id"])
            self.confirm_dialog.dismiss()
            self.refresh_expenses()

        self.confirm_dialog = MDDialog(
            title="Eliminar Gasto",
            text=f"¿Deseas eliminar '{desc}' (${item.get('monto', 0.0):.2f})?",
            size_hint_x=0.90,
            buttons=[
                MDFlatButton(
                    text="CANCELAR", on_release=lambda x: self.confirm_dialog.dismiss()
                ),
                MDFillRoundFlatButton(
                    text="ELIMINAR",
                    md_bg_color=p["coral_alert"],
                    on_release=borrar,
                ),
            ],
        )
        self.confirm_dialog.open()

    def _mostrar_alerta(self, titulo, mensaje):
        p = get_paleta()
        self.dialog = MDDialog(
            title=titulo,
            text=mensaje,
            size_hint_x=0.90,
            buttons=[
                MDFillRoundFlatButton(
                    text="ENTENDIDO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self.dialog.dismiss(),
                )
            ],
        )
        self.dialog.open()

    def volver_atras(self):
        if self.manager and "dashboard" in self.manager.screen_names:
            self.manager.current = "dashboard"


GastosScreen = ExpensesScreen
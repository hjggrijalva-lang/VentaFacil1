import os
import datetime
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel, MDIcon
from kivymd.uix.button import MDFillRoundFlatButton, MDIconButton
from kivymd.uix.dialog import MDDialog
from kivy.uix.screenmanager import Screen
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.image import Image
from kivy.core.window import Window
from kivy.app import App
from kivy.metrics import dp
import database
from theme_utils import get_paleta

try:
    import mobile_utils
except ImportError:
    mobile_utils = None


# ==============================================================================
# COMPATIBILIDAD AUTOMÁTICA PARA get_reporte_periodo EN CUALQUIER COPIA DE database
# ==============================================================================
if not hasattr(database, "get_reporte_periodo"):

    class _FechaCompat(str):
        def strftime(self, fmt):
            s = str(self).strip()
            for f in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%d/%m/%Y %H:%M:%S",
                "%Y-%m-%d",
                "%d/%m/%Y",
            ):
                try:
                    return datetime.datetime.strptime(s, f).strftime(fmt)
                except ValueError:
                    continue
            return s

    def _get_reporte_periodo_compat(
        periodo="diario", fecha_inicio=None, fecha_fin=None, **kwargs
    ):
        hoy = datetime.date.today()
        p_str = str(periodo or "diario").strip().lower()
        if "seman" in p_str or "7" in p_str:
            inicio, fin = hoy - datetime.timedelta(days=6), hoy
        elif "mens" in p_str or "mes" in p_str or "30" in p_str:
            inicio, fin = hoy.replace(day=1), hoy
        else:
            inicio, fin = hoy, hoy

        def _parse_dt(txt):
            s = str(txt or "").strip()
            for f in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%d/%m/%Y %H:%M:%S",
                "%Y-%m-%d",
                "%d/%m/%Y",
            ):
                try:
                    return datetime.datetime.strptime(s, f)
                except ValueError:
                    continue
            return None

        ventas_f = []
        filas_productos = []
        ventas_raw = (
            database.get_ventas(limite=2000) if hasattr(database, "get_ventas") else []
        )
        for v in ventas_raw:
            dt = _parse_dt(v.get("fecha", ""))
            if dt is not None and inicio <= dt.date() <= fin:
                v_item = dict(v)
                v_item["fecha"] = _FechaCompat(dt.strftime("%Y-%m-%d %H:%M:%S"))
                detalles = (
                    database.get_detalle_venta(v_item.get("id"))
                    if hasattr(database, "get_detalle_venta")
                    else []
                )
                v_item["detalles"] = detalles
                v_item["items"] = detalles
                v_item["resumen_productos"] = (
                    ", ".join(
                        f"{d.get('cantidad', 1)}x {d.get('nombre_producto', 'Producto')}"
                        for d in detalles
                    )
                    or "Venta general"
                )
                ventas_f.append(v_item)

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

        gastos_f = []
        gastos_raw = (
            database.get_gastos(limite=2000) if hasattr(database, "get_gastos") else []
        )
        for g in gastos_raw:
            dt_g = _parse_dt(g.get("fecha", ""))
            if dt_g is not None and inicio <= dt_g.date() <= fin:
                g_item = dict(g)
                g_item["fecha"] = _FechaCompat(dt_g.strftime("%Y-%m-%d %H:%M:%S"))
                gastos_f.append(g_item)

        tot_v = round(sum(float(v.get("total", 0.0) or 0.0) for v in ventas_f), 2)
        tot_efec = round(
            sum(
                float(v.get("total", 0.0) or 0.0)
                for v in ventas_f
                if "efectivo" in str(v.get("metodo_pago", "Efectivo")).lower()
            ),
            2,
        )
        tot_transf = round(
            sum(
                float(v.get("total", 0.0) or 0.0)
                for v in ventas_f
                if "transf" in str(v.get("metodo_pago", "")).lower()
            ),
            2,
        )
        tot_tarj = round(
            sum(
                float(v.get("total", 0.0) or 0.0)
                for v in ventas_f
                if "tarjet" in str(v.get("metodo_pago", "")).lower()
            ),
            2,
        )
        tot_g = round(sum(float(g.get("monto", 0.0) or 0.0) for g in gastos_f), 2)
        bal = round(tot_v - tot_g, 2)

        return {
            "periodo": p_str,
            "fecha_inicio": inicio.strftime("%Y-%m-%d"),
            "fecha_fin": fin.strftime("%Y-%m-%d"),
            "total_ventas": tot_v,
            "ventas_total": tot_v,
            "cantidad_ventas": len(ventas_f),
            "num_ventas": len(ventas_f),
            "tickets": len(ventas_f),
            "total_efectivo": tot_efec,
            "ventas_efectivo": tot_efec,
            "efectivo": tot_efec,
            "total_transferencia": tot_transf,
            "ventas_transferencia": tot_transf,
            "transferencia": tot_transf,
            "total_tarjeta": tot_tarj,
            "ventas_tarjeta": tot_tarj,
            "total_gastos": tot_g,
            "gastos_periodo": tot_g,
            "gastos_total": tot_g,
            "gastos": tot_g,
            "balance_neto": bal,
            "balance": bal,
            "utilidad": bal,
            "ventas": ventas_f,
            "lista_ventas": ventas_f,
            "gastos": gastos_f,
            "lista_gastos": gastos_f,
            "gastos_lista": gastos_f,
            "filas_productos": filas_productos,
        }

    database.get_reporte_periodo = _get_reporte_periodo_compat
    database.get_reportes_periodo = _get_reporte_periodo_compat


CYAN_TECH = (0.020, 0.520, 0.800, 1)
AMBER_TECH = (0.920, 0.480, 0.060, 1)


class ReportsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.periodo_actual = "diario"
        self.datos_reporte = {}
        self.dialog = None
        self._modo_movil_actual = None

        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box = MDBoxLayout(
            orientation="vertical", md_bg_color=p["bg_canvas"]
        )

        # ---------------------------------------------------------
        # 1. BARRA SUPERIOR
        # ---------------------------------------------------------
        self.header_box = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(64),
            padding=[dp(8), dp(8), dp(12), dp(8)],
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

        title_box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(2),
            pos_hint={"center_y": 0.5},
        )
        self.lbl_titulo = MDLabel(
            text="Reportes de Ventas",
            font_style="H6",
            bold=True,
            shorten=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
        )
        self.lbl_subtitulo = MDLabel(
            text="Ventas del día • Hoy",
            font_style="Caption",
            shorten=True,
            theme_text_color="Custom",
            text_color=p["text_muted"],
        )
        title_box.add_widget(self.lbl_titulo)
        title_box.add_widget(self.lbl_subtitulo)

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

        self.btn_exportar = MDFillRoundFlatButton(
            text="Exportar Excel",
            icon="microsoft-excel",
            font_size="12sp",
            md_bg_color=p["emerald_brand"],
            text_color=(1, 1, 1, 1),
            pos_hint={"center_y": 0.5},
            on_release=self.exportar_reporte_excel,
        )

        self.header_box.add_widget(self.btn_back)
        self.header_box.add_widget(title_box)
        self.header_box.add_widget(self.btn_tema)
        self.header_box.add_widget(self.btn_exportar)
        self.root_box.add_widget(self.header_box)

        # ---------------------------------------------------------
        # 2. CONTENIDO PRINCIPAL DESPLAZABLE
        # ---------------------------------------------------------
        scroll = MDScrollView(do_scroll_x=False, do_scroll_y=True)
        self.body = MDBoxLayout(
            orientation="vertical",
            padding=[dp(16), dp(12), dp(16), dp(24)],
            spacing=dp(12),
            size_hint_y=None,
        )
        self.body.bind(minimum_height=self.body.setter("height"))

        tabs_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(8),
            size_hint_y=None,
            height=dp(38),
        )

        self.btn_diario = MDFillRoundFlatButton(
            text="Diario (Hoy)",
            font_size="12sp",
            md_bg_color=p["emerald_brand"],
            text_color=(1, 1, 1, 1),
            on_release=lambda x: self.cambiar_periodo("diario"),
        )
        self.btn_semanal = MDFillRoundFlatButton(
            text="Semanal",
            font_size="12sp",
            md_bg_color=p["key_bg"],
            text_color=p["navy_brand"],
            on_release=lambda x: self.cambiar_periodo("semanal"),
        )
        self.btn_mensual = MDFillRoundFlatButton(
            text="Mensual",
            font_size="12sp",
            md_bg_color=p["key_bg"],
            text_color=p["navy_brand"],
            on_release=lambda x: self.cambiar_periodo("mensual"),
        )

        tabs_row.add_widget(self.btn_diario)
        tabs_row.add_widget(self.btn_semanal)
        tabs_row.add_widget(self.btn_mensual)
        self.body.add_widget(tabs_row)

        self.kpi_grid = MDGridLayout(
            cols=4,
            spacing=dp(10),
            size_hint_y=None,
            height=dp(116),
        )

        (
            self.card_ventas,
            self.lbl_total_ventas,
            self.lbl_cant_ventas,
            self._ico_ventas,
            self._tit_ventas,
        ) = self._crear_kpi_card(
            titulo="Total Ventas",
            valor="$0.00",
            subtitulo="0 venta(s)",
            icono="cash-register",
            accent_color=p["emerald_brand"],
            destacada=True,
        )
        (
            self.card_metodos,
            self.lbl_efec_val,
            self.lbl_transf_val,
            self._ico_metodos,
            self._tit_metodos,
        ) = self._crear_kpi_card(
            titulo="Efec. / Transf.",
            valor="Efec: $0.00",
            subtitulo="Transf: $0.00",
            icono="bank-transfer",
            accent_color=CYAN_TECH,
            destacada=False,
        )
        (
            self.card_gastos,
            self.lbl_gastos_val,
            self._sub_gastos,
            self._ico_gastos,
            self._tit_gastos,
        ) = self._crear_kpi_card(
            titulo="Gastos Periodo",
            valor="$0.00",
            subtitulo="Egresos registrados",
            icono="receipt-text-minus-outline",
            accent_color=AMBER_TECH,
            destacada=False,
        )
        (
            self.card_balance,
            self.lbl_balance_val,
            self.lbl_balance_sub,
            self._ico_balance,
            self._tit_balance,
        ) = self._crear_kpi_card(
            titulo="Balance Neto",
            valor="$0.00",
            subtitulo="Ventas - Gastos",
            icono="chart-line",
            accent_color=p["navy_brand"],
            destacada=False,
        )

        self.kpi_grid.add_widget(self.card_ventas)
        self.kpi_grid.add_widget(self.card_metodos)
        self.kpi_grid.add_widget(self.card_gastos)
        self.kpi_grid.add_widget(self.card_balance)
        self.body.add_widget(self.kpi_grid)

        list_header = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(26),
        )
        self.lbl_titulo_lista = MDLabel(
            text="Ventas Registradas Hoy",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            size_hint_x=0.58,
        )
        self.lbl_ayuda_ticket = MDLabel(
            text="Toca un ticket para ver productos",
            font_style="Caption",
            halign="right",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_x=0.42,
        )
        list_header.add_widget(self.lbl_titulo_lista)
        list_header.add_widget(self.lbl_ayuda_ticket)
        self.body.add_widget(list_header)

        self.tickets_card = MDCard(
            orientation="vertical",
            padding=[dp(14), dp(10), dp(14), dp(10)],
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            size_hint_y=None,
        )
        self.tickets_card.bind(minimum_height=self.tickets_card.setter("height"))

        self.tickets_list = MDBoxLayout(
            orientation="vertical",
            spacing=dp(4),
            size_hint_y=None,
        )
        self.tickets_list.bind(minimum_height=self.tickets_list.setter("height"))
        self.tickets_card.add_widget(self.tickets_list)
        self.body.add_widget(self.tickets_card)

        scroll.add_widget(self.body)
        self.root_box.add_widget(scroll)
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
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]
        self.btn_exportar.md_bg_color = p["emerald_brand"]

        # KPI 1 destacada
        self.card_ventas.md_bg_color = p["emerald_brand"]
        self.card_ventas.line_color = p["emerald_brand"]
        self._ico_ventas.text_color = (1, 1, 1, 0.94)
        self._tit_ventas.text_color = (1, 1, 1, 0.96)
        self.lbl_total_ventas.text_color = (1, 1, 1, 1)
        self.lbl_cant_ventas.text_color = (1, 1, 1, 0.90)

        # KPIs 2, 3 y 4
        for card, ico, tit, val_lbl, sub_lbl, acc in [
            (
                self.card_metodos,
                self._ico_metodos,
                self._tit_metodos,
                self.lbl_efec_val,
                self.lbl_transf_val,
                CYAN_TECH,
            ),
            (
                self.card_gastos,
                self._ico_gastos,
                self._tit_gastos,
                self.lbl_gastos_val,
                self._sub_gastos,
                AMBER_TECH,
            ),
            (
                self.card_balance,
                self._ico_balance,
                self._tit_balance,
                self.lbl_balance_val,
                self.lbl_balance_sub,
                p["navy_brand"],
            ),
        ]:
            card.md_bg_color = p["card_surface"]
            card.line_color = p["border_subtle"]
            ico.text_color = acc
            tit.text_color = p["text_muted"]
            val_lbl.text_color = acc
            sub_lbl.text_color = p["text_muted"]

        self.lbl_titulo_lista.text_color = p["navy_brand"]
        self.lbl_ayuda_ticket.text_color = p["text_muted"]
        self.tickets_card.md_bg_color = p["card_surface"]
        self.tickets_card.line_color = p["border_subtle"]

        self._actualizar_botones_periodo(p)
        self.cargar_reporte()

    def _actualizar_botones_periodo(self, p=None):
        if p is None:
            p = get_paleta()
        botones = {
            "diario": self.btn_diario,
            "semanal": self.btn_semanal,
            "mensual": self.btn_mensual,
        }
        for clave, btn in botones.items():
            if clave == self.periodo_actual:
                btn.md_bg_color = p["emerald_brand"]
                btn.text_color = (1, 1, 1, 1)
            else:
                btn.md_bg_color = p["key_bg"]
                btn.text_color = p["navy_brand"]

    def _crear_kpi_card(
        self, titulo, valor, subtitulo, icono, accent_color, destacada=False
    ):
        p = get_paleta()
        card = MDCard(
            orientation="vertical",
            padding=[dp(12), dp(11), dp(10), dp(11)],
            spacing=dp(6),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=accent_color if destacada else p["card_surface"],
            line_color=accent_color if destacada else p["border_subtle"],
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
            text_color=(1, 1, 1, 0.94) if destacada else accent_color,
            pos_hint={"center_y": 0.5},
        )
        tit = MDLabel(
            text=titulo,
            font_size="12.5sp",
            bold=True,
            shorten=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 0.96) if destacada else p["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        top.add_widget(ico)
        top.add_widget(tit)

        lbl_val = MDLabel(
            text=valor,
            font_style="H5",
            bold=True,
            shorten=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 1) if destacada else accent_color,
        )
        lbl_sub = MDLabel(
            text=subtitulo,
            font_style="Caption",
            shorten=True,
            theme_text_color="Custom",
            text_color=(1, 1, 1, 0.90) if destacada else p["text_muted"],
            size_hint_y=None,
            height=dp(16),
        )

        card.add_widget(top)
        card.add_widget(lbl_val)
        card.add_widget(lbl_sub)
        return card, lbl_val, lbl_sub, ico, tit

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
            self.kpi_grid.height = dp(236)
            self.body.padding = [dp(14), dp(12), dp(14), dp(24)]
        else:
            self.kpi_grid.cols = 4
            self.kpi_grid.height = dp(116)
            self.body.padding = [dp(18), dp(14), dp(18), dp(24)]

    # ---------------------------------------------------------
    # CAMBIO DE PERIODO Y CARGA DE DATOS
    # ---------------------------------------------------------
    def on_pre_enter(self, *args):
        self.aplicar_tema()
        self._adaptar_layout()
        self.cambiar_periodo(self.periodo_actual)

    def cambiar_periodo(self, periodo):
        self.periodo_actual = periodo
        self._actualizar_botones_periodo()

        hoy = datetime.date.today()
        if periodo == "diario":
            self.lbl_subtitulo.text = f"Ventas del día • {hoy.strftime('%d/%m/%Y')}"
            self.lbl_titulo_lista.text = "Ventas Registradas Hoy"
        elif periodo == "semanal":
            self.lbl_subtitulo.text = f"Últimos 7 días • Hasta {hoy.strftime('%d/%m/%Y')}"
            self.lbl_titulo_lista.text = "Ventas de la Semana"
        else:
            self.lbl_subtitulo.text = f"Reporte Mensual • {hoy.strftime('%m/%Y')}"
            self.lbl_titulo_lista.text = "Ventas del Mes"

        self.cargar_reporte()

    def cargar_reporte(self):
        p = get_paleta()
        self.datos_reporte = database.get_reporte_periodo(self.periodo_actual) or {}

        total_v = float(self.datos_reporte.get("total_ventas", 0.0))
        cant_v = int(self.datos_reporte.get("cantidad_ventas", 0))
        efec = float(self.datos_reporte.get("total_efectivo", 0.0))
        transf = float(self.datos_reporte.get("total_transferencia", 0.0))
        gastos = float(self.datos_reporte.get("total_gastos", 0.0))
        balance = float(self.datos_reporte.get("balance_neto", 0.0))

        self.lbl_total_ventas.text = f"${total_v:.2f}"
        self.lbl_cant_ventas.text = f"{cant_v} venta(s)"
        self.lbl_efec_val.text = f"Efec: ${efec:.2f}"
        self.lbl_transf_val.text = f"Transf: ${transf:.2f}"
        self.lbl_gastos_val.text = f"${gastos:.2f}"

        signo = "-" if balance < 0 else ""
        self.lbl_balance_val.text = f"{signo}${abs(balance):.2f}"
        self.lbl_balance_val.text_color = (
            p["coral_alert"] if balance < 0 else p["emerald_brand"]
        )

        self.tickets_list.clear_widgets()
        ventas = self.datos_reporte.get("ventas", [])

        if not ventas:
            self.tickets_list.add_widget(
                MDLabel(
                    text="No hay ventas registradas en este periodo.",
                    font_style="Body2",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    halign="center",
                    size_hint_y=None,
                    height=dp(70),
                )
            )
            return

        for idx, v in enumerate(ventas):
            vid = int(v.get("id", 0) or 0)
            total = float(v.get("total", 0.0) or 0.0)
            metodo = str(v.get("metodo_pago", "Efectivo"))
            comp = str(v.get("comprobante", "") or "")
            fecha_obj = v.get("fecha")
            items = v.get("items", [])
            es_transf = "transf" in metodo.lower()

            titulo = f"Ticket #{vid:04d} • {metodo}" + (f" ({comp})" if comp else "")
            if items:
                resumen_prods = ", ".join(
                    f"{it['cantidad']}x {it['nombre_producto']}" for it in items[:2]
                )
                if len(items) > 2:
                    resumen_prods += f" (+{len(items) - 2} más)"
                fecha_fmt = (
                    fecha_obj.strftime("%d/%m/%Y • %I:%M %p")
                    if hasattr(fecha_obj, "strftime")
                    else str(fecha_obj)
                )
                subtitulo = f"{fecha_fmt}  |  {resumen_prods}"
            else:
                subtitulo = (
                    fecha_obj.strftime("%d/%m/%Y • %I:%M %p")
                    if hasattr(fecha_obj, "strftime")
                    else str(fecha_obj)
                )

            row = MDCard(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(62),
                padding=[dp(6), dp(6), dp(6), dp(6)],
                spacing=dp(10),
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["card_surface"],
                on_release=lambda x, venta_sel=v: self.ver_detalle_ticket(venta_sel),
            )

            badge = MDCard(
                size_hint=(None, None),
                size=(dp(36), dp(36)),
                radius=[dp(11)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["key_bg"] if es_transf else p["emerald_soft"],
                pos_hint={"center_y": 0.5},
            )
            b_center = AnchorLayout(anchor_x="center", anchor_y="center")
            b_center.add_widget(
                MDIcon(
                    icon="bank-transfer" if es_transf else "cash",
                    halign="center",
                    valign="center",
                    font_size="20sp",
                    size_hint=(None, None),
                    size=(dp(22), dp(22)),
                    theme_text_color="Custom",
                    text_color=CYAN_TECH if es_transf else p["emerald_brand"],
                )
            )
            badge.add_widget(b_center)

            info = MDBoxLayout(
                orientation="vertical",
                spacing=dp(2),
                pos_hint={"center_y": 0.5},
            )
            info.add_widget(
                MDLabel(
                    text=titulo,
                    font_style="Subtitle2",
                    bold=True,
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                    shorten=True,
                )
            )
            info.add_widget(
                MDLabel(
                    text=subtitulo,
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    shorten=True,
                )
            )

            monto_pill = MDCard(
                size_hint=(None, None),
                size=(dp(88), dp(28)),
                radius=[dp(14)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["emerald_soft"],
                pos_hint={"center_y": 0.5},
            )
            m_center = AnchorLayout(anchor_x="center", anchor_y="center")
            m_center.add_widget(
                MDLabel(
                    text=f"+${total:.2f}",
                    font_style="Caption",
                    bold=True,
                    halign="center",
                    valign="center",
                    size_hint=(None, None),
                    size=(dp(80), dp(20)),
                    theme_text_color="Custom",
                    text_color=p["emerald_brand"],
                )
            )
            monto_pill.add_widget(m_center)

            row.add_widget(badge)
            row.add_widget(info)
            row.add_widget(monto_pill)
            self.tickets_list.add_widget(row)

            if idx < len(ventas) - 1:
                self.tickets_list.add_widget(
                    MDBoxLayout(
                        size_hint_y=None,
                        height=dp(1),
                        md_bg_color=p["border_subtle"],
                    )
                )

    def ver_detalle_ticket(self, venta):
        p = get_paleta()
        items = venta.get("items") or (
            database.get_detalle_venta(venta["id"])
            if hasattr(database, "get_detalle_venta")
            else []
        )
        wrapper = MDBoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(300),
            spacing=dp(8),
            padding=[0, dp(4), 0, 0],
        )

        fecha_obj = venta.get("fecha")
        f_txt = (
            fecha_obj.strftime("%d/%m/%Y %I:%M %p")
            if hasattr(fecha_obj, "strftime")
            else str(fecha_obj)
        )
        recibido = float(
            venta.get("recibido", venta.get("monto_recibido", 0.0)) or 0.0
        )
        cambio = float(venta.get("cambio", 0.0) or 0.0)
        total_v = float(venta.get("total", 0.0) or 0.0)

        info_card = MDCard(
            orientation="vertical",
            size_hint_y=None,
            height=dp(48),
            padding=[dp(10), dp(4), dp(10), dp(4)],
            radius=[dp(10)],
            elevation=0,
            md_bg_color=p["bg_canvas"],
        )
        info_card.add_widget(
            MDLabel(
                text=f"Fecha: {f_txt} • Pago: {venta.get('metodo_pago', 'Efectivo')}",
                font_style="Caption",
                bold=True,
                theme_text_color="Custom",
                text_color=p["navy_brand"],
            )
        )
        info_card.add_widget(
            MDLabel(
                text=f"Total: ${total_v:.2f}  •  Recibido: ${recibido:.2f}  •  Cambio: ${cambio:.2f}",
                font_style="Caption",
                theme_text_color="Custom",
                text_color=p["text_muted"],
            )
        )
        wrapper.add_widget(info_card)

        scroll = MDScrollView(do_scroll_x=False, do_scroll_y=True)
        lista = MDBoxLayout(
            orientation="vertical",
            spacing=dp(6),
            size_hint_y=None,
            padding=[dp(2), dp(2), dp(4), dp(6)],
        )
        lista.bind(minimum_height=lista.setter("height"))

        if not items:
            lista.add_widget(
                MDLabel(
                    text="Ticket registrado antes de activar el desglose individual por producto.",
                    halign="center",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    size_hint_y=None,
                    height=dp(80),
                )
            )
        else:
            for it in items:
                cant = int(it.get("cantidad", 1) or 1)
                p_unit = float(it.get("precio_unitario", 0.0) or 0.0)
                subt = float(it.get("subtotal", cant * p_unit) or 0.0)
                row = MDCard(
                    orientation="horizontal",
                    size_hint_y=None,
                    height=dp(46),
                    padding=[dp(10), dp(4), dp(10), dp(4)],
                    radius=[dp(8)],
                    elevation=0,
                    md_bg_color=p["emerald_soft"],
                )
                left = MDBoxLayout(orientation="vertical", size_hint_x=0.70)
                left.add_widget(
                    MDLabel(
                        text=f"{cant}x {it.get('nombre_producto', 'Producto')}",
                        font_style="Subtitle2",
                        bold=True,
                        theme_text_color="Custom",
                        text_color=p["navy_brand"],
                        shorten=True,
                    )
                )
                left.add_widget(
                    MDLabel(
                        text=f"Cantidad: {cant} • P. Venta: ${p_unit:.2f}",
                        font_style="Caption",
                        theme_text_color="Custom",
                        text_color=p["text_muted"],
                        shorten=True,
                    )
                )
                row.add_widget(left)
                row.add_widget(
                    MDLabel(
                        text=f"${subt:.2f}",
                        font_style="Subtitle2",
                        bold=True,
                        halign="right",
                        size_hint_x=0.30,
                        theme_text_color="Custom",
                        text_color=p["emerald_brand"],
                    )
                )
                lista.add_widget(row)

        comp_img = venta.get("comprobante_img", "")
        if comp_img and os.path.exists(comp_img):
            img = Image(
                source=comp_img,
                size_hint_y=None,
                height=dp(160),
                fit_mode="contain",
            )
            img.reload()
            lista.add_widget(img)

        scroll.add_widget(lista)
        wrapper.add_widget(scroll)

        self.dialog = MDDialog(
            title=f"Detalle Ticket #{int(venta.get('id', 0) or 0):04d}",
            type="custom",
            size_hint_x=0.92,
            content_cls=wrapper,
            buttons=[
                MDFillRoundFlatButton(
                    text="CERRAR",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self.dialog.dismiss(),
                )
            ],
        )
        self.dialog.open()

    def _mostrar_aviso_instalar_openpyxl(self):
        p = get_paleta()
        self.dialog = MDDialog(
            title="Librería Excel no instalada",
            text="Ejecuta en la terminal:\npip install openpyxl\n\ny vuelve a presionar Exportar Excel.",
            buttons=[
                MDFillRoundFlatButton(
                    text="ENTENDIDO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self.dialog.dismiss(),
                )
            ],
        )
        self.dialog.open()

    def _mostrar_aviso_exportacion(self, titulo, mensaje):
        p = get_paleta()
        self.dialog = MDDialog(
            title=titulo,
            text=mensaje,
            size_hint_x=0.92,
            buttons=[
                MDFillRoundFlatButton(
                    text="LISTO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self.dialog.dismiss(),
                )
            ],
        )
        self.dialog.open()

    def _mostrar_aviso_exportacion(self, titulo, mensaje, ruta_archivo=None):
        p = get_paleta()
        botones = []
        if ruta_archivo and os.path.exists(ruta_archivo):
            botones.append(
                MDFillRoundFlatButton(
                    text="ABRIR / VER",
                    md_bg_color=(0.020, 0.520, 0.800, 1),
                    on_release=lambda x: (
                        self.dialog.dismiss(),
                        self._abrir_o_compartir_excel(ruta_archivo),
                    ),
                )
            )
        botones.append(
            MDFillRoundFlatButton(
                text="LISTO",
                md_bg_color=p["emerald_brand"],
                on_release=lambda x: self.dialog.dismiss(),
            )
        )
        self.dialog = MDDialog(
            title=titulo,
            text=mensaje,
            size_hint_x=0.92,
            buttons=botones,
        )
        self.dialog.open()

    def _abrir_o_compartir_excel(self, ruta_archivo):
        try:
            from kivy.utils import platform

            if platform == "android":
                from jnius import autoclass, cast

                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Intent = autoclass("android.content.Intent")
                Uri = autoclass("android.net.Uri")
                File = autoclass("java.io.File")

                # Permite compartir la ruta del archivo con apps externas (Excel / Sheets)
                StrictMode = autoclass("android.os.StrictMode")
                VmPolicyBuilder = autoclass("android.os.StrictMode$VmPolicy$Builder")
                StrictMode.setVmPolicy(VmPolicyBuilder().build())

                activity = PythonActivity.mActivity
                archivo = File(ruta_archivo)
                uri = Uri.fromFile(archivo)

                intent = Intent(Intent.ACTION_VIEW)
                intent.setDataAndType(
                    cast("android.net.Uri", uri),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)

                String = autoclass("java.lang.String")
                titulo_chooser = cast("java.lang.CharSequence", String("Abrir reporte Excel con..."))
                chooser = Intent.createChooser(intent, titulo_chooser)
                activity.startActivity(chooser)
            else:
                import webbrowser

                webbrowser.open(ruta_archivo)
        except Exception as e:
            self._mostrar_aviso_exportacion(
                "No se pudo abrir",
                f"El archivo se guardó en:\n{ruta_archivo}\n\nInstala Excel o Hojas de Cálculo para abrirlo.\nDetalle: {e}",
            )

    # ---------------------------------------------------------
    # EXPORTACIÓN A EXCEL (.XLSX)
    # ---------------------------------------------------------
    def exportar_reporte_excel(self, *args):
        datos = database.get_reporte_periodo(self.periodo_actual) or {}
        productos_inv = (
            database.get_productos() if hasattr(database, "get_productos") else []
        )

        app = App.get_running_app()
        usuario = getattr(app, "usuario_actual", None) if app else None
        negocio = (
            usuario["negocio"] if usuario and usuario.get("negocio") else "VentaFácil"
        )
        responsable = (
            usuario["nombre"] if usuario and usuario.get("nombre") else "Administrador"
        )

        ahora = datetime.datetime.now()
        nombres_periodo = {
            "diario": "Diario",
            "semanal": "Semanal",
            "mensual": "Mensual",
        }
        etiq_periodo = nombres_periodo.get(self.periodo_actual, "Diario")

        # En Android intentamos guardar en Descargas/VentaFacil para poder abrirlo fácilmente
        from kivy.utils import platform

        reportes_dir = None
        if platform == "android":
            carpeta_publica = os.path.join(
                "/storage/emulated/0/Download", "VentaFacil"
            )
            try:
                os.makedirs(carpeta_publica, exist_ok=True)
                reportes_dir = carpeta_publica
            except Exception:
                reportes_dir = None

        if not reportes_dir:
            if mobile_utils and hasattr(mobile_utils, "get_subdir"):
                reportes_dir = mobile_utils.get_subdir("reportes_excel")
            else:
                reportes_dir = os.path.join(os.path.abspath("."), "reportes_excel")
                os.makedirs(reportes_dir, exist_ok=True)

        nombre_archivo = (
            f"Reporte_{etiq_periodo}_{ahora.strftime('%Y%m%d_%H%M%S')}.xlsx"
        )
        ruta_completa = os.path.join(reportes_dir, nombre_archivo)

        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        except ImportError:
            self._mostrar_aviso_instalar_openpyxl()
            return

        try:
            wb = openpyxl.Workbook()

            fill_header = PatternFill(
                start_color="0D2B4E", end_color="0D2B4E", fill_type="solid"
            )
            fill_sub = PatternFill(
                start_color="E6F4EA", end_color="E6F4EA", fill_type="solid"
            )
            font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            font_bold = Font(name="Calibri", size=11, bold=True, color="0D2B4E")
            font_normal = Font(name="Calibri", size=10, color="111827")
            thin_side = Side(border_style="thin", color="D1D5DB")
            borde = Border(
                left=thin_side, right=thin_side, top=thin_side, bottom=thin_side
            )

            # Hoja 1: Resumen
            ws1 = wb.active
            ws1.title = "Resumen"
            ws1.append([f"{negocio} - Reporte {etiq_periodo}"])
            ws1["A1"].font = Font(name="Calibri", size=14, bold=True, color="0D2B4E")
            ws1.append(
                [
                    f"Generado: {ahora.strftime('%d/%m/%Y %H:%M')} | Responsable: {responsable}"
                ]
            )
            ws1.append([])

            resumen_filas = [
                ("Total Ventas", float(datos.get("total_ventas", 0.0))),
                ("Cantidad de Ventas", int(datos.get("cantidad_ventas", 0))),
                ("Ventas Efectivo", float(datos.get("total_efectivo", 0.0))),
                ("Ventas Transferencia", float(datos.get("total_transferencia", 0.0))),
                ("Total Gastos", float(datos.get("total_gastos", 0.0))),
                ("Balance Neto", float(datos.get("balance_neto", 0.0))),
            ]
            ws1.append(["Concepto", "Valor"])
            for c in ws1[4]:
                c.fill = fill_header
                c.font = font_header
                c.border = borde

            for idx_r, (concepto, valor) in enumerate(resumen_filas, start=5):
                ws1.append([concepto, valor])
                ws1[f"A{idx_r}"].font = font_bold
                ws1[f"B{idx_r}"].font = font_normal
                ws1[f"A{idx_r}"].border = borde
                ws1[f"B{idx_r}"].border = borde
                if isinstance(valor, float):
                    ws1[f"B{idx_r}"].number_format = "$#,##0.00"

            # Hoja 2: Ventas por Producto
            ws2 = wb.create_sheet("Ventas_Productos")
            enc2 = [
                "Ticket",
                "Fecha",
                "Hora",
                "Producto",
                "Cantidad",
                "P. Unitario",
                "Subtotal",
                "Método Pago",
                "Comprobante",
            ]
            ws2.append(enc2)
            for c in ws2[1]:
                c.fill = fill_header
                c.font = font_header
                c.border = borde

            filas_prods = datos.get("filas_productos", [])
            if not isinstance(filas_prods, list):
                filas_prods = []
            for fila in filas_prods:
                cant = int(fila.get("cantidad", 1) or 1)
                p_u = float(fila.get("precio_unitario", 0.0) or 0.0)
                ws2.append(
                    [
                        fila.get("ticket_id", 0),
                        fila.get("fecha", ""),
                        fila.get("hora", ""),
                        fila.get("producto", ""),
                        cant,
                        p_u,
                        round(cant * p_u, 2),
                        fila.get("metodo_pago", "Efectivo"),
                        fila.get("comprobante", ""),
                    ]
                )

            # Hoja 3: Gastos
            ws3 = wb.create_sheet("Gastos")
            enc3 = ["Fecha", "Descripción", "Categoría", "Método Pago", "Monto"]
            ws3.append(enc3)
            for c in ws3[1]:
                c.fill = fill_header
                c.font = font_header
                c.border = borde

            lista_gastos = (
                datos.get("lista_gastos")
                or datos.get("gastos_lista")
                or (
                    datos.get("gastos")
                    if isinstance(datos.get("gastos"), list)
                    else []
                )
            )
            for g in lista_gastos:
                f_g = g.get("fecha", "")
                f_txt = (
                    f_g.strftime("%d/%m/%Y %H:%M")
                    if hasattr(f_g, "strftime")
                    else str(f_g)
                )
                ws3.append(
                    [
                        f_txt,
                        g.get("descripcion", g.get("desc", "Gasto")),
                        g.get("categoria", "General"),
                        g.get("metodo_pago", "Efectivo"),
                        float(g.get("monto", 0.0) or 0.0),
                    ]
                )

            # Hoja 4: Inventario
            ws4 = wb.create_sheet("Inventario")
            enc4 = [
                "Producto",
                "Categoría",
                "P. Costo",
                "P. Venta",
                "Stock",
                "Valor Stock",
            ]
            ws4.append(enc4)
            for c in ws4[1]:
                c.fill = fill_header
                c.font = font_header
                c.border = borde

            for prod in productos_inv:
                p_costo = float(
                    prod.get("precio_compra") or prod.get("precio_costo") or 0.0
                )
                p_venta = float(prod.get("precio_venta") or prod.get("precio") or 0.0)
                st = int(prod.get("stock") or 0)
                ws4.append(
                    [
                        prod.get("nombre", ""),
                        prod.get("categoria", "General"),
                        p_costo,
                        p_venta,
                        st,
                        round(p_venta * max(0, st), 2),
                    ]
                )

            for ws in (ws1, ws2, ws3, ws4):
                for col in ws.columns:
                    max_len = max(
                        (len(str(cell.value or "")) for cell in col), default=10
                    )
                    col_letter = openpyxl.utils.get_column_letter(col[0].column)
                    ws.column_dimensions[col_letter].width = min(max_len + 4, 42)
                    for cell in col:
                        if cell.row > 1:
                            cell.alignment = Alignment(vertical="center")

            wb.save(ruta_completa)
            self._mostrar_aviso_exportacion(
                "Reporte Exportado",
                f"Archivo guardado en:\n{ruta_completa}",
                ruta_archivo=ruta_completa,
            )
        except Exception as e:
            self._mostrar_aviso_exportacion(
                "Error al Exportar",
                f"No se pudo generar el archivo Excel:\n{e}",
            )

    def volver_atras(self):
        if self.manager:
            if hasattr(self.manager, "ir_a"):
                self.manager.ir_a("dashboard")
            elif "dashboard" in self.manager.screen_names:
                self.manager.current = "dashboard"
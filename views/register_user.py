import inspect
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.card import MDCard
from kivymd.uix.label import MDLabel, MDIcon
from kivymd.uix.button import MDFillRoundFlatButton, MDFlatButton, MDIconButton
from kivymd.uix.dialog import MDDialog
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import Screen
from kivy.core.window import Window
from kivy.clock import Clock
from kivy.app import App
from kivy.metrics import dp
import database
from theme_utils import get_paleta


CYAN_TECH = (0.020, 0.520, 0.800, 1)
AMBER_TECH = (0.920, 0.480, 0.060, 1)


class PinDigitInput(TextInput):
    """Campo individual para 1 dígito de PIN con retroceso seguro (sin crash en Windows/Android)."""

    def __init__(self, prev_field=None, **kwargs):
        super().__init__(**kwargs)
        self.prev_field = prev_field

    def keyboard_on_key_down(self, window, keycode, text, modifiers):
        if (
            keycode[1] == "backspace"
            and not self.text
            and self.prev_field is not None
        ):
            self.prev_field.text = ""
            Clock.schedule_once(
                lambda dt: setattr(self.prev_field, "focus", True), 0
            )
            return True
        return super().keyboard_on_key_down(window, keycode, text, modifiers)


class RegisterUserScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._updating_pin = False
        self.dialog = None
        self.password_visible = False
        self.rol_seleccionado = "admin"
        self._input_boxes = []

        p = get_paleta()
        es_oscuro = p["modo"] == "oscuro"

        self.root_box = MDBoxLayout(
            orientation="vertical", md_bg_color=p["bg_canvas"]
        )

        # ======================================================================
        # 1. BARRA SUPERIOR UNIFICADA CON EL SISTEMA
        # ======================================================================
        self.top_bar = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(62),
            padding=[dp(8), dp(6), dp(14), dp(6)],
            spacing=dp(6),
            md_bg_color=p["card_surface"],
        )
        self.btn_back = MDIconButton(
            icon="arrow-left",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.ir_a_login(),
        )

        header_titles = MDBoxLayout(
            orientation="vertical",
            spacing=dp(1),
            pos_hint={"center_y": 0.5},
        )
        self.lbl_header_titulo = MDLabel(
            text="Crear Nuevo Usuario",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            shorten=True,
        )
        self.lbl_header_sub = MDLabel(
            text="Configura tu cuenta y acceso rápido POS",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            shorten=True,
        )
        header_titles.add_widget(self.lbl_header_titulo)
        header_titles.add_widget(self.lbl_header_sub)

        self.btn_tema = MDIconButton(
            icon="white-balance-sunny" if es_oscuro else "weather-night",
            icon_size="20sp",
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._alternar_tema(),
        )

        self.top_badge = MDCard(
            size_hint=(None, None),
            size=(dp(38), dp(38)),
            radius=[dp(12)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["emerald_soft"],
            pos_hint={"center_y": 0.5},
        )
        tb_center = AnchorLayout(anchor_x="center", anchor_y="center")
        self.ico_top_badge = MDIcon(
            icon="account-plus-outline",
            halign="center",
            valign="center",
            font_size="20sp",
            size_hint=(None, None),
            size=(dp(22), dp(22)),
            theme_text_color="Custom",
            text_color=p["emerald_brand"],
        )
        tb_center.add_widget(self.ico_top_badge)
        self.top_badge.add_widget(tb_center)

        self.top_bar.add_widget(self.btn_back)
        self.top_bar.add_widget(header_titles)
        self.top_bar.add_widget(self.btn_tema)
        self.top_bar.add_widget(self.top_badge)
        self.root_box.add_widget(self.top_bar)

        # ======================================================================
        # 2. CONTENIDO DESPLAZABLE EN TARJETAS
        # ======================================================================
        scroll = MDScrollView(
            do_scroll_x=False, do_scroll_y=True, scroll_timeout=60
        )

        self.container = MDBoxLayout(
            orientation="vertical",
            padding=[dp(16), dp(14), dp(16), dp(28)],
            spacing=dp(12),
            size_hint=(1, None),
        )
        self.container.bind(minimum_height=self.container.setter("height"))

        self.card_datos = MDCard(
            orientation="vertical",
            padding=[dp(16), dp(16), dp(16), dp(16)],
            spacing=dp(12),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            size_hint_y=None,
        )
        self.card_datos.bind(minimum_height=self.card_datos.setter("height"))

        self._etiquetas = []
        self._iconos_campo = []

        lbl_nom = self._crear_etiqueta("Nombre y Apellido")
        self.card_datos.add_widget(lbl_nom)
        box_nombre, self.input_nombre = self._crear_campo_input(
            hint="Ej. Henry Pérez",
            icono="account-outline",
        )
        self.card_datos.add_widget(box_nombre)

        lbl_neg = self._crear_etiqueta("Nombre de tu Negocio / Tienda")
        self.card_datos.add_widget(lbl_neg)
        box_negocio, self.input_negocio = self._crear_campo_input(
            hint="Ej. Abarrotes Henry",
            icono="storefront-outline",
        )
        self.card_datos.add_widget(box_negocio)

        lbl_rol = self._crear_etiqueta("Tipo de Usuario (Rol)")
        self.card_datos.add_widget(lbl_rol)
        roles_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_y=None,
            height=dp(48),
        )

        (
            self.card_rol_admin,
            self.ico_rol_admin,
            self.lbl_rol_admin,
        ) = self._crear_rol_pill(
            titulo="Administrador",
            icono="shield-account-outline",
            activo=True,
            accent=p["emerald_brand"],
            soft_bg=p["emerald_soft"],
            on_click=lambda x: self.seleccionar_rol("admin"),
        )
        (
            self.card_rol_cajero,
            self.ico_rol_cajero,
            self.lbl_rol_cajero,
        ) = self._crear_rol_pill(
            titulo="Cajero",
            icono="account-cash-outline",
            activo=False,
            accent=CYAN_TECH,
            soft_bg=p["key_bg"],
            on_click=lambda x: self.seleccionar_rol("cajero"),
        )
        roles_row.add_widget(self.card_rol_admin)
        roles_row.add_widget(self.card_rol_cajero)
        self.card_datos.add_widget(roles_row)

        self.lbl_rol_desc = MDLabel(
            text="Acceso total: Dashboard, Inventario, Precios, Reportes y Usuarios.",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint_y=None,
            height=dp(26),
        )
        self.card_datos.add_widget(self.lbl_rol_desc)

        lbl_mail = self._crear_etiqueta("Correo electrónico o Teléfono")
        self.card_datos.add_widget(lbl_mail)
        box_email, self.input_email = self._crear_campo_input(
            hint="Ej. henry@hotmail.com",
            icono="email-outline",
        )
        self.card_datos.add_widget(box_email)

        pass_header = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(20),
        )
        self.lbl_pass_titulo = MDLabel(
            text="Contraseña",
            font_style="Subtitle2",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
        )
        self.lbl_pass_hint = MDLabel(
            text="Mínimo 8 caracteres",
            font_style="Caption",
            halign="right",
            theme_text_color="Custom",
            text_color=p["text_muted"],
        )
        pass_header.add_widget(self.lbl_pass_titulo)
        pass_header.add_widget(self.lbl_pass_hint)
        self.card_datos.add_widget(pass_header)

        box_pass, self.input_password = self._crear_campo_input(
            hint="Ingresa tu contraseña",
            icono="lock-outline",
            es_password=True,
        )
        self.input_password.bind(text=self.actualizar_fuerza_password)

        self.btn_toggle_pass = MDIconButton(
            icon="eye-off-outline",
            icon_size="20sp",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint=(None, None),
            size=(dp(36), dp(36)),
            pos_hint={"center_y": 0.5},
            on_release=self.alternar_ver_password,
        )
        box_pass.add_widget(self.btn_toggle_pass)
        self.card_datos.add_widget(box_pass)

        strength_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint_y=None,
            height=dp(5),
        )
        self.strength_bars = []
        for _ in range(4):
            bar = MDCard(
                radius=[dp(2.5)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["border_subtle"],
            )
            self.strength_bars.append(bar)
            strength_row.add_widget(bar)
        self.card_datos.add_widget(strength_row)

        self.container.add_widget(self.card_datos)

        # --- TARJETA 2: PIN DE ACCESO RÁPIDO PARA POS ---
        self.card_pin = MDCard(
            orientation="vertical",
            padding=[dp(16), dp(14), dp(16), dp(16)],
            spacing=dp(8),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["card_surface"],
            line_color=p["border_subtle"],
            size_hint_y=None,
        )
        self.card_pin.bind(minimum_height=self.card_pin.setter("height"))

        pin_header = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_y=None,
            height=dp(38),
        )
        self.pin_badge = MDCard(
            size_hint=(None, None),
            size=(dp(36), dp(36)),
            radius=[dp(11)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["key_bg"],
            pos_hint={"center_y": 0.5},
        )
        pb_center = AnchorLayout(anchor_x="center", anchor_y="center")
        self.ico_pin_badge = MDIcon(
            icon="shield-key-outline",
            halign="center",
            valign="center",
            font_size="20sp",
            size_hint=(None, None),
            size=(dp(22), dp(22)),
            theme_text_color="Custom",
            text_color=CYAN_TECH,
        )
        pb_center.add_widget(self.ico_pin_badge)
        self.pin_badge.add_widget(pb_center)

        pin_titles = MDBoxLayout(
            orientation="vertical",
            spacing=dp(1),
            pos_hint={"center_y": 0.5},
        )
        self.lbl_pin_titulo = MDLabel(
            text="PIN de Acceso Rápido para Caja / POS",
            font_style="Subtitle2",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            shorten=True,
        )
        self.lbl_pin_sub = MDLabel(
            text="Desbloquea el punto de venta en segundos (4 dígitos)",
            font_style="Caption",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            shorten=True,
        )
        pin_titles.add_widget(self.lbl_pin_titulo)
        pin_titles.add_widget(self.lbl_pin_sub)
        pin_header.add_widget(self.pin_badge)
        pin_header.add_widget(pin_titles)
        self.card_pin.add_widget(pin_header)

        pin_center = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint_y=None,
            height=dp(62),
        )
        pin_boxes_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(12),
            size_hint=(None, None),
            size=(dp(252), dp(54)),
        )

        self.pin_fields = []
        self.pin_cards = []
        prev = None
        for i in range(4):
            box_digit = MDCard(
                size_hint=(None, None),
                size=(dp(54), dp(54)),
                radius=[dp(14)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["bg_canvas"],
                line_color=p["border_subtle"],
            )
            field = PinDigitInput(
                prev_field=prev,
                multiline=False,
                halign="center",
                font_size="21sp",
                input_type="number",
                write_tab=False,
                background_normal="",
                background_active="",
                background_color=(0, 0, 0, 0),
                foreground_color=p["navy_brand"],
                cursor_color=p["emerald_brand"],
                padding=[0, dp(13), 0, dp(13)],
            )
            field.bind(
                text=lambda inst, val, idx=i: self.on_pin_text(idx, inst, val)
            )
            field.bind(
                focus=lambda inst, foc, c=box_digit: self._on_pin_focus(c, foc)
            )
            box_digit.add_widget(field)
            self.pin_fields.append(field)
            self.pin_cards.append(box_digit)
            pin_boxes_row.add_widget(box_digit)
            prev = field

        pin_center.add_widget(pin_boxes_row)
        self.card_pin.add_widget(pin_center)
        self.container.add_widget(self.card_pin)

        self.btn_registrar = MDFillRoundFlatButton(
            text="REGISTRAR USUARIO",
            font_size="14.5sp",
            size_hint=(1, None),
            height=dp(50),
            md_bg_color=p["emerald_brand"],
            text_color=(1, 1, 1, 1),
            on_release=self.procesar_registro,
        )
        self.container.add_widget(self.btn_registrar)

        login_anchor = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint_y=None,
            height=dp(36),
        )
        login_row = MDBoxLayout(
            orientation="horizontal",
            size_hint=(None, None),
            height=dp(36),
            spacing=dp(4),
        )
        login_row.bind(minimum_width=login_row.setter("width"))
        self.lbl_ya_cuenta = MDLabel(
            text="¿Ya tienes cuenta?",
            font_style="Body2",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            size_hint=(None, None),
            size=(dp(145), dp(36)),
            valign="center",
        )
        login_row.add_widget(self.lbl_ya_cuenta)

        self.btn_login = MDFlatButton(
            text="Iniciar Sesión",
            theme_text_color="Custom",
            text_color=CYAN_TECH,
            on_release=lambda x: self.ir_a_login(),
        )
        login_row.add_widget(self.btn_login)
        login_anchor.add_widget(login_row)
        self.container.add_widget(login_anchor)

        scroll.add_widget(self.container)
        self.root_box.add_widget(scroll)
        self.add_widget(self.root_box)

        Window.bind(width=self._adaptar_ancho_contenedor)
        self._adaptar_ancho_contenedor()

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
        self.top_bar.md_bg_color = p["card_surface"]
        self.btn_back.text_color = p["navy_brand"]
        self.lbl_header_titulo.text_color = p["navy_brand"]
        self.lbl_header_sub.text_color = p["text_muted"]
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]

        self.top_badge.md_bg_color = p["emerald_soft"]
        self.ico_top_badge.text_color = p["emerald_brand"]

        self.card_datos.md_bg_color = p["card_surface"]
        self.card_datos.line_color = p["border_subtle"]

        for lbl in self._etiquetas:
            lbl.text_color = p["navy_brand"]

        for box_c, campo_t, ico_c in self._input_boxes:
            box_c.md_bg_color = p["bg_canvas"]
            box_c.line_color = (
                p["emerald_brand"] if campo_t.focus else p["border_subtle"]
            )
            ico_c.text_color = p["text_muted"]
            campo_t.foreground_color = p["navy_brand"]
            campo_t.hint_text_color = p["text_muted"]
            campo_t.cursor_color = p["emerald_brand"]

        self.lbl_pass_titulo.text_color = p["navy_brand"]
        self.btn_toggle_pass.text_color = p["text_muted"]
        self.lbl_rol_desc.text_color = p["text_muted"]

        self.card_pin.md_bg_color = p["card_surface"]
        self.card_pin.line_color = p["border_subtle"]
        self.pin_badge.md_bg_color = p["key_bg"]
        self.ico_pin_badge.text_color = CYAN_TECH
        self.lbl_pin_titulo.text_color = p["navy_brand"]
        self.lbl_pin_sub.text_color = p["text_muted"]

        for card_p, field_p in zip(self.pin_cards, self.pin_fields):
            card_p.md_bg_color = (
                p["emerald_soft"] if field_p.focus else p["bg_canvas"]
            )
            card_p.line_color = (
                p["emerald_brand"] if field_p.focus else p["border_subtle"]
            )
            field_p.foreground_color = p["navy_brand"]
            field_p.cursor_color = p["emerald_brand"]

        self.btn_registrar.md_bg_color = p["emerald_brand"]
        self.lbl_ya_cuenta.text_color = p["text_muted"]
        self.btn_login.text_color = CYAN_TECH

        self.seleccionar_rol(self.rol_seleccionado)
        self.actualizar_fuerza_password(self.input_password, self.input_password.text)

    def on_pre_enter(self, *args):
        self.aplicar_tema()

    def _adaptar_ancho_contenedor(self, *args):
        ancho = Window.width
        if ancho > dp(560):
            margen = (ancho - dp(520)) / 2.0
            self.container.padding = [margen, dp(14), margen, dp(28)]
        else:
            self.container.padding = [dp(16), dp(14), dp(16), dp(28)]

    def _crear_etiqueta(self, texto):
        p = get_paleta()
        lbl = MDLabel(
            text=texto,
            font_style="Subtitle2",
            bold=True,
            theme_text_color="Custom",
            text_color=p["navy_brand"],
            size_hint_y=None,
            height=dp(20),
        )
        self._etiquetas.append(lbl)
        return lbl

    def _crear_campo_input(self, hint, icono, es_password=False):
        p = get_paleta()
        box = MDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(46),
            padding=[dp(12), 0, dp(6), 0],
            spacing=dp(8),
            radius=[dp(13)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["bg_canvas"],
            line_color=p["border_subtle"],
        )
        ico = MDIcon(
            icon=icono,
            size_hint_x=None,
            width=dp(20),
            font_size="19sp",
            theme_text_color="Custom",
            text_color=p["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        box.add_widget(ico)
        campo = TextInput(
            hint_text=hint,
            password=es_password,
            multiline=False,
            write_tab=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=p["navy_brand"],
            hint_text_color=p["text_muted"],
            cursor_color=p["emerald_brand"],
            font_size="14sp",
            padding=[0, dp(12), 0, dp(12)],
            size_hint_y=None,
            height=dp(44),
            pos_hint={"center_y": 0.5},
        )

        def _on_foco(inst, foc, c=box):
            pal = get_paleta()
            c.line_color = pal["emerald_brand"] if foc else pal["border_subtle"]

        campo.bind(focus=_on_foco)
        box.add_widget(campo)
        self._input_boxes.append((box, campo, ico))
        return box, campo

    def _crear_rol_pill(self, titulo, icono, activo, accent, soft_bg, on_click):
        p = get_paleta()
        card = MDCard(
            orientation="horizontal",
            size_hint_x=0.5,
            size_hint_y=None,
            height=dp(46),
            padding=[dp(12), 0, dp(10), 0],
            spacing=dp(8),
            radius=[dp(13)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=soft_bg if activo else p["bg_canvas"],
            line_color=accent if activo else p["border_subtle"],
            on_release=on_click,
        )
        ico = MDIcon(
            icon=icono,
            size_hint_x=None,
            width=dp(20),
            font_size="19sp",
            theme_text_color="Custom",
            text_color=accent if activo else p["text_muted"],
            pos_hint={"center_y": 0.5},
        )
        lbl = MDLabel(
            text=titulo,
            font_size="13.5sp",
            bold=activo,
            theme_text_color="Custom",
            text_color=p["navy_brand"] if activo else p["text_muted"],
            pos_hint={"center_y": 0.5},
            shorten=True,
        )
        card.add_widget(ico)
        card.add_widget(lbl)
        return card, ico, lbl

    def _on_pin_focus(self, card, focused):
        p = get_paleta()
        card.line_color = p["emerald_brand"] if focused else p["border_subtle"]
        card.md_bg_color = p["emerald_soft"] if focused else p["bg_canvas"]

    def seleccionar_rol(self, rol):
        p = get_paleta()
        self.rol_seleccionado = rol
        if rol == "admin":
            self.card_rol_admin.md_bg_color = p["emerald_soft"]
            self.card_rol_admin.line_color = p["emerald_brand"]
            self.ico_rol_admin.text_color = p["emerald_brand"]
            self.lbl_rol_admin.text_color = p["navy_brand"]
            self.lbl_rol_admin.bold = True

            self.card_rol_cajero.md_bg_color = p["bg_canvas"]
            self.card_rol_cajero.line_color = p["border_subtle"]
            self.ico_rol_cajero.text_color = p["text_muted"]
            self.lbl_rol_cajero.text_color = p["text_muted"]
            self.lbl_rol_cajero.bold = False

            self.lbl_rol_desc.text = (
                "Acceso total: Dashboard, Inventario, Precios, Reportes y Usuarios."
            )
        else:
            self.card_rol_cajero.md_bg_color = p["key_bg"]
            self.card_rol_cajero.line_color = CYAN_TECH
            self.ico_rol_cajero.text_color = CYAN_TECH
            self.lbl_rol_cajero.text_color = p["navy_brand"]
            self.lbl_rol_cajero.bold = True

            self.card_rol_admin.md_bg_color = p["bg_canvas"]
            self.card_rol_admin.line_color = p["border_subtle"]
            self.ico_rol_admin.text_color = p["text_muted"]
            self.lbl_rol_admin.text_color = p["text_muted"]
            self.lbl_rol_admin.bold = False

            self.lbl_rol_desc.text = (
                "Acceso operativo: Punto de Venta (POS), Cobros y Cierre de Caja."
            )

    def alternar_ver_password(self, *args):
        self.password_visible = not self.password_visible
        self.input_password.password = not self.password_visible
        self.btn_toggle_pass.icon = (
            "eye-outline" if self.password_visible else "eye-off-outline"
        )

    def actualizar_fuerza_password(self, instance, texto):
        p = get_paleta()
        longitud = len(texto or "")
        activos = 0
        if longitud >= 1:
            activos = 1
        if longitud >= 4:
            activos = 2
        if longitud >= 6:
            activos = 3
        if longitud >= 8:
            activos = 4

        color_activo = p["emerald_brand"] if activos == 4 else AMBER_TECH
        color_inactivo = p["border_subtle"]

        if activos == 4:
            self.lbl_pass_hint.text = "Contraseña segura"
            self.lbl_pass_hint.text_color = p["emerald_brand"]
        else:
            self.lbl_pass_hint.text = "Mínimo 8 caracteres"
            self.lbl_pass_hint.text_color = p["text_muted"]

        for idx, bar in enumerate(self.strength_bars):
            bar.md_bg_color = color_activo if idx < activos else color_inactivo

    def on_pin_text(self, index, instance, value):
        if self._updating_pin:
            return
        self._updating_pin = True
        try:
            digitos = "".join(ch for ch in (value or "") if ch.isdigit())
            if not digitos:
                instance.text = ""
                return

            if len(digitos) > 1:
                idx = index
                for d in digitos:
                    if idx < 4:
                        self.pin_fields[idx].text = d
                        idx += 1
                if idx < 4:
                    target = self.pin_fields[idx]
                    Clock.schedule_once(
                        lambda dt, f=target: setattr(f, "focus", True), 0
                    )
                else:
                    Clock.schedule_once(
                        lambda dt: setattr(self.pin_fields[3], "focus", False), 0
                    )
            else:
                instance.text = digitos
                if index < 3:
                    target = self.pin_fields[index + 1]
                    Clock.schedule_once(
                        lambda dt, f=target: setattr(f, "focus", True), 0
                    )
                else:
                    Clock.schedule_once(
                        lambda dt: setattr(instance, "focus", False), 0
                    )
        finally:
            self._updating_pin = False

    def _invocar_registrar_usuario(
        self, nombre, negocio, email, password, pin, rol
    ):
        fn = database.registrar_usuario
        candidatos = {
            "nombre": nombre,
            "usuario": email,
            "correo": email,
            "email": email,
            "contacto": email,
            "telefono": email,
            "password": password,
            "contrasena": password,
            "clave": password,
            "pin": pin,
            "rol": rol,
            "negocio": negocio,
            "tienda": negocio,
        }
        try:
            sig = inspect.signature(fn)
            acepta_kwargs = any(
                param.kind == inspect.Parameter.VAR_KEYWORD
                for param in sig.parameters.values()
            )
            if acepta_kwargs:
                return fn(
                    nombre=nombre,
                    negocio=negocio,
                    email=email,
                    password=password,
                    pin=pin,
                    rol=rol,
                )

            kwargs_filtrados = {}
            posicionales = []
            for param_name, param in sig.parameters.items():
                if param.kind in (
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    inspect.Parameter.KEYWORD_ONLY,
                ):
                    if param_name in candidatos:
                        kwargs_filtrados[param_name] = candidatos[param_name]
                    elif param.default is inspect.Parameter.empty:
                        posicionales.append(nombre)
            if posicionales:
                return fn(*posicionales, **kwargs_filtrados)
            return fn(**kwargs_filtrados)
        except (TypeError, ValueError):
            return fn(
                nombre=nombre,
                negocio=negocio,
                email=email,
                password=password,
                pin=pin,
                rol=rol,
            )

    def procesar_registro(self, *args):
        nombre = self.input_nombre.text.strip()
        negocio = self.input_negocio.text.strip()
        email = self.input_email.text.strip()
        password = self.input_password.text.strip()
        pin = "".join(f.text.strip() for f in self.pin_fields)

        if not nombre or not negocio or not email:
            self.mostrar_dialogo(
                "Campos Incompletos",
                "Por favor completa tu Nombre, el Nombre de tu Negocio y tu Correo o Teléfono.",
            )
            return

        if len(password) < 8:
            self.mostrar_dialogo(
                "Contraseña muy corta",
                "La contraseña debe tener al menos 8 caracteres.",
            )
            return

        if len(pin) != 4 or not pin.isdigit():
            self.mostrar_dialogo(
                "PIN Incompleto",
                "Ingresa los 4 dígitos numéricos para tu PIN de acceso rápido al POS.",
            )
            return

        exito, mensaje = self._invocar_registrar_usuario(
            nombre=nombre,
            negocio=negocio,
            email=email,
            password=password,
            pin=pin,
            rol=self.rol_seleccionado,
        )

        if exito:
            rol_nombre = (
                "Administrador"
                if self.rol_seleccionado == "admin"
                else "Cajero"
            )
            self.limpiar_formulario()
            self.mostrar_dialogo(
                "¡Usuario Registrado!",
                f"{mensaje}\n\n• Rol asignado: {rol_nombre}\n• PIN de acceso rápido configurado.",
                ir_login=True,
            )
        else:
            self.mostrar_dialogo("No se pudo registrar", mensaje)

    def limpiar_formulario(self):
        self.input_nombre.text = ""
        self.input_negocio.text = ""
        self.input_email.text = ""
        self.input_password.text = ""
        self.seleccionar_rol("admin")
        self._updating_pin = True
        for f in self.pin_fields:
            f.text = ""
        self._updating_pin = False

    def mostrar_dialogo(self, titulo, texto, ir_login=False):
        p = get_paleta()

        def cerrar(inst):
            self.dialog.dismiss()
            if ir_login:
                self.ir_a_login()

        self.dialog = MDDialog(
            title=titulo,
            text=texto,
            buttons=[
                MDFillRoundFlatButton(
                    text="CONTINUAR" if ir_login else "ENTENDIDO",
                    md_bg_color=p["emerald_brand"],
                    text_color=(1, 1, 1, 1),
                    on_release=cerrar,
                )
            ],
        )
        self.dialog.open()

    def ir_a_login(self):
        if not self.manager:
            return
        for nombre in ("login", "welcome", "dashboard"):
            if nombre in self.manager.screen_names:
                self.manager.current = nombre
                return


RegisterScreen = RegisterUserScreen
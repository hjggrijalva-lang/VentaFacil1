import os
import traceback
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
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
from kivy.uix.screenmanager import Screen
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.image import Image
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


class LoginScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.modo_login = "pin"
        self.usuario_seleccionado = None
        self.dialog = None
        self.confirm_dialog = None
        self._pin_actual = ""
        self._autenticando = False
        self._teclas_pin = []
        self._btn_borrar_pin = None
        self._icono_borrar_pin = None

        self.root_box = MDBoxLayout(orientation="vertical")

        # ======================================================================
        # 1. BARRA SUPERIOR MINIMALISTA
        # ======================================================================
        self.header_box = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(58),
            padding=[dp(10), dp(6), dp(10), dp(6)],
            spacing=dp(6),
        )
        self.btn_back = MDIconButton(
            icon="arrow-left",
            theme_text_color="Custom",
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.volver_inicio(),
        )
        self.lbl_header = MDLabel(
            text="Acceso al Sistema",
            font_style="Subtitle1",
            bold=True,
            theme_text_color="Custom",
            shorten=True,
            pos_hint={"center_y": 0.5},
        )
        self.btn_tema = MDIconButton(
            icon="weather-night",
            theme_text_color="Custom",
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self._alternar_tema_login(),
        )
        self.btn_nuevo_user = MDRoundFlatButton(
            text="+ Nuevo Usuario",
            font_size="12sp",
            pos_hint={"center_y": 0.5},
            on_release=lambda x: self.ir_a_pantalla("register"),
        )

        self.header_box.add_widget(self.btn_back)
        self.header_box.add_widget(self.lbl_header)
        self.header_box.add_widget(self.btn_tema)
        self.header_box.add_widget(self.btn_nuevo_user)
        self.root_box.add_widget(self.header_box)

        # ======================================================================
        # 2. CONTENIDO CENTRADO Y AIREADO
        # ======================================================================
        scroll = MDScrollView(do_scroll_x=False, do_scroll_y=True)
        outer_body = MDBoxLayout(
            orientation="vertical",
            padding=[dp(16), dp(14), dp(16), dp(20)],
            size_hint_y=None,
        )
        outer_body.bind(minimum_height=outer_body.setter("height"))

        self.content_column = MDBoxLayout(
            orientation="vertical",
            spacing=dp(12),
            size_hint=(None, None),
            pos_hint={"center_x": 0.5},
        )
        self.content_column.bind(minimum_height=self.content_column.setter("height"))

        # --- TARJETA DE MARCA CENTRADA ---
        self.brand_card = MDCard(
            orientation="horizontal",
            padding=[dp(16), dp(10), dp(16), dp(10)],
            spacing=dp(14),
            radius=[dp(18)],
            elevation=0,
            ripple_behavior=False,
            size_hint_y=None,
            height=dp(74),
        )

        ruta_logo = self._buscar_logo_marca()
        if ruta_logo:
            img_brand = Image(source=ruta_logo, fit_mode="contain")
            img_brand.reload()
            self.brand_card.add_widget(img_brand)
        else:
            self.store_badge = MDCard(
                size_hint=(None, None),
                size=(dp(48), dp(48)),
                radius=[dp(14)],
                elevation=0,
                ripple_behavior=False,
                pos_hint={"center_y": 0.5},
            )
            badge_center = AnchorLayout(anchor_x="center", anchor_y="center")
            self.icon_store = MDIcon(
                icon="storefront-outline",
                halign="center",
                valign="center",
                font_size="26sp",
                size_hint=(None, None),
                size=(dp(28), dp(28)),
                theme_text_color="Custom",
            )
            badge_center.add_widget(self.icon_store)
            self.store_badge.add_widget(badge_center)

            brand_center = MDBoxLayout(
                orientation="vertical",
                spacing=dp(2),
                pos_hint={"center_y": 0.5},
            )
            title_row = MDBoxLayout(
                orientation="horizontal",
                spacing=dp(6),
                size_hint_y=None,
                height=dp(26),
            )
            self.icon_cart = MDIcon(
                icon="cart-check",
                size_hint_x=None,
                width=dp(22),
                font_size="21sp",
                theme_text_color="Custom",
                pos_hint={"center_y": 0.5},
            )
            self.lbl_brand_title = MDLabel(
                text="",
                markup=True,
                font_style="H6",
                pos_hint={"center_y": 0.5},
            )
            title_row.add_widget(self.icon_cart)
            title_row.add_widget(self.lbl_brand_title)

            self.lbl_slogan = MDLabel(
                text="Tu negocio, más simple",
                font_style="Caption",
                theme_text_color="Custom",
                size_hint_y=None,
                height=dp(16),
            )
            brand_center.add_widget(title_row)
            brand_center.add_widget(self.lbl_slogan)

            self.brand_card.add_widget(self.store_badge)
            self.brand_card.add_widget(brand_center)

        self.content_column.add_widget(self.brand_card)

        # --- ENCABEZADO USUARIOS REGISTRADOS ---
        users_header = MDBoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(20),
        )
        self.lbl_select_perfil = MDLabel(
            text="Selecciona tu perfil",
            font_style="Caption",
            bold=True,
            theme_text_color="Custom",
            size_hint_x=0.60,
        )
        self.lbl_pin_o_correo = MDLabel(
            text="PIN rápido o Correo",
            font_style="Caption",
            halign="right",
            theme_text_color="Custom",
            size_hint_x=0.40,
        )
        users_header.add_widget(self.lbl_select_perfil)
        users_header.add_widget(self.lbl_pin_o_correo)
        self.content_column.add_widget(users_header)

        # Lista horizontal de tarjetas de usuarios
        self.users_scroll = MDScrollView(
            do_scroll_x=True,
            do_scroll_y=False,
            size_hint_y=None,
            height=dp(72),
        )
        self.users_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_x=None,
            size_hint_y=None,
            height=dp(68),
            padding=[dp(2), dp(2), dp(2), dp(2)],
        )
        self.users_row.bind(minimum_width=self.users_row.setter("width"))
        self.users_scroll.add_widget(self.users_row)
        self.content_column.add_widget(self.users_scroll)

        # --- SELECTOR SEGMENTADO (PIN / CORREO) ---
        self.tabs_shell = MDCard(
            orientation="horizontal",
            padding=dp(4),
            spacing=dp(6),
            radius=[dp(16)],
            elevation=0,
            ripple_behavior=False,
            size_hint_y=None,
            height=dp(44),
        )
        self.btn_tab_pin = MDFillRoundFlatButton(
            text="Ingresar con PIN",
            font_size="13sp",
            size_hint=(0.5, 1),
            on_release=lambda x: self.cambiar_modo_login("pin"),
        )
        self.btn_tab_correo = MDFillRoundFlatButton(
            text="Correo y Contraseña",
            font_size="13sp",
            size_hint=(0.5, 1),
            on_release=lambda x: self.cambiar_modo_login("correo"),
        )
        self.tabs_shell.add_widget(self.btn_tab_pin)
        self.tabs_shell.add_widget(self.btn_tab_correo)
        self.content_column.add_widget(self.tabs_shell)

        # --- CONTENEDOR DINÁMICO (TECLADO PIN O FORMULARIO CORREO) ---
        self.auth_container = MDBoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None,
        )
        self.auth_container.bind(minimum_height=self.auth_container.setter("height"))
        self.content_column.add_widget(self.auth_container)

        self._construir_panel_pin()
        self._construir_panel_correo()

        outer_body.add_widget(self.content_column)
        scroll.add_widget(outer_body)
        self.root_box.add_widget(scroll)
        self.add_widget(self.root_box)

        Window.bind(width=self._adaptar_ancho_columna)
        Window.bind(on_key_down=self._manejar_teclado_fisico)
        self._adaptar_ancho_columna()
        self.aplicar_tema()

    def _adaptar_ancho_columna(self, *args):
        ancho_disponible = max(dp(300), Window.width - dp(32))
        self.content_column.width = min(ancho_disponible, dp(440))

    def _buscar_logo_marca(self):
        carpetas = [os.path.join(os.path.abspath("."), "assets")]
        if mobile_utils and hasattr(mobile_utils, "get_subdir"):
            try:
                carpetas.append(mobile_utils.get_subdir("assets"))
            except Exception:
                pass
        for carpeta in carpetas:
            if not carpeta:
                continue
            for nombre in ("welcome_banner.png", "logo_banner.png", "logo.png", "logo.jpg"):
                ruta = os.path.join(carpeta, nombre)
                if os.path.exists(ruta):
                    return ruta
        return ""

    def _alternar_tema_login(self):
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
        self.lbl_header.text_color = p["navy_brand"]
        self.btn_tema.icon = "white-balance-sunny" if es_oscuro else "weather-night"
        self.btn_tema.text_color = p["navy_brand"]
        self.btn_nuevo_user.text_color = p["emerald_brand"]
        self.btn_nuevo_user.line_color = (
            p["emerald_brand"][0],
            p["emerald_brand"][1],
            p["emerald_brand"][2],
            0.50,
        )

        self.brand_card.md_bg_color = p["card_surface"]
        self.brand_card.line_color = p["border_subtle"]
        if hasattr(self, "store_badge"):
            self.store_badge.md_bg_color = p["emerald_soft"]
            self.icon_store.text_color = p["emerald_brand"]
            self.icon_cart.text_color = p["emerald_brand"]
        if hasattr(self, "lbl_brand_title"):
            self.lbl_brand_title.text = (
                f"[b][color={p['navy_hex']}]Venta[/color] "
                f"[color={p['emerald_hex']}]Fácil[/color][/b]"
            )
        if hasattr(self, "lbl_slogan"):
            self.lbl_slogan.text_color = p["text_muted"]

        self.lbl_select_perfil.text_color = p["navy_brand"]
        self.lbl_pin_o_correo.text_color = p["text_muted"]
        self.tabs_shell.md_bg_color = p["tab_shell_bg"]

        self.panel_pin.md_bg_color = p["card_surface"]
        self.panel_pin.line_color = p["border_subtle"]
        self.lbl_pin_titulo.text_color = p["navy_brand"]

        for tecla_info in self._teclas_pin:
            tecla_info["card"].md_bg_color = tecla_info["bg_getter"](p)
            tecla_info["card"].line_color = tecla_info["border_getter"](p)
            tecla_info["label"].text_color = tecla_info["color_getter"](p)

        if self._btn_borrar_pin:
            self._btn_borrar_pin.md_bg_color = p["coral_soft"]
            self._btn_borrar_pin.line_color = p["coral_border"]
        if self._icono_borrar_pin:
            self._icono_borrar_pin.text_color = p["coral_alert"]

        self.panel_correo.md_bg_color = p["card_surface"]
        self.panel_correo.line_color = p["border_subtle"]

        self._actualizar_indicadores_pin()
        self._aplicar_estilo_pestanas(p)
        self.cargar_usuarios_registrados()

    def _aplicar_estilo_pestanas(self, p=None):
        if p is None:
            p = get_paleta()
        if self.modo_login == "pin":
            self.btn_tab_pin.md_bg_color = p["emerald_brand"]
            self.btn_tab_pin.text_color = (1, 1, 1, 1)
            self.btn_tab_correo.md_bg_color = (0, 0, 0, 0)
            self.btn_tab_correo.text_color = p["navy_brand"]
        else:
            self.btn_tab_correo.md_bg_color = p["emerald_brand"]
            self.btn_tab_correo.text_color = (1, 1, 1, 1)
            self.btn_tab_pin.md_bg_color = (0, 0, 0, 0)
            self.btn_tab_pin.text_color = p["navy_brand"]

    # ==========================================================================
    # PANEL DE ACCESO POR PIN DE 4 DÍGITOS (INDICADORES + TECLADO SIMÉTRICO)
    # ==========================================================================
    def _construir_panel_pin(self):
        p = get_paleta()
        self.panel_pin = MDCard(
            orientation="vertical",
            padding=[dp(16), dp(14), dp(16), dp(16)],
            spacing=dp(12),
            radius=[dp(20)],
            elevation=0,
            ripple_behavior=False,
            size_hint_y=None,
        )
        self.panel_pin.bind(minimum_height=self.panel_pin.setter("height"))

        self.lbl_pin_titulo = MDLabel(
            text="Ingresa tu PIN de 4 dígitos",
            font_style="Subtitle2",
            bold=True,
            halign="center",
            theme_text_color="Custom",
            size_hint_y=None,
            height=dp(22),
        )
        self.panel_pin.add_widget(self.lbl_pin_titulo)

        dots_wrapper = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint_y=None,
            height=dp(36),
        )
        dots_row = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(16),
            size_hint=(None, None),
            size=(dp(136), dp(26)),
        )
        self._pin_dots = []
        for _ in range(4):
            dot = MDCard(
                size_hint=(None, None),
                size=(dp(22), dp(22)),
                radius=[dp(11)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["dot_empty_bg"],
                line_color=p["dot_empty_border"],
            )
            self._pin_dots.append(dot)
            dots_row.add_widget(dot)
        dots_wrapper.add_widget(dots_row)
        self.panel_pin.add_widget(dots_wrapper)

        keypad_wrapper = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint_y=None,
            height=dp(214),
        )
        keypad = MDGridLayout(
            cols=3,
            spacing=dp(10),
            size_hint=(None, None),
            size=(dp(284), dp(210)),
        )

        for t in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
            keypad.add_widget(
                self._crear_tecla_pin(
                    texto=t,
                    bg_getter=lambda pal: pal["key_bg"],
                    border_getter=lambda pal: pal["border_subtle"],
                    color_getter=lambda pal: pal["navy_brand"],
                    font_size="18sp",
                    on_press=lambda x, dig=t: self.agregar_digito_pin(dig),
                )
            )

        keypad.add_widget(
            self._crear_tecla_pin(
                texto="Limpiar",
                bg_getter=lambda pal: pal["key_clear_bg"],
                border_getter=lambda pal: pal["border_subtle"],
                color_getter=lambda pal: pal["text_muted"],
                font_size="12sp",
                on_press=lambda x: self._limpiar_pin(),
            )
        )

        keypad.add_widget(
            self._crear_tecla_pin(
                texto="0",
                bg_getter=lambda pal: pal["key_bg"],
                border_getter=lambda pal: pal["border_subtle"],
                color_getter=lambda pal: pal["navy_brand"],
                font_size="18sp",
                on_press=lambda x: self.agregar_digito_pin("0"),
            )
        )

        self._btn_borrar_pin = MDCard(
            size_hint=(None, None),
            size=(dp(88), dp(45)),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=p["coral_soft"],
            line_color=p["coral_border"],
            on_release=lambda x: self.borrar_ultimo_digito(),
        )
        b_center = AnchorLayout(anchor_x="center", anchor_y="center")
        self._icono_borrar_pin = MDIcon(
            icon="backspace-outline",
            halign="center",
            valign="center",
            font_size="20sp",
            size_hint=(None, None),
            size=(dp(22), dp(22)),
            theme_text_color="Custom",
            text_color=p["coral_alert"],
        )
        b_center.add_widget(self._icono_borrar_pin)
        self._btn_borrar_pin.add_widget(b_center)
        keypad.add_widget(self._btn_borrar_pin)

        keypad_wrapper.add_widget(keypad)
        self.panel_pin.add_widget(keypad_wrapper)

    def _crear_tecla_pin(
        self, texto, bg_getter, border_getter, color_getter, font_size, on_press
    ):
        p = get_paleta()
        tecla = MDCard(
            size_hint=(None, None),
            size=(dp(88), dp(45)),
            radius=[dp(14)],
            elevation=0,
            ripple_behavior=False,
            md_bg_color=bg_getter(p),
            line_color=border_getter(p),
            on_release=on_press,
        )
        center = AnchorLayout(anchor_x="center", anchor_y="center")
        lbl = MDLabel(
            text=texto,
            font_size=font_size,
            bold=True,
            halign="center",
            valign="center",
            size_hint=(None, None),
            size=(dp(80), dp(24)),
            theme_text_color="Custom",
            text_color=color_getter(p),
        )
        center.add_widget(lbl)
        tecla.add_widget(center)
        self._teclas_pin.append(
            {
                "card": tecla,
                "label": lbl,
                "bg_getter": bg_getter,
                "border_getter": border_getter,
                "color_getter": color_getter,
            }
        )
        return tecla

    # ==========================================================================
    # PANEL DE ACCESO POR CORREO Y CONTRASEÑA
    # ==========================================================================
    def _construir_panel_correo(self):
        p = get_paleta()
        self.panel_correo = MDCard(
            orientation="vertical",
            padding=[dp(16), dp(16), dp(16), dp(16)],
            spacing=dp(12),
            radius=[dp(20)],
            elevation=0,
            ripple_behavior=False,
            size_hint_y=None,
        )
        self.panel_correo.bind(minimum_height=self.panel_correo.setter("height"))

        self.input_email = MDTextField(
            hint_text="Correo electrónico o usuario",
            mode="rectangle",
            icon_left="email-outline",
            size_hint_y=None,
            height=dp(52),
        )
        self.input_password = MDTextField(
            hint_text="Contraseña",
            mode="rectangle",
            icon_left="lock-outline",
            password=True,
            size_hint_y=None,
            height=dp(52),
            on_text_validate=self.autenticar_por_correo,
        )
        self.btn_entrar_correo = MDFillRoundFlatButton(
            text="INICIAR SESIÓN",
            icon="login",
            font_size="14sp",
            size_hint=(1, None),
            height=dp(46),
            md_bg_color=p["emerald_brand"],
            on_release=self.autenticar_por_correo,
        )

        self.panel_correo.add_widget(self.input_email)
        self.panel_correo.add_widget(self.input_password)
        self.panel_correo.add_widget(self.btn_entrar_correo)

    # ==========================================================================
    # GESTIÓN DE USUARIOS Y AUTENTICACIÓN
    # ==========================================================================
    def on_pre_enter(self, *args):
        self.aplicar_tema()
        self._adaptar_ancho_columna()
        self._autenticando = False
        self.usuario_seleccionado = None
        self.lbl_pin_titulo.text = "Ingresa tu PIN de 4 dígitos"
        self._limpiar_pin()
        self.input_password.text = ""
        self.cargar_usuarios_registrados()
        Clock.schedule_once(lambda dt: self._actualizar_ancho_fila_usuarios(), 0.05)
        self.cambiar_modo_login("pin")

    def _actualizar_ancho_fila_usuarios(self):
        n = len(self.users_row.children)
        if n == 0:
            self.users_row.width = dp(10)
            return
        total_w = (
            sum(w.width for w in self.users_row.children)
            + max(0, n - 1) * self.users_row.spacing
            + dp(8)
        )
        self.users_row.width = total_w
        if hasattr(self, "users_scroll"):
            self.users_scroll.scroll_x = 0.0

    def cargar_usuarios_registrados(self):
        p = get_paleta()
        self.users_row.clear_widgets()
        try:
            usuarios = database.get_usuarios() or []
        except Exception as e:
            print(f"[Login] Error cargando usuarios: {e}")
            usuarios = []

        if not usuarios:
            self.users_row.add_widget(
                MDLabel(
                    text="No hay perfiles aún. Toca '+ Nuevo Usuario'.",
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    size_hint=(None, None),
                    size=(dp(280), dp(40)),
                )
            )
            self._actualizar_ancho_fila_usuarios()
            return

        for u in usuarios:
            es_admin = str(u.get("rol") or "admin").lower() != "cajero"
            seleccionado = (
                self.usuario_seleccionado
                and self.usuario_seleccionado.get("id") == u.get("id")
            )

            card = MDCard(
                orientation="horizontal",
                size_hint=(None, None),
                size=(dp(208), dp(60)),
                padding=[dp(8), dp(6), dp(4), dp(6)],
                spacing=dp(7),
                radius=[dp(14)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["emerald_soft"] if seleccionado else p["card_surface"],
                line_color=p["emerald_brand"] if seleccionado else p["border_subtle"],
                on_release=lambda x, usr=u: self.seleccionar_usuario_tarjeta(usr),
            )

            avatar = MDCard(
                size_hint=(None, None),
                size=(dp(34), dp(34)),
                radius=[dp(10)],
                elevation=0,
                ripple_behavior=False,
                md_bg_color=p["emerald_badge_bg"]
                if (es_admin or seleccionado)
                else p["avatar_neutral_bg"],
                pos_hint={"center_y": 0.5},
            )
            av_center = AnchorLayout(anchor_x="center", anchor_y="center")
            av_center.add_widget(
                MDIcon(
                    icon="shield-account"
                    if es_admin
                    else "card-account-details-outline",
                    halign="center",
                    valign="center",
                    font_size="19sp",
                    size_hint=(None, None),
                    size=(dp(20), dp(20)),
                    theme_text_color="Custom",
                    text_color=p["emerald_brand"]
                    if (es_admin or seleccionado)
                    else p["navy_brand"],
                )
            )
            avatar.add_widget(av_center)

            info = MDBoxLayout(
                orientation="vertical",
                spacing=dp(2),
                pos_hint={"center_y": 0.5},
            )
            info.add_widget(
                MDLabel(
                    text=str(u.get("nombre") or "Usuario"),
                    font_style="Subtitle2",
                    bold=True,
                    theme_text_color="Custom",
                    text_color=p["navy_brand"],
                    shorten=True,
                )
            )
            rol_txt = "Admin" if es_admin else "Cajero"
            info.add_widget(
                MDLabel(
                    text=rol_txt,
                    font_style="Caption",
                    theme_text_color="Custom",
                    text_color=p["emerald_brand"] if seleccionado else p["text_muted"],
                    shorten=True,
                )
            )

            btn_del = MDIconButton(
                icon="trash-can-outline",
                icon_size="18sp",
                theme_text_color="Custom",
                text_color=p["coral_alert"],
                size_hint=(None, None),
                size=(dp(28), dp(28)),
                pos_hint={"center_y": 0.5},
                on_release=lambda x, usr=u: self.confirmar_eliminar_usuario(usr),
            )

            card.add_widget(avatar)
            card.add_widget(info)
            card.add_widget(btn_del)
            self.users_row.add_widget(card)

        self._actualizar_ancho_fila_usuarios()

    def seleccionar_usuario_tarjeta(self, usuario):
        self.usuario_seleccionado = usuario
        self.lbl_pin_titulo.text = f"PIN de {usuario['nombre']}"
        self.input_email.text = str(
            usuario.get("email") or usuario.get("usuario") or ""
        )
        self._limpiar_pin()
        self.cargar_usuarios_registrados()

    def _eliminar_usuario_db(self, usuario_id):
        if hasattr(database, "delete_usuario"):
            return database.delete_usuario(usuario_id)
        if hasattr(database, "eliminar_usuario"):
            return database.eliminar_usuario(usuario_id)
        try:
            with database.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
                conn.commit()
                return (cur.rowcount > 0, "Usuario eliminado.")
        except Exception as e:
            return (False, str(e))

    def confirmar_eliminar_usuario(self, usuario):
        p = get_paleta()

        def ejecutar_eliminacion(inst):
            exito, mensaje = self._eliminar_usuario_db(usuario["id"])
            self.confirm_dialog.dismiss()
            if exito:
                if (
                    self.usuario_seleccionado
                    and self.usuario_seleccionado.get("id") == usuario["id"]
                ):
                    self.usuario_seleccionado = None
                    self.lbl_pin_titulo.text = "Ingresa tu PIN de 4 dígitos"
                self.cargar_usuarios_registrados()
            else:
                self._mostrar_alerta("No se pudo eliminar", mensaje)

        self.confirm_dialog = MDDialog(
            title="Eliminar Usuario",
            text=f"¿Deseas eliminar a '{usuario['nombre']}' ({usuario.get('rol', 'admin')})?",
            size_hint_x=0.90,
            buttons=[
                MDFlatButton(
                    text="CANCELAR",
                    on_release=lambda x: self.confirm_dialog.dismiss(),
                ),
                MDFillRoundFlatButton(
                    text="ELIMINAR",
                    md_bg_color=p["coral_alert"],
                    on_release=ejecutar_eliminacion,
                ),
            ],
        )
        self.confirm_dialog.open()

    def cambiar_modo_login(self, modo):
        p = get_paleta()
        self.modo_login = modo
        self.auth_container.clear_widgets()
        self._aplicar_estilo_pestanas(p)

        if modo == "pin":
            self.auth_container.add_widget(self.panel_pin)
        else:
            if hasattr(self, "btn_entrar_correo"):
                self.btn_entrar_correo.md_bg_color = p["emerald_brand"]
            self.auth_container.add_widget(self.panel_correo)

    def _actualizar_indicadores_pin(self):
        p = get_paleta()
        largo = len(self._pin_actual)
        for idx, dot in enumerate(self._pin_dots):
            if idx < largo:
                dot.md_bg_color = p["emerald_brand"]
                dot.line_color = p["emerald_brand"]
            else:
                dot.md_bg_color = p["dot_empty_bg"]
                dot.line_color = p["dot_empty_border"]

    def _limpiar_pin(self):
        self._pin_actual = ""
        self._actualizar_indicadores_pin()

    def agregar_digito_pin(self, digito):
        if self._autenticando:
            return
        if len(self._pin_actual) < 4:
            self._pin_actual += str(digito)
            self._actualizar_indicadores_pin()
            if len(self._pin_actual) == 4:
                self._autenticando = True
                Clock.schedule_once(lambda dt: self.autenticar_por_pin(), 0.18)

    def borrar_ultimo_digito(self):
        if self._autenticando:
            return
        if self._pin_actual:
            self._pin_actual = self._pin_actual[:-1]
            self._actualizar_indicadores_pin()

    def _manejar_teclado_fisico(self, window, key, scancode, codepoint, modifier):
        if not self.manager or self.manager.current != "login":
            return False
        if self.modo_login != "pin":
            return False
        if self.dialog or self.confirm_dialog:
            return False

        if codepoint and codepoint.isdigit():
            self.agregar_digito_pin(codepoint)
            return True
        if key == 8:
            self.borrar_ultimo_digito()
            return True
        return False

    def _buscar_usuario_por_pin_seguro(self, pin):
        try:
            if hasattr(database, "login_pin"):
                if self.usuario_seleccionado:
                    try:
                        return database.login_pin(
                            pin, usuario=self.usuario_seleccionado.get("id")
                        )
                    except TypeError:
                        return database.login_pin(pin)
                return database.login_pin(pin)
        except Exception as e:
            print(f"[Login] Aviso en database.login_pin: {e}")

        usuarios = database.get_usuarios() if hasattr(database, "get_usuarios") else []
        for u in usuarios or []:
            if str(u.get("pin") or "").strip() == pin:
                if (
                    self.usuario_seleccionado
                    and u.get("id") != self.usuario_seleccionado.get("id")
                ):
                    continue
                return u
        return None

    def autenticar_por_pin(self):
        try:
            pin = self._pin_actual.strip()
            if len(pin) != 4:
                return

            usuario_valido = self._buscar_usuario_por_pin_seguro(pin)
            self._limpiar_pin()

            if usuario_valido:
                self.iniciar_sesion_exitosa(usuario_valido)
            else:
                if self.usuario_seleccionado:
                    self._mostrar_alerta(
                        "PIN Incorrecto",
                        f"El PIN no corresponde a {self.usuario_seleccionado['nombre']}.",
                    )
                else:
                    self._mostrar_alerta(
                        "PIN Incorrecto",
                        "El PIN ingresado no corresponde a ningún usuario registrado.",
                    )
        except Exception as e:
            print(traceback.format_exc())
            self._limpiar_pin()
            self._mostrar_alerta("Error al validar PIN", str(e))
        finally:
            self._autenticando = False

    def autenticar_por_correo(self, *args):
        email = self.input_email.text.strip()
        password = self.input_password.text.strip()

        if not email or not password:
            self._mostrar_alerta(
                "Datos incompletos", "Ingresa tu correo/usuario y tu contraseña."
            )
            return

        try:
            usuario_valido = database.login_usuario(email, password)
        except Exception as e:
            self._mostrar_alerta("Error de acceso", str(e))
            return

        if usuario_valido:
            self.input_password.text = ""
            self.iniciar_sesion_exitosa(usuario_valido)
        else:
            self._mostrar_alerta(
                "Credenciales inválidas", "El correo o la contraseña son incorrectos."
            )

    def iniciar_sesion_exitosa(self, usuario):
        app = App.get_running_app()
        if app:
            app.usuario_actual = usuario

        if str(usuario.get("rol") or "").lower() == "cajero":
            self.ir_a_pantalla("pos")
        else:
            self.ir_a_pantalla("dashboard")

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
            size_hint_x=0.90,
            buttons=[
                MDFillRoundFlatButton(
                    text="ENTENDIDO",
                    md_bg_color=p["emerald_brand"],
                    on_release=lambda x: self._cerrar_alerta(),
                )
            ],
        )
        self.dialog.open()

    def _cerrar_alerta(self):
        if self.dialog:
            try:
                self.dialog.dismiss()
            except Exception:
                pass
            self.dialog = None

    def volver_inicio(self):
        if self.manager and "welcome" in self.manager.screen_names:
            self.manager.current = "welcome"

    def ir_a_pantalla(self, nombre):
        if not self.manager:
            return
        equivalencias = {
            "dashboard": ["dashboard"],
            "pos": ["pos"],
            "register": ["register", "register_user", "registro"],
            "welcome": ["welcome"],
        }
        for candidato in equivalencias.get(nombre, [nombre]):
            if candidato in self.manager.screen_names:
                try:
                    self.manager.current = candidato
                    return
                except Exception as e:
                    print(f"[Login] Error navegando a {candidato}: {e}")
                    print(traceback.format_exc())
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDFillRoundFlatButton, MDRoundFlatButton
from kivymd.uix.label import MDLabel
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Rectangle, RoundedRectangle, Ellipse, Line


class CartLogoIcon(Widget):
    """Ícono del carrito verde con las líneas de velocidad y el check."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self.update_canvas, size=self.update_canvas)

    def update_canvas(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            cx = self.center_x
            cy = self.center_y

            # Líneas de movimiento (velocidad)
            Color(0.12, 0.58, 0.28, 1)
            Line(points=[cx - dp(48), cy + dp(18), cx - dp(32), cy + dp(18)], width=dp(3.2), cap="round")
            Line(points=[cx - dp(42), cy + dp(6), cx - dp(28), cy + dp(6)], width=dp(3.2), cap="round")
            Line(points=[cx - dp(38), cy - dp(6), cx - dp(26), cy - dp(6)], width=dp(3.2), cap="round")

            # Estructura del Carrito
            Color(0.12, 0.58, 0.28, 1)
            Line(
                points=[
                    cx - dp(22), cy + dp(22),
                    cx - dp(12), cy + dp(22),
                    cx - dp(2), cy - dp(10),
                    cx + dp(28), cy - dp(10),
                    cx + dp(38), cy + dp(18),
                    cx - dp(12), cy + dp(18),
                ],
                width=dp(4.2),
                joint="round",
                cap="round",
            )
            # Ruedas
            Ellipse(pos=(cx - dp(5), cy - dp(22)), size=(dp(10), dp(10)))
            Ellipse(pos=(cx + dp(20), cy - dp(22)), size=(dp(10), dp(10)))

            # Círculo verde con Check de verificación
            Color(0.12, 0.58, 0.28, 1)
            Ellipse(pos=(cx + dp(14), cy - dp(18)), size=(dp(30), dp(30)))

            Color(1, 1, 1, 1)
            Line(
                points=[
                    cx + dp(21), cy - dp(4),
                    cx + dp(27), cy - dp(10),
                    cx + dp(36), cy - dp(1),
                ],
                width=dp(3.2),
                cap="round",
                joint="round",
            )


class StoreIllustration(Widget):
    """Ilustración vectorial completa y detallada de la tienda estilo 3D suave."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self.update_canvas, size=self.update_canvas)

    def update_canvas(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            cx = self.center_x
            cy = self.center_y - dp(6)

            # 1. NUBES DE FONDO (Ondas pastel verde y azul)
            Color(0.82, 0.94, 0.85, 0.9)
            Ellipse(pos=(cx - dp(160), cy - dp(20)), size=(dp(180), dp(120)))
            Color(0.82, 0.90, 0.98, 0.9)
            Ellipse(pos=(cx - dp(10), cy - dp(30)), size=(dp(180), dp(110)))

            # Base/Suelo de la tienda
            Color(0.92, 0.93, 0.94, 1)
            RoundedRectangle(pos=(cx - dp(105), cy - dp(80)), size=(dp(210), dp(15)), radius=[dp(4)])

            # Escalón de entrada
            Color(0.85, 0.86, 0.88, 1)
            RoundedRectangle(pos=(cx - dp(75), cy - dp(68)), size=(dp(36), dp(6)), radius=[dp(2)])

            # 2. ESTRUCTURA DE LA TIENDA (Paredes)
            Color(0.97, 0.96, 0.93, 1)
            RoundedRectangle(pos=(cx - dp(95), cy - dp(65)), size=(dp(190), dp(105)), radius=[dp(6)])

            # 3. TOLDO DE FRUCTERÍA / TIENDA (Techo a franjas)
            stripes = 8
            stripe_w = dp(200) / stripes

            # Sombra debajo del toldo
            Color(0, 0, 0, 0.08)
            RoundedRectangle(pos=(cx - dp(102), cy + dp(28)), size=(dp(204), dp(12)), radius=[dp(6)])

            # Franjas curvas del toldo
            for i in range(stripes):
                x_pos = cx - dp(100) + (i * stripe_w)
                if i % 2 == 0:
                    Color(0.18, 0.62, 0.28, 1)
                else:
                    Color(0.98, 0.98, 0.98, 1)

                RoundedRectangle(
                    pos=(x_pos, cy + dp(32)),
                    size=(stripe_w, dp(32)),
                    radius=[0, 0, dp(8), dp(8)],
                )

            # Tejado verde superior
            Color(0.15, 0.52, 0.22, 1)
            RoundedRectangle(pos=(cx - dp(102), cy + dp(58)), size=(dp(204), dp(12)), radius=[dp(6)])

            # 4. PUERTA PRINCIPAL (Verde Esmeralda)
            Color(0.18, 0.55, 0.45, 1)
            RoundedRectangle(pos=(cx - dp(78), cy - dp(65)), size=(dp(42), dp(75)), radius=[dp(4)])

            # Marco interior y cristal de la puerta
            Color(0.85, 0.96, 0.96, 1)
            RoundedRectangle(pos=(cx - dp(72), cy - dp(30)), size=(dp(30), dp(34)), radius=[dp(2)])
            Color(0.18, 0.55, 0.45, 1)
            Line(points=[cx - dp(57), cy - dp(30), cx - dp(57), cy + dp(4)], width=dp(1.2))

            # Manija de la puerta
            Color(0.9, 0.9, 0.9, 1)
            Ellipse(pos=(cx - dp(42), cy - dp(40)), size=(dp(4), dp(4)))

            # 5. VENTANALES (3 Ventanas verticales)
            win_width = dp(24)
            win_height = dp(42)
            win_positions = [cx - dp(24), cx + dp(8), cx + dp(40)]

            for wx in win_positions:
                Color(0.18, 0.52, 0.62, 1)
                RoundedRectangle(pos=(wx, cy - dp(20)), size=(win_width, win_height), radius=[dp(3)])
                Color(0.82, 0.94, 0.98, 1)
                RoundedRectangle(
                    pos=(wx + dp(2), cy - dp(18)),
                    size=(win_width - dp(4), win_height - dp(4)),
                    radius=[dp(2)],
                )
                Color(0.12, 0.42, 0.52, 1)
                RoundedRectangle(
                    pos=(wx - dp(2), cy - dp(22)),
                    size=(win_width + dp(4), dp(4)),
                    radius=[dp(1)],
                )

            # 6. CAJA REGISTRADORA / MOSTRADOR EN EL FRENTE
            Color(0.12, 0.22, 0.42, 1)
            RoundedRectangle(pos=(cx + dp(18), cy - dp(70)), size=(dp(55), dp(30)), radius=[dp(4)])
            Color(0.22, 0.45, 0.72, 1)
            RoundedRectangle(pos=(cx + dp(28), cy - dp(50)), size=(dp(28), dp(22)), radius=[dp(3)])
            Color(0.85, 0.95, 1, 1)
            Rectangle(pos=(cx + dp(31), cy - dp(47)), size=(dp(22), dp(16)))
            Color(0.8, 0.85, 0.9, 1)
            Rectangle(pos=(cx + dp(24), cy - dp(65)), size=(dp(22), dp(8)))

            # 7. MACETAS DE PLANTAS LATERALES
            Color(0.18, 0.28, 0.38, 1)
            RoundedRectangle(pos=(cx - dp(122), cy - dp(72)), size=(dp(22), dp(26)), radius=[dp(3)])
            Color(0.22, 0.65, 0.28, 1)
            Ellipse(pos=(cx - dp(128), cy - dp(54)), size=(dp(34), dp(40)))

            Color(0.18, 0.28, 0.38, 1)
            RoundedRectangle(pos=(cx + dp(100), cy - dp(72)), size=(dp(22), dp(26)), radius=[dp(3)])
            Color(0.22, 0.65, 0.28, 1)
            Ellipse(pos=(cx + dp(94), cy - dp(54)), size=(dp(34), dp(40)))


class WelcomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        layout = MDBoxLayout(
            orientation="vertical",
            md_bg_color=(0.97, 0.98, 0.99, 1),
            padding=[dp(24), dp(22), dp(24), dp(28)],
            spacing=dp(10),
        )

        # 1. ENCABEZADO ALINEADO EN UNA SOLA LÍNEA
        header_box = MDBoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(154),
            spacing=dp(6),
        )

        cart_icon = CartLogoIcon(
            size_hint=(None, None),
            size=(dp(100), dp(70)),
            pos_hint={"center_x": 0.5},
        )

        lbl_titulo = MDLabel(
            text="[color=#143366]Venta [/color][color=#1F9447]Fácil[/color]",
            markup=True,
            font_style="H4",
            bold=True,
            halign="center",
            valign="center",
            size_hint_y=None,
            height=dp(44),
        )

        slogan = MDLabel(
            text="Tu negocio, más simple",
            font_style="Subtitle1",
            halign="center",
            valign="center",
            theme_text_color="Custom",
            text_color=(0.30, 0.33, 0.38, 1),
            size_hint_y=None,
            height=dp(26),
        )

        header_box.add_widget(cart_icon)
        header_box.add_widget(lbl_titulo)
        header_box.add_widget(slogan)

        # 2. ILUSTRACIÓN DE TIENDA COMPLETA
        illustration = StoreIllustration(size_hint=(1, 1))

        # 3. BOTONES DE ACCIÓN CENTRADOS Y PROPORCIONADOS
        self.buttons_box = MDBoxLayout(
            orientation="vertical",
            spacing=dp(12),
            size_hint=(None, None),
            height=dp(112),
            pos_hint={"center_x": 0.5},
        )

        btn_login = MDFillRoundFlatButton(
            text="Iniciar sesión  >",
            size_hint=(1, None),
            height=dp(48),
            md_bg_color=(0.12, 0.58, 0.28, 1),
            font_size="16sp",
            on_release=self.go_to_login,
        )

        btn_register = MDRoundFlatButton(
            text="Crear cuenta",
            size_hint=(1, None),
            height=dp(48),
            line_color=(0.12, 0.58, 0.28, 1),
            text_color=(0.08, 0.2, 0.4, 1),
            font_size="16sp",
            on_release=self.go_to_register,
        )

        self.buttons_box.add_widget(btn_login)
        self.buttons_box.add_widget(btn_register)

        layout.add_widget(header_box)
        layout.add_widget(illustration)
        layout.add_widget(self.buttons_box)

        self.add_widget(layout)
        Window.bind(width=self._adaptar_ancho_botones)
        self._adaptar_ancho_botones()

    def _adaptar_ancho_botones(self, *args):
        ancho_disponible = max(dp(240), Window.width - dp(48))
        self.buttons_box.width = min(ancho_disponible, dp(420))

    def go_to_login(self, *args):
        self.manager.current = "login"

    def go_to_register(self, *args):
        self.manager.current = "register"
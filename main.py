import os
import sys
import faulthandler
import traceback

from kivy.config import Config
from kivy.utils import platform

# Simula pantalla vertical de celular solo al probar en PC
if platform not in ("android", "ios"):
    Config.set("graphics", "width", "360")
    Config.set("graphics", "height", "800")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_CRASH_PATH = os.path.join(BASE_DIR, "crash_ventafacil.log")

# Registra incluso fallos nativos de OpenGL/SDL2 en crash_ventafacil.log
_crash_file = open(LOG_CRASH_PATH, "w", encoding="utf-8")
faulthandler.enable(file=_crash_file, all_threads=True)

from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.base import ExceptionHandler, ExceptionManager
from kivy.clock import Clock
from kivy.metrics import dp
from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDFillRoundFlatButton
from kivy.uix.screenmanager import Screen, ScreenManager, NoTransition

# Importación de módulos
from views.welcome import WelcomeScreen
from views.login import LoginScreen
from views.register_user import RegisterScreen
from views.dashboard import DashboardScreen
from views.pos import POSScreen
from views.checkout import CheckoutScreen
from views.inventory import InventoryScreen
from views.expenses import ExpensesScreen
from views.closure import ClosureScreen
from views.reports import ReportsScreen

import database
from theme_utils import get_paleta


def _registrar_error_en_archivo(titulo, detalle):
    try:
        with open(LOG_CRASH_PATH, "a", encoding="utf-8") as f:
            f.write(f"\n=== {titulo} ===\n{detalle}\n")
    except Exception:
        pass


def _excepthook_global(exc_type, exc_value, exc_tb):
    tb_texto = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(tb_texto, file=sys.stderr)
    _registrar_error_en_archivo("UNHANDLED EXCEPTION", tb_texto)


sys.excepthook = _excepthook_global


class SafeCrashHandler(ExceptionHandler):
    """Evita que la app se cierre ante excepciones de Kivy y muestra el error."""

    def handle_exception(self, inst):
        tb_texto = traceback.format_exc()
        print("\n" + "=" * 60)
        print("ERROR CAPTURADO EN VENTAFACIL:")
        print(tb_texto)
        print("=" * 60 + "\n")
        _registrar_error_en_archivo("KIVY EXCEPTION", tb_texto)

        lineas = [l.strip() for l in tb_texto.strip().splitlines() if l.strip()]
        resumen = "\n".join(lineas[-4:]) if len(lineas) >= 4 else str(inst)

        app = MDApp.get_running_app()
        if app and hasattr(app, "mostrar_error_global"):
            Clock.schedule_once(lambda dt: app.mostrar_error_global(resumen), 0.05)

        return ExceptionManager.PASS


class SafeScreenManager(ScreenManager):
    """ScreenManager seguro con resolución de alias y cambio diferido anti-crash."""

    ALIASES = {
        "venta": "pos",
        "ventas": "pos",
        "nueva_venta": "pos",
        "nuevaventa": "pos",
        "punto_venta": "pos",
        "puntoventa": "pos",
        "cobrar": "checkout",
        "cobro": "checkout",
        "inventario": "inventory",
        "productos": "inventory",
        "gastos": "expenses",
        "egresos": "expenses",
        "cierre": "closure",
        "cierre_caja": "closure",
        "cierrecaja": "closure",
        "caja": "closure",
        "reportes": "reports",
        "estadisticas": "reports",
        "registro": "register",
        "register_user": "register",
    }

    def __init__(self, factories, initial_screen="welcome", **kwargs):
        super().__init__(**kwargs)
        self._factories = dict(factories)
        self._cambiando = False

        # Instanciamos inicialmente todas las pantallas en orden seguro
        # para evitar remove_widget/add_widget en mitad de un toque (causa de crash SDL2)
        if initial_screen in self._factories:
            clase_ini = self._factories.pop(initial_screen)
            self.add_widget(clase_ini(name=initial_screen))

        for nombre, clase_vista in list(self._factories.items()):
            try:
                self.add_widget(clase_vista(name=nombre))
            except Exception as e:
                tb = traceback.format_exc()
                _registrar_error_en_archivo(f"ERROR AL CREAR VISTA '{nombre}'", tb)
                print(f"[Main] Error creando vista '{nombre}': {e}")
                self.add_widget(Screen(name=nombre))
        self._factories.clear()

    def _resolver_nombre(self, name):
        clave = str(name or "").strip().lower()
        return self.ALIASES.get(clave, name)

    def has_screen(self, name):
        return super().has_screen(self._resolver_nombre(name))

    def get_screen(self, name):
        return super().get_screen(self._resolver_nombre(name))

    def ir_a(self, name):
        real_name = self._resolver_nombre(name)
        if super().has_screen(real_name):
            Clock.schedule_once(
                lambda dt: super(SafeScreenManager, self).__setattr__("current", real_name),
                0.03,
            )

    def on_current(self, instance, value):
        real_name = self._resolver_nombre(value)
        if real_name != value and super().has_screen(real_name):
            Clock.schedule_once(lambda dt: setattr(self, "current", real_name), 0)
            return
        super().on_current(instance, real_name)


class VentaFacilApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._error_dialog = None
        self.usuario_actual = None
        self.tema_actual = "claro"
        self.root_container = None

    def inicializar_tema(self):
        self.tema_actual = database.get_tema("claro")
        paleta = get_paleta(self.tema_actual)
        self.theme_cls.theme_style = paleta["theme_style"]
        self.theme_cls.primary_palette = "Green"
        self.theme_cls.accent_palette = "Teal"

    def alternar_tema(self):
        nuevo = "oscuro" if getattr(self, "tema_actual", "claro") == "claro" else "claro"
        self.tema_actual = database.set_tema(nuevo)
        paleta = get_paleta(self.tema_actual)
        self.theme_cls.theme_style = paleta["theme_style"]

        if self.root_container:
            self.root_container.md_bg_color = paleta["bg_canvas"]

        if hasattr(self, "sm") and self.sm and self.sm.current_screen:
            actual = self.sm.current_screen
            if hasattr(actual, "aplicar_tema"):
                actual.aplicar_tema()
            elif hasattr(actual, "on_pre_enter"):
                actual.on_pre_enter()

    def mostrar_error_global(self, detalle):
        if self._error_dialog:
            try:
                self._error_dialog.dismiss()
            except Exception:
                pass
        self._error_dialog = MDDialog(
            title="Error detectado en pantalla",
            text=str(detalle),
            buttons=[
                MDFillRoundFlatButton(
                    text="ENTENDIDO",
                    md_bg_color=(0.82, 0.20, 0.20, 1),
                    on_release=lambda x: self._error_dialog.dismiss(),
                )
            ],
        )
        self._error_dialog.open()

    def _aplicar_fuente_global(self):
        cwd_dir = os.path.abspath(".")
        win_user_fonts = os.path.join(
            os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"
        )

        posibles_rutas = [
            os.path.join(BASE_DIR, "assets", "fonts", "DMSans-Regular.ttf"),
            os.path.join(BASE_DIR, "assets", "fonts", "DMSans.ttf"),
            os.path.join(BASE_DIR, "assets", "fonts", "fuente.ttf"),
            os.path.join(BASE_DIR, "assets", "fonts", "verdana.ttf"),
            os.path.join(cwd_dir, "assets", "fonts", "DMSans-Regular.ttf"),
            os.path.join(win_user_fonts, "DMSans-Regular.ttf"),
            r"C:\Windows\Fonts\verdana.ttf",
        ]

        ruta_fuente = next((r for r in posibles_rutas if os.path.exists(r)), None)
        if not ruta_fuente:
            return

        carpeta_fuente = os.path.dirname(ruta_fuente)
        posibles_bold = [
            os.path.join(carpeta_fuente, "DMSans-Bold.ttf"),
            os.path.join(carpeta_fuente, "DMSans-SemiBold.ttf"),
            os.path.join(carpeta_fuente, "fuente_bold.ttf"),
            os.path.join(carpeta_fuente, "verdanab.ttf"),
        ]
        ruta_bold = next((r for r in posibles_bold if os.path.exists(r)), ruta_fuente)

        LabelBase.register(name="FuenteGlobal", fn_regular=ruta_fuente, fn_bold=ruta_bold)
        LabelBase.register(name="Roboto", fn_regular=ruta_fuente, fn_bold=ruta_bold)

        for estilo, config in list(self.theme_cls.font_styles.items()):
            if estilo != "Icon" and isinstance(config, (list, tuple)) and len(config) > 0:
                nueva_config = list(config)
                nueva_config[0] = "FuenteGlobal"
                self.theme_cls.font_styles[estilo] = nueva_config

    def build(self):
        ExceptionManager.add_handler(SafeCrashHandler())
        self.theme_cls.primary_palette = "Green"
        self.theme_cls.theme_style = "Light"

        self._aplicar_fuente_global()
        database.init_db()
        self.inicializar_tema()

        vistas = {
            "welcome": WelcomeScreen,
            "login": LoginScreen,
            "register": RegisterScreen,
            "dashboard": DashboardScreen,
            "pos": POSScreen,
            "checkout": CheckoutScreen,
            "inventory": InventoryScreen,
            "expenses": ExpensesScreen,
            "closure": ClosureScreen,
            "reports": ReportsScreen,
        }

        self.sm = SafeScreenManager(
            vistas, initial_screen="welcome", transition=NoTransition()
        )

        if platform == "android":
            Window.softinput_mode = "below_target"
            paleta = get_paleta(self.tema_actual)
            self.root_container = MDBoxLayout(
                orientation="vertical",
                padding=[0, dp(34), 0, dp(16)],
                md_bg_color=paleta["bg_canvas"],
            )
            self.root_container.add_widget(self.sm)
            return self.root_container

        return self.sm


if __name__ == "__main__":
    VentaFacilApp().run()
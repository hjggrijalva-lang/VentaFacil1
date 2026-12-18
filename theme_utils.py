from kivy.app import App
import database

PALETA_CLARA = {
    "modo": "claro",
    "theme_style": "Light",
    "bg_canvas": (0.955, 0.970, 0.985, 1),
    "card_surface": (1.0, 1.0, 1.0, 1),
    "tab_shell_bg": (0.91, 0.93, 0.96, 1),
    "key_bg": (0.97, 0.98, 0.995, 1),
    "key_clear_bg": (0.95, 0.96, 0.98, 1),
    "dot_empty_bg": (0.93, 0.95, 0.98, 1),
    "dot_empty_border": (0.76, 0.81, 0.88, 1),
    "avatar_neutral_bg": (0.93, 0.95, 0.98, 1),
    "navy_brand": (0.051, 0.169, 0.306, 1),
    "navy_hex": "#0D2B4E",
    "emerald_brand": (0.063, 0.620, 0.282, 1),
    "emerald_hex": "#109E48",
    "emerald_soft": (0.905, 0.980, 0.935, 1),
    "emerald_badge_bg": (0.063, 0.620, 0.282, 0.18),
    "coral_alert": (0.850, 0.180, 0.220, 1),
    "coral_soft": (1.0, 0.925, 0.930, 1),
    "coral_border": (0.850, 0.180, 0.220, 0.35),
    "border_subtle": (0.87, 0.90, 0.94, 1),
    "text_muted": (0.46, 0.53, 0.62, 1),
}

PALETA_OSCURA = {
    "modo": "oscuro",
    "theme_style": "Dark",
    "bg_canvas": (0.055, 0.082, 0.125, 1),
    "card_surface": (0.095, 0.135, 0.195, 1),
    "tab_shell_bg": (0.075, 0.110, 0.165, 1),
    "key_bg": (0.125, 0.175, 0.250, 1),
    "key_clear_bg": (0.105, 0.148, 0.212, 1),
    "dot_empty_bg": (0.080, 0.118, 0.175, 1),
    "dot_empty_border": (0.24, 0.32, 0.44, 1),
    "avatar_neutral_bg": (0.14, 0.20, 0.29, 1),
    "navy_brand": (0.92, 0.95, 0.99, 1),
    "navy_hex": "#EBF2FC",
    "emerald_brand": (0.14, 0.76, 0.38, 1),
    "emerald_hex": "#24C261",
    "emerald_soft": (0.09, 0.24, 0.16, 1),
    "emerald_badge_bg": (0.14, 0.76, 0.38, 0.22),
    "coral_alert": (0.98, 0.36, 0.40, 1),
    "coral_soft": (0.28, 0.10, 0.13, 1),
    "coral_border": (0.98, 0.36, 0.40, 0.45),
    "border_subtle": (0.18, 0.25, 0.35, 1),
    "text_muted": (0.62, 0.69, 0.79, 1),
}


def get_tema_actual():
    app = App.get_running_app()
    if app and getattr(app, "tema_actual", None) in ("claro", "oscuro"):
        return app.tema_actual
    try:
        return database.get_tema("claro")
    except Exception:
        return "claro"


def get_paleta(tema=None):
    modo = tema or get_tema_actual()
    return PALETA_OSCURA if modo == "oscuro" else PALETA_CLARA
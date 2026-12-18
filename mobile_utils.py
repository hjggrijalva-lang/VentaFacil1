import os
import time
import webbrowser
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.utils import platform


def es_android():
    return platform == "android"


def es_pantalla_movil():
    """Retorna True cuando la pantalla está en formato vertical de celular."""
    return Window.width < dp(650)


def get_data_dir():
    """Retorna el directorio persistente seguro en Android o la carpeta local en PC."""
    if es_android():
        app = App.get_running_app()
        if app and getattr(app, "user_data_dir", None):
            os.makedirs(app.user_data_dir, exist_ok=True)
            return app.user_data_dir
    return os.path.abspath(".")


def get_subdir(*partes):
    """Crea y retorna una subcarpeta dentro del almacenamiento seguro de la app."""
    ruta = os.path.join(get_data_dir(), *partes)
    os.makedirs(ruta, exist_ok=True)
    return ruta


def seleccionar_imagen_dispositivo(callback_ruta, fallback_kivy_fn=None):
    """Abre la galería en Android o el selector de archivos/imágenes en PC."""
    try:
        from plyer import filechooser

        def _on_selection(selection):
            if selection and len(selection) > 0 and os.path.exists(selection[0]):
                Clock.schedule_once(lambda dt: callback_ruta(selection[0]), 0)

        filechooser.open_file(
            title="Seleccionar imagen del producto",
            filters=[["Imágenes", "*.png", "*.jpg", "*.jpeg", "*.webp"]],
            on_selection=_on_selection,
        )
        return
    except Exception:
        pass

    if not es_android():
        try:
            from tkinter import Tk, filedialog

            root_tk = Tk()
            root_tk.withdraw()
            root_tk.attributes("-topmost", True)
            ruta = filedialog.askopenfilename(
                title="Seleccionar imagen del producto",
                filetypes=[
                    ("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp"),
                    ("Todos los archivos", "*.*"),
                ],
            )
            root_tk.destroy()
            if ruta and os.path.exists(ruta):
                Clock.schedule_once(lambda dt, r=ruta: callback_ruta(r), 0)
            return
        except Exception:
            pass

    if callable(fallback_kivy_fn):
        fallback_kivy_fn()


def _abrir_camara_android_nativa(ruta_salida, callback_ruta, fallback_galeria_fn=None):
    """Lanza la app de cámara nativa del teléfono Android."""
    try:
        from plyer import camera

        def _on_complete(filepath):
            ruta_final = (
                filepath if (filepath and os.path.exists(filepath)) else ruta_salida
            )
            if os.path.exists(ruta_final):
                Clock.schedule_once(lambda dt: callback_ruta(ruta_final), 0)
            elif callable(fallback_galeria_fn):
                Clock.schedule_once(lambda dt: fallback_galeria_fn(), 0)

        camera.take_picture(filename=ruta_salida, on_complete=_on_complete)
        return
    except Exception:
        pass

    try:
        from jnius import autoclass
        from android import activity

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        MediaStore = autoclass("android.provider.MediaStore")
        File = autoclass("java.io.File")
        Uri = autoclass("android.net.Uri")
        StrictMode = autoclass("android.os.StrictMode")
        VmPolicyBuilder = autoclass("android.os.StrictMode$VmPolicy$Builder")

        StrictMode.setVmPolicy(VmPolicyBuilder().build())
        request_code = 9412

        def _on_activity_result(req_code, result_code, intent):
            if req_code == request_code:
                activity.unbind(on_activity_result=_on_activity_result)
                if result_code == -1 and os.path.exists(ruta_salida):
                    Clock.schedule_once(lambda dt: callback_ruta(ruta_salida), 0)
                elif callable(fallback_galeria_fn):
                    Clock.schedule_once(lambda dt: fallback_galeria_fn(), 0)

        activity.bind(on_activity_result=_on_activity_result)
        intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        intent.putExtra(MediaStore.EXTRA_OUTPUT, Uri.fromFile(File(ruta_salida)))
        PythonActivity.mActivity.startActivityForResult(intent, request_code)
        return
    except Exception:
        pass

    if callable(fallback_galeria_fn):
        fallback_galeria_fn()


def _abrir_camara_pc_kivy(ruta_salida, callback_ruta, fallback_galeria_fn=None):
    """Abre la cámara web en PC si está disponible; si no, abre galería."""
    try:
        from kivy.uix.camera import Camera
        from kivymd.uix.boxlayout import MDBoxLayout
        from kivymd.uix.button import MDFlatButton, MDFillRoundFlatButton
        from kivymd.uix.dialog import MDDialog
        from theme_utils import get_paleta

        p = get_paleta()
        cam = Camera(index=0, resolution=(640, 480), play=True)

        # Verifica si el proveedor de cámara logró inicializarse
        if getattr(cam, "_camera", None) is None:
            cam.play = False
            if callable(fallback_galeria_fn):
                fallback_galeria_fn()
            return

        box = MDBoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(280),
            spacing=dp(8),
        )
        box.add_widget(cam)

        dialogo_cam = {}

        def _cerrar(inst=None):
            cam.play = False
            dlg = dialogo_cam.get("ref")
            if dlg:
                dlg.dismiss()

        def _capturar(inst=None):
            try:
                cam.export_to_png(ruta_salida)
                _cerrar()
                if os.path.exists(ruta_salida):
                    callback_ruta(ruta_salida)
                elif callable(fallback_galeria_fn):
                    fallback_galeria_fn()
            except Exception:
                _cerrar()
                if callable(fallback_galeria_fn):
                    fallback_galeria_fn()

        dlg = MDDialog(
            title="Tomar Foto del Producto",
            type="custom",
            size_hint_x=0.92,
            md_bg_color=p["card_surface"],
            content_cls=box,
            buttons=[
                MDFlatButton(
                    text="CANCELAR",
                    theme_text_color="Custom",
                    text_color=p["text_muted"],
                    on_release=_cerrar,
                ),
                MDFillRoundFlatButton(
                    text="CAPTURAR FOTO",
                    md_bg_color=p["emerald_brand"],
                    text_color=(1, 1, 1, 1),
                    on_release=_capturar,
                ),
            ],
        )
        dialogo_cam["ref"] = dlg
        dlg.open()
    except Exception:
        if callable(fallback_galeria_fn):
            fallback_galeria_fn()


def tomar_foto_camara(callback_ruta, fallback_kivy_camera_fn=None):
    """Toma foto en Android o PC, con respaldo automático a galería si no hay cámara."""
    carpeta_tmp = get_subdir("assets", "tmp_cam")
    ruta_salida = os.path.join(carpeta_tmp, f"cap_{int(time.time() * 1000)}.png")
    respaldo_galeria = lambda: seleccionar_imagen_dispositivo(callback_ruta)

    if es_android():
        try:
            from android.permissions import (
                Permission,
                check_permission,
                request_permissions,
            )

            if check_permission(Permission.CAMERA):
                _abrir_camara_android_nativa(
                    ruta_salida, callback_ruta, fallback_galeria_fn=respaldo_galeria
                )
            else:
                def _on_perm_result(permissions, grants):
                    if any(grants):
                        Clock.schedule_once(
                            lambda dt: _abrir_camara_android_nativa(
                                ruta_salida,
                                callback_ruta,
                                fallback_galeria_fn=respaldo_galeria,
                            ),
                            0,
                        )
                    else:
                        Clock.schedule_once(lambda dt: respaldo_galeria(), 0)

                request_permissions([Permission.CAMERA], _on_perm_result)
        except Exception:
            _abrir_camara_android_nativa(
                ruta_salida, callback_ruta, fallback_galeria_fn=respaldo_galeria
            )
        return

    if callable(fallback_kivy_camera_fn):
        fallback_kivy_camera_fn()
        return

    _abrir_camara_pc_kivy(
        ruta_salida, callback_ruta, fallback_galeria_fn=respaldo_galeria
    )


def compartir_o_abrir_archivo(ruta_archivo, titulo="Comprobante VentaFácil"):
    """Comparte el comprobante en Android (WhatsApp/Impresora/PDF) o lo abre en PC."""
    if not ruta_archivo or not os.path.exists(ruta_archivo):
        return

    if es_android():
        try:
            from jnius import autoclass

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            File = autoclass("java.io.File")
            StrictMode = autoclass("android.os.StrictMode")
            VmPolicyBuilder = autoclass("android.os.StrictMode$VmPolicy$Builder")

            StrictMode.setVmPolicy(VmPolicyBuilder().build())

            intent = Intent(Intent.ACTION_SEND)
            intent.setType("text/html")
            uri = Uri.fromFile(File(ruta_archivo))
            intent.putExtra(Intent.EXTRA_STREAM, uri)
            intent.putExtra(Intent.EXTRA_SUBJECT, titulo)

            chooser = Intent.createChooser(intent, titulo)
            PythonActivity.mActivity.startActivity(chooser)
            return
        except Exception:
            pass

    uri = "file:///" + os.path.abspath(ruta_archivo).replace("\\", "/")
    webbrowser.open(uri)
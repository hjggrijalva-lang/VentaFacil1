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


def _copiar_uri_a_archivo(uri, ruta_destino):
    """Copia una imagen content:// de la galería de Android a un archivo local."""
    from jnius import autoclass

    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    resolver = PythonActivity.mActivity.getContentResolver()
    inp = resolver.openInputStream(uri)
    if inp is None:
        return False
    out = open(ruta_destino, "wb")
    buf = bytearray(8192)
    while True:
        n = inp.read(buf)
        if n == -1 or n == 0:
            break
        out.write(buf[:n])
    out.close()
    inp.close()
    return os.path.exists(ruta_destino)


def seleccionar_imagen_dispositivo(callback_ruta, fallback_kivy_fn=None):
    """Abre la galería nativa en Android o el selector de archivos en PC."""
    if es_android():
        try:
            from jnius import autoclass, cast
            from android import activity

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            String = autoclass("java.lang.String")
            request_code = 9411

            def _on_result(req_code, result_code, intent):
                if req_code != request_code:
                    return
                activity.unbind(on_activity_result=_on_result)
                try:
                    if result_code == -1 and intent is not None:
                        uri = intent.getData()
                        if uri is not None:
                            tmp_dir = get_subdir("assets", "tmp_cam")
                            ruta_dest = os.path.join(
                                tmp_dir, f"gal_{int(time.time() * 1000)}.jpg"
                            )
                            if _copiar_uri_a_archivo(uri, ruta_dest):
                                Clock.schedule_once(
                                    lambda dt, r=ruta_dest: callback_ruta(r), 0
                                )
                                return
                except Exception as e:
                    print(f"[mobile_utils] Error leyendo imagen galería: {e}")

            activity.bind(on_activity_result=_on_result)
            intent = Intent(Intent.ACTION_GET_CONTENT)
            intent.setType("image/*")
            titulo_chooser = cast("java/lang/CharSequence", String("Seleccionar imagen"))
            chooser = Intent.createChooser(intent, titulo_chooser)
            PythonActivity.mActivity.startActivityForResult(chooser, request_code)
            return
        except Exception as e:
            print(f"[mobile_utils] Error abriendo galería Android: {e}")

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
        except Exception as e:
            print(f"[mobile_utils] Error selector PC: {e}")

    if callable(fallback_kivy_fn):
        fallback_kivy_fn()


def _abrir_camara_android_nativa(ruta_salida, callback_ruta, fallback_galeria_fn=None):
    """Lanza la cámara nativa de Android con soporte para miniatura y archivo."""
    try:
        from jnius import autoclass
        from android import activity

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        MediaStore = autoclass("android.provider.MediaStore")
        CompressFormat = autoclass("android.graphics.Bitmap$CompressFormat")
        FileOutputStream = autoclass("java.io.FileOutputStream")

        request_code = 9412

        def _on_activity_result(req_code, result_code, intent):
            if req_code != request_code:
                return
            activity.unbind(on_activity_result=_on_activity_result)
            try:
                if result_code == -1:
                    if os.path.exists(ruta_salida) and os.path.getsize(ruta_salida) > 0:
                        Clock.schedule_once(lambda dt: callback_ruta(ruta_salida), 0)
                        return
                    if intent is not None and intent.getExtras() is not None:
                        bmp = intent.getExtras().get("data")
                        if bmp is not None:
                            fos = FileOutputStream(ruta_salida)
                            bmp.compress(CompressFormat.JPEG, 92, fos)
                            fos.close()
                            if os.path.exists(ruta_salida):
                                Clock.schedule_once(
                                    lambda dt: callback_ruta(ruta_salida), 0
                                )
                                return
            except Exception as e:
                print(f"[mobile_utils] Error procesando foto cámara: {e}")

            if callable(fallback_galeria_fn):
                Clock.schedule_once(lambda dt: fallback_galeria_fn(), 0)

        activity.bind(on_activity_result=_on_activity_result)
        intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        PythonActivity.mActivity.startActivityForResult(intent, request_code)
        return
    except Exception as e:
        print(f"[mobile_utils] Error lanzando cámara Android: {e}")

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
            except Exception as e:
                print(f"[mobile_utils] Error capturando cámara PC: {e}")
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
    except Exception as e:
        print(f"[mobile_utils] Error abriendo cámara PC: {e}")
        if callable(fallback_galeria_fn):
            fallback_galeria_fn()


def tomar_foto_camara(callback_ruta, fallback_kivy_camera_fn=None):
    """Toma foto en Android o PC, con respaldo automático a galería si no hay cámara."""
    carpeta_tmp = get_subdir("assets", "tmp_cam")
    ruta_salida = os.path.join(carpeta_tmp, f"cap_{int(time.time() * 1000)}.jpg")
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
        except Exception as e:
            print(f"[mobile_utils] Error permisos cámara Android: {e}")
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
            from jnius import autoclass, cast

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            String = autoclass("java.lang.String")
            Uri = autoclass("android.net.Uri")
            File = autoclass("java.io.File")
            StrictMode = autoclass("android.os.StrictMode")
            VmPolicyBuilder = autoclass("android.os.StrictMode$VmPolicy$Builder")

            StrictMode.setVmPolicy(VmPolicyBuilder().build())

            intent = Intent(Intent.ACTION_SEND)
            intent.setType("text/html")
            uri = Uri.fromFile(File(ruta_archivo))
            intent.putExtra(Intent.EXTRA_STREAM, cast("android/os/Parcelable", uri))
            intent.putExtra(Intent.EXTRA_SUBJECT, String(titulo))
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)

            titulo_chooser = cast("java/lang/CharSequence", String(titulo))
            chooser = Intent.createChooser(intent, titulo_chooser)
            PythonActivity.mActivity.startActivity(chooser)
            return
        except Exception as e:
            print(f"[mobile_utils] Error compartiendo archivo: {e}")

    uri = "file:///" + os.path.abspath(ruta_archivo).replace("\\", "/")
    webbrowser.open(uri)
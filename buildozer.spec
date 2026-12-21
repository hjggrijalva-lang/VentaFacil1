# This .spec config file tells Buildozer an app's requirements for being built.

[app]

# (str) Title of your application
title = VentaFacil

# (str) Package name
package.name = ventafacil

# (str) Package domain (needed for android/ios packaging)
package.domain = org.ventafacil

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (leave empty to include all the files)
source.include_exts = py,png,jpg,jpeg,webp,kv,atlas,ttf,db,json

# (list) Source files to exclude
source.exclude_exts = spec

# (list) List of directory to exclude (evita empaquetar basura o el venv)
source.exclude_dirs = tests, bin, venv, .venv, .buildozer, __pycache__

# (str) Application versioning (method 1)
version = 0.1

# (list) Application requirements
requirements = python3,kivy,kivymd==1.0.2,pillow,openpyxl,et_xmlfile

# (list) Supported orientations
orientation = portrait

# (str) Icon of the application
icon.filename = %(source.dir)s/assets/logo.png

# (str) Presplash of the application
presplash.filename = %(source.dir)s/assets/logo.png

#
# OSX Specific
#
osx.kivy_version = 2.2.0

#
# Android specific
#
fullscreen = 0

# (list) Permissions
android.permissions = CAMERA,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES

# (int) Target Android API
android.api = 36

# (int) Minimum API
android.minapi = 24

# (str) Android NDK version
android.ndk = 29

# (bool) Automatically accept SDK license
android.accept_sdk_license = True

# (str) Android logcat filters to use
android.logcat_filters = *:S python:D

# (list) The Android archs to build for
android.archs = arm64-v8a, armeabi-v7a

# (bool) enables Android auto backup feature
android.allow_backup = True

#
# Python for android (p4a) specific
#
p4a.branch = develop
p4a.commit = 9562d1b4f306d0af1e76991c711114010dea4152

#
# iOS specific
#
ios.kivy_ios_url = https://github.com/kivy/kivy-ios
ios.kivy_ios_branch = master
ios.ios_deploy_url = https://github.com/phonegap/ios-deploy
ios.ios_deploy_branch = 1.12.2
ios.codesign.allowed = false

[buildozer]
log_level = 2
warn_on_root = 1
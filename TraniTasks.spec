# PyInstaller settings: builds a single .exe without the Qt parts the app does not use.
UNUSED = ("opengl32sw", "d3dcompiler", "qt6quick", "qt6qml", "qt6pdf", "qt6network",
          "qt6opengl", "qt6virtualkeyboard", "qtnetwork", "libcrypto", "libssl", "_ssl",
          "plugins/tls", "plugins/networkinformation", "plugins/platforminputcontexts")


def needed(entry):
    name = entry[0].replace("\\", "/").lower()
    if "/translations/" in name:
        return name.endswith(("qtbase_pt_br.qm", "qtbase_es.qm"))
    return not any(part in name for part in UNUSED)


a = Analysis(["main.py"], datas=[("assets/icon.ico", "assets")])
a.binaries = [e for e in a.binaries if needed(e)]
a.datas = [e for e in a.datas if needed(e)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="TraniTasks",
          icon="assets/icon.ico", console=False, upx=False)

from pathlib import Path

root = Path(SPECPATH)
assets = root / "assets"
analysis = Analysis(
    [str(root / "rv_maxplayers_gui.py")],
    pathex=[str(root)],
    datas=[(str(assets / filename), "assets") for filename in ("camper.ico", "camper.png")],
)
archive = PYZ(analysis.pure)
exe = EXE(
    archive, analysis.scripts, analysis.binaries, analysis.datas, [],
    name="RV-MaxPlayers", console=False, upx=False,
    icon=str(assets / "camper.ico"), version=str(assets / "version.txt"),
)

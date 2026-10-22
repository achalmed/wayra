"""tests/test_wayra_sola.py — el kit de transmisiones arranca SOLO, con el anfitrión mínimo de Tiqsi, sin Qillqa ni base
de datos (wayra/sola.py).
"""
import json
import os
import subprocess
import sys

SECRETO = "k" * 40


def _entorno(tmp_path) -> dict:
    return {"HOME": os.environ.get("HOME", "/tmp"), "PATH": os.environ.get("PATH", ""),
            "WAYRA_DIR": str(tmp_path / "wayra"), "JWT_SECRET": SECRETO}


def test_solo_no_carga_nada_de_qillqa(tmp_path):
    codigo = ("import sys, json; import wayra.sola as m; "
              "print(json.dumps({'ajenos': sorted(x for x in sys.modules if x == 'app' or x.startswith('app.')), "
              "'informe': m.app.state.anfitrion.informe()}))")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=tmp_path, env=_entorno(tmp_path), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    datos = json.loads(r.stdout.strip().splitlines()[-1])
    assert datos["ajenos"] == []                                    # nada de Qillqa
    assert datos["informe"] == [{"id": "obs", "nombre": "Kit de transmisiones", "version": "0.1.0"}]


def test_solo_sin_su_carpeta_o_sin_secreto_no_arranca(tmp_path):
    for falta in ("WAYRA_DIR", "JWT_SECRET"):
        entorno = {k: v for k, v in _entorno(tmp_path).items() if k != falta}
        r = subprocess.run([sys.executable, "-c", "import wayra.sola"], cwd=tmp_path, env=entorno, capture_output=True, text=True, timeout=120)
        assert r.returncode != 0 and falta in r.stderr, falta

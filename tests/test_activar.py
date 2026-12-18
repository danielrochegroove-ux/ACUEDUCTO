from types import SimpleNamespace

from acueducto import activar


def test_pasos_completos_y_en_orden():
    pasos = activar.PASOS
    for esperado in [
        "acueducto.ingest.fred",
        "acueducto.ingest.cot",
        "acueducto.ingest.prices",
        "acueducto.panel",
        "acueducto.verificar",
        "acueducto.diagnostico",
        "acueducto.semaforo",
        "acueducto.historia",
        "acueducto.prueba",
        "acueducto.informe",
    ]:
        assert esperado in pasos
    assert pasos.index("acueducto.ingest.cot") < pasos.index("acueducto.panel")
    assert pasos.index("acueducto.panel") < pasos.index("acueducto.diagnostico")
    assert pasos.index("acueducto.diagnostico") < pasos.index("acueducto.semaforo")
    assert pasos.index("acueducto.semaforo") < pasos.index("acueducto.informe")


def test_ejecutar_corre_todos_los_pasos(monkeypatch):
    llamadas = []

    def falso(paso, env):
        llamadas.append(paso)
        return SimpleNamespace(returncode=0, stdout=f"ok {paso}", stderr="")

    monkeypatch.setattr(activar, "correr_paso", falso)
    exito, log = activar.ejecutar()
    assert exito is True
    assert llamadas == activar.PASOS
    assert "[acueducto.ingest.cot] salida=0" in log


def test_ejecutar_se_detiene_si_un_paso_falla(monkeypatch):
    llamadas = []

    def falso(paso, env):
        llamadas.append(paso)
        if len(llamadas) == 2:
            return SimpleNamespace(returncode=1, stdout="fallo de prueba", stderr="")
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(activar, "correr_paso", falso)
    exito, log = activar.ejecutar()
    assert exito is False
    assert llamadas == activar.PASOS[:2]
    assert "salida=1" in log
    assert "[acueducto.ingest.prices]" not in log

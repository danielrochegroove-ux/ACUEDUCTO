import html as htmlmod
import re

import pandas as pd
import pytest

from acueducto import informe


@pytest.fixture(scope="module")
def html_texto():
    return informe.construir_informe()


def _texto_plano(html_texto: str) -> str:
    texto = re.sub(r"<style>.*?</style>", "", html_texto, flags=re.S)
    texto = re.sub(r"<[^>]+>", " ", texto)
    return htmlmod.unescape(texto)


def test_informe_contiene_los_bloques(html_texto):
    for bloque in [
        "El semáforo del viernes",
        "La crónica de hoy",
        "La foto de la tubería",
        "La realidad de cada eslabón",
        "Refuerzo de conceptos",
        "El expediente",
        "El camino lógico",
        "Vista técnica",
    ]:
        assert bloque in html_texto


def test_semaforo_muestra_una_luz(html_texto):
    assert "semaforo-luz" in html_texto
    assert (
        "Las tuberías están sanas" in html_texto
        or "Hay piezas torciéndose" in html_texto
        or "Hay estrés o crisis" in html_texto
    )


def test_informe_dice_el_estado_actual(html_texto):
    diagnostico, _panel, _h, _p, _s = informe.load_informacion()
    estado = str(diagnostico.iloc[-1]["estado_global"])
    assert estado in html_texto


def test_cronica_menciona_el_eslabon_debil(html_texto):
    diagnostico, _panel, _h, _p, _s = informe.load_informacion()
    debil = str(diagnostico.iloc[-1]["eslabon_debil"])
    assert informe.NOMBRE_LARGO[debil] in html_texto


def test_realidad_muestra_cifras_reales(html_texto):
    assert "TOTLL" in html_texto or "Préstamos totales" in html_texto
    assert "Reservas bancarias" in html_texto


def test_expediente_es_honesto(html_texto):
    assert "NO predice" in html_texto
    assert "prueba de fuego" in html_texto.lower() or "expediente" in html_texto.lower()


def test_camino_logico_es_honesto(html_texto):
    assert "El camino lógico" in html_texto
    assert "una garantía" in html_texto
    assert "El paso lo das vos" in html_texto


def test_destino_en_numeros(html_texto):
    assert "El destino en números" in html_texto


def test_formato_de_valores():
    assert informe._formato("CONDUCTOS_dff", 0.52) == "+0.52 puntos"
    assert informe._formato("FUENTE_liquidez", 123456) == "+123 mil millones USD"
    assert informe._formato("BANCOS_corr", 0.5) == "+0.50 de correlación"
    assert informe._formato("MERCADOS_vix", 22.5) == "22.5"


def test_cada_eslabon_explica_su_tendencia(html_texto):
    assert html_texto.count("¿Por qué") == 4
    assert "tubo-flecha" in html_texto


def test_ortografia_sin_faltas_visibles(html_texto):
    texto = _texto_plano(html_texto)
    for palabra in [
        "tuberia", "eslabon", "credito", "prestamos", "anios", "cronica",
        "sincronia", "apreton", "satelite", "despues", "manana",
        "atencion", "estres", "linea", "historico", "minimo",
        "semaforo", "numeros", "logico",
    ]:
        assert palabra not in texto, f"falta de ortografía: {palabra}"


def test_ortografia_tiene_las_tildes(html_texto):
    texto = _texto_plano(html_texto)
    for palabra in ["tubería", "eslabón", "crédito", "crónica", "préstamos", "semáforo", "números"]:
        assert palabra in texto, f"falta la palabra con tilde: {palabra}"


def test_escritura_del_informe(tmp_path, monkeypatch):
    monkeypatch.setattr(informe, "OUTPUTS_DIR", tmp_path)
    texto = informe.construir_informe()
    path = informe.write_informe(texto)
    assert path.exists()
    contenido = path.read_text(encoding="utf-8")
    assert "<!doctype html>" in contenido
    assert "ACUEDUCTO" in contenido


def test_cronica_separa_semana_global_de_eslabon(html_texto):
    diagnostico, *_ = informe.load_informacion()
    ultimo = diagnostico.iloc[-1]
    texto = " ".join(_texto_plano(html_texto).split())
    assert (
        f"semana {int(ultimo['semanas_global_en_estado'])} consecutiva en este estado"
        in texto
    )
    assert f"semana {int(ultimo['semanas_eslabon_debil'])} así" in texto


def test_expediente_mercados_btc_sale_de_historia_condicional(html_texto):
    _diag, _panel, historia, _prueba, _sit = informe.load_informacion()
    fila = historia[
        (historia["sujeto"] == "MERCADOS")
        & (historia["estado"] == "ESTRES")
        & (historia["activo"] == "BTC")
        & (historia["horizonte"] == "60d")
    ].iloc[0]
    texto = " ".join(_texto_plano(html_texto).split())
    esperado = (
        f"Bitcoin cayó en {fila['pct_negativos']:.0%} de "
        f"{int(fila['n_episodios'])} episodios "
        f"(mediana {fila['mediana']:+.1%})"
    )
    assert esperado in texto


def test_informe_usa_percentil_historico_y_explica_el_umbral(html_texto):
    texto = " ".join(_texto_plano(html_texto).split())
    assert "percentil histórico" in texto
    assert "desde 40 se considera zona sana" in texto


def test_eslabon_distingue_percentil_historico_y_percentil_propio(html_texto):
    texto = " ".join(_texto_plano(html_texto).split())
    assert "El eslabón queda en percentil histórico" in texto
    assert "percentil propio" in texto
    assert "Su pieza más débil hoy es" in texto


def test_china_muestra_el_numero_del_credito(html_texto):
    texto = " ".join(_texto_plano(html_texto).split())
    assert "crédito chino, cambio anual:" in texto


def test_vista_tecnica_dice_la_fecha_del_cot(html_texto):
    texto = " ".join(_texto_plano(html_texto).split())
    assert "COT observado:" in texto
    assert "3:30 PM ET" in texto

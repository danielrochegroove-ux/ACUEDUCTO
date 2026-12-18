"""Informe del viernes de ACUEDUCTO (v2).

Una carta, no un tablero. Cinco bloques:
1. LA CRONICA: la historia coherente de la semana, resolviendo las
   aparentes contradicciones (ej: todo SANO pero la Fed aprieta).
2. LA REALIDAD DE CADA ESLABON: cifras reales con su lugar en la historia.
3. REFUERZO DE CONCEPTOS: solo los que tocan esta semana, explicados.
4. EL EXPEDIENTE: la prueba de fuego, con aciertos y fracasos a la vista.
5. TU DECISION DE INVERSOR: que dice la historia de momentos como este.
"""
from __future__ import annotations

import html
import unicodedata
from pathlib import Path

import pandas as pd

from . import diagnostico as dx
from .paths import ROOT

OUTPUTS_DIR = ROOT / "outputs"
PROCESSED_DIR = ROOT / "data" / "processed"

COLOR_ESTADO = {
    "SANO": "#25d366",
    "ATENCION": "#facc15",
    "ESTRES": "#fb923c",
    "CRISIS": "#ef4444",
    "VIENTO_FAVOR": "#25d366",
    "NEUTRO": "#94a3b8",
    "CONTRA": "#fb923c",
}

PASOS_TUBERIA = [
    ("FUENTE", "La Fed", "de dónde nace el dinero"),
    ("CONDUCTOS", "Conductos", "tasas, curva, crédito"),
    ("BANCOS", "Bancos", "prestan o acumulan"),
    ("MERCADOS", "Mercados", "condiciones financieras"),
    ("DESTINO", "Destino", "SPY, QQQ, SMH, BTC, GLD"),
]

NOMBRE_LARGO = {
    "FUENTE": "la fuente (la Fed)",
    "CONDUCTOS": "los conductos de tasas y crédito",
    "BANCOS": "el eslabón bancario",
    "MERCADOS": "los mercados",
}

REFUERZO = {
    "apretar": (
        "Cuando se dice que la Fed «aprieta», lo único que controla directamente "
        "es la tasa a la que los bancos se prestan entre sí de un día para otro. "
        "Pero esa tasa es la semilla de todas las demás: si el banco paga más por "
        "su dinero de hoy, te cobra más a vos mañana (hipoteca, tarjeta, crédito "
        "de empresa). Apretar = subir esa tasa para enfriar todo el crédito a la vez."
    ),
    "curva": (
        "La curva de tasas es la diferencia entre lo que paga el bono a 10 años y "
        "el de 2 años. Los bancos viven de eso: toman prestado corto (2 años) y "
        "prestan largo (10 años, hipotecas). Si el largo paga MENOS que el corto "
        "(curva invertida), el negocio bancario se rompe y dejan de querer prestar. "
        "Por eso la curva es el primer lugar donde aparece un apretón de la Fed."
    ),
    "reservas": (
        "Las reservas son el dinero que los bancos tienen depositado en la Fed: "
        "la materia prima con la que prestan. Hoy hay 2,99 billones de USD. "
        "Cuando las reservas caen fuerte, los bancos prestan menos. Cuando sobran, "
        "el crédito fluye."
    ),
    "totll": (
        "TOTLL es la suma de TODOS los préstamos de TODOS los bancos de EEUU: "
        "hipotecas, tarjetas, crédito corporativo, todo. Es el mejor termómetro "
        "de si el dinero que la Fed inyecta está saliendo de los bancos hacia la "
        "economía real. Si TOTLL se estanca, hay atasco."
    ),
    "sloos": (
        "SLOOS es la encuesta trimestral donde la Fed pregunta a los bancos si "
        "están endureciendo o aflojando sus condiciones de crédito. Es la "
        "radiografía directa de la garganta del sistema, pero sale con retraso "
        "(por eso se usa con 45 días de lag)."
    ),
    "nfci": (
        "El NFCI es un índice de la Fed de Chicago que resume en un solo número "
        "toda la tensión financiera: riesgo, crédito y apalancamiento. Negativo = "
        "condiciones holgadas; positivo = tensión. Hoy en -0,42: condiciones "
        "holgadas, a pesar de todo."
    ),
    "percentil": (
        "El percentil dice en qué posición está el dato de hoy dentro de su propia "
        "historia desde 2010. Percentil 5% significa que hoy está peor que el 95% "
        "de su historia. Así se compara sin inventar umbrales."
    ),
    "pulso_chino": (
        "El pulso de crédito chino es el cambio anual del crédito total de China "
        "como porcentaje de su PIB. Es el aviso más temprano del apetito global: "
        "su colapso en 2021 adelantó el oso global de 2022."
    ),
}


def _sin_tildes(texto: str) -> str:
    return "".join(
        char
        for char in unicodedata.normalize("NFD", texto)
        if unicodedata.category(char) != "Mn"
    )


def _formato(indicador: str, valor: float) -> str:
    if pd.isna(valor):
        return "s/d"
    if indicador in {"FUENTE_liquidez", "FUENTE_tga", "BANCOS_prestamos"}:
        return f"{valor / 1e3:+,.0f} mil millones USD"
    if indicador == "FUENTE_transmision":
        return f"{valor:.1%}"
    if indicador in {"CONDUCTOS_dff", "CONDUCTOS_curva", "CONDUCTOS_spread"}:
        return f"{valor:+.2f} puntos"
    if indicador in {"BANCOS_corr", "BANCOS_dessincronia"}:
        return f"{valor:+.2f} de correlación"
    if indicador == "BANCOS_sloos":
        return f"{valor:+.1f}% neto endureciendo"
    if indicador in {"MERCADOS_nfci", "MERCADOS_nfci_vel"}:
        return f"{valor:+.2f}"
    if indicador == "MERCADOS_vix":
        return f"{valor:.1f}"
    if indicador == "MERCADOS_cot":
        return f"{valor:+,.0f} contratos"
    if indicador == "CHINA_credito":
        return f"{valor:+.1f} pp del PIB"
    if indicador == "CHINA_reservas":
        return f"{valor / 1e3:+,.0f} mil millones USD"
    if indicador == "CHINA_yuan":
        return f"{valor:+.2f}"
    if indicador == "CHINA_inmob":
        return f"{valor:+.1f}% anual"
    if indicador in {"WALCL", "WRESBAL", "TGA"}:
        return f"{valor / 1e6:,.2f} billones USD"
    if indicador == "RRP":
        return f"{valor / 1e6:,.3f} billones USD"
    if indicador == "TOTLL":
        return f"{valor / 1e6:,.2f} billones USD"
    if indicador in {"DFF", "DGS10", "DGS2"}:
        return f"{valor:.2f}%"
    if indicador == "DRTSCILM":
        return f"{valor:+.1f}% neto endureciendo"
    if indicador == "NFCI":
        return f"{valor:+.2f}"
    if indicador == "VIX":
        return f"{valor:.1f}"
    if indicador == "BAA10Y":
        return f"{valor:.2f} pp"
    if indicador == "CN_Yuan":
        return f"{valor:.2f} yuan/USD"
    if indicador == "CN_Reservas":
        return f"{valor / 1e6:,.2f} billones USD"
    if indicador == "CN_CreditoPIB":
        return f"{valor:.1f}% del PIB"
    if indicador == "CN_Inmob":
        return f"{valor:.1f}"
    return f"{valor:,.3g}"


def load_informacion() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    diagnostico = pd.read_parquet(PROCESSED_DIR / "diagnostico.parquet").sort_index()
    panel = pd.read_parquet(PROCESSED_DIR / "weekly_panel.parquet").sort_index()
    historia = pd.read_parquet(PROCESSED_DIR / "historia_condicional.parquet")
    prueba = pd.read_parquet(PROCESSED_DIR / "prueba_fuego.parquet")
    situaciones = pd.read_parquet(PROCESSED_DIR / "situaciones.parquet")
    return diagnostico, panel, historia, prueba, situaciones


def frase_percentil(pct: float) -> str:
    if pd.isna(pct):
        return "sin historia suficiente"
    if pct < 0.10:
        return "en el peor 10% de su historia"
    if pct < 0.25:
        return "en zona de estrés histórico"
    if pct < 0.40:
        return "en zona de atención histórica"
    return "en zona sana de su historia"


def tendencia_global(d: pd.DataFrame) -> str:
    return str(dx.tendencia_global(d).iloc[-1])


def causa_tendencia(d: pd.DataFrame, indicadores: pd.DataFrame, eslabon: str) -> str:
    hechos = dx.explicar_tendencia_eslabon(d, indicadores, eslabon)
    tendencia = hechos["tendencia"]
    salud_hoy = hechos["salud_hoy"]
    salud_antes = hechos["salud_antes"]

    if hechos["ind_hoy"] == hechos["ind_antes"]:
        causa = (
            f"<strong>{html.escape(hechos['peor_hoy'])}</strong>: "
            f"{_formato(hechos['ind_antes'], hechos['valor_antes'])} → "
            f"{_formato(hechos['ind_hoy'], hechos['valor_hoy'])} "
            f"(hace 12 semanas vs hoy)"
        )
        delta_pct = hechos["pct_hoy"] - hechos["pct_antes"]
        if tendencia == "deteriorando" and delta_pct < 0:
            efecto = (
                f"Es la pieza más débil del eslabón y empeoró: el percentil histórico "
                f"del eslabón bajó de {salud_antes:.0%} a {salud_hoy:.0%}."
            )
        elif tendencia == "mejorando" and delta_pct > 0:
            efecto = (
                f"Es la pieza más débil del eslabón y mejoró: el percentil histórico "
                f"del eslabón subió de {salud_antes:.0%} a {salud_hoy:.0%}."
            )
        else:
            efecto = (
                f"El percentil histórico del eslabón pasó de {salud_antes:.0%} "
                f"a {salud_hoy:.0%}."
            )
    else:
        causa = (
            f"Hace 12 semanas la pieza más débil era "
            f"<strong>{html.escape(hechos['peor_antes'])}</strong> "
            f"({_formato(hechos['ind_antes'], hechos['valor_antes'])}; "
            f"percentil propio {hechos['pct_antes']:.0%}); hoy es "
            f"<strong>{html.escape(hechos['peor_hoy'])}</strong> "
            f"({_formato(hechos['ind_hoy'], hechos['valor_hoy'])}; "
            f"percentil propio {hechos['pct_hoy']:.0%})"
        )
        cambio_antes = hechos["pct_antes_hoy"] - hechos["pct_antes"]
        if cambio_antes >= 0.10:
            causa += (
                f". La que mandaba antes subió su percentil propio de "
                f"{hechos['pct_antes']:.0%} a {hechos['pct_antes_hoy']:.0%}"
            )
        elif cambio_antes <= -0.10:
            causa += (
                f". La que mandaba antes bajó su percentil propio de "
                f"{hechos['pct_antes']:.0%} a {hechos['pct_antes_hoy']:.0%}"
            )
        efecto = (
            f"El percentil histórico del eslabón pasó de {salud_antes:.0%} "
            f"a {salud_hoy:.0%}."
        )
    return (
        f"<p class=\"porque\"><strong>¿Por qué {html.escape(tendencia)}?</strong> "
        f"{causa}. {efecto}</p>"
    )


def cronica(d: pd.DataFrame, panel: pd.DataFrame, indicadores: pd.DataFrame) -> str:
    ultimo = d.iloc[-1]
    fecha = d.index[-1].date()
    estado = str(ultimo["estado_global"])
    debil = str(ultimo["eslabon_debil"])
    semanas_global = int(ultimo["semanas_global_en_estado"])
    semanas_debil = int(ultimo["semanas_eslabon_debil"])
    tend = tendencia_global(d)

    parrafos = []

    parrafos.append(
        f"Hoy {fecha}, la tubería se lee <strong>{html.escape(estado)}</strong> "
        f"(semana {semanas_global} consecutiva en este estado). El eslabón más débil "
        f"hoy es {html.escape(NOMBRE_LARGO[debil])} (semana {semanas_debil} así). "
        f"La tendencia general es <strong>{html.escape(tend)}</strong>."
    )

    tension = []
    for eslabon, nombre, _sub in PASOS_TUBERIA[:4]:
        estado_eslabon = str(ultimo[f"{eslabon}_estado"])
        tendencia_eslabon = str(ultimo[f"{eslabon}_tendencia"])
        if tendencia_eslabon == "deteriorando":
            tension.append(
                f"{html.escape(nombre)} ({html.escape(estado_eslabon)} y deteriorando, "
                f"por {html.escape(str(ultimo[f'{eslabon}_peor']))})"
            )
    if tension:
        parrafos.append(
            "Lo que pide atención esta semana: " + "; ".join(tension) + "."
        )

    dff_26 = indicadores["CONDUCTOS_dff"].iloc[-1]
    if estado == "SANO" and dff_26 > 0.1:
        parrafos.append(
            f"Parece contradictorio: todo SANO pero la Fed viene apretando "
            f"(su tasa subió {_formato('CONDUCTOS_dff', dff_26)} en 6 meses). "
            f"La explicación: el apretón es fresco y chico, y el sistema está "
            f"inundado — hay {_formato('WRESBAL', panel['WRESBAL'].iloc[-1])} en "
            f"reservas y los bancos siguen prestando. El apretón se siente primero "
            f"en los conductos (tasas y curva), y por eso CONDUCTOS es el eslabón "
            f"a vigilar: es el primer lugar donde un apretón aparece."
        )

    china_estado = str(ultimo["CHINA_estado"])
    if china_estado == "CONTRA":
        parrafos.append(
            f"China está con viento en contra ({html.escape(str(ultimo['CHINA_peor']))}). "
            f"Esto no cambia el diagnóstico de EEUU — es un aviso lateral: el pulso "
            f"chino es el primer susurro del apetito global."
        )
    elif china_estado == "VIENTO_FAVOR":
        credito_china = _formato("CHINA_credito", indicadores["CHINA_credito"].iloc[-1])
        parrafos.append(
            f"China acompaña con viento a favor (crédito chino, cambio anual: "
            f"{html.escape(credito_china)}; reservas sin presión): sin fricción "
            f"lateral esta semana."
        )

    recientes = d.loc[d.index >= d.index[-1] - pd.Timedelta(weeks=16)]
    peores = []
    for eslabon, nombre, _sub in PASOS_TUBERIA[:4]:
        estados_recientes = recientes[f"{eslabon}_estado"]
        malos = estados_recientes[estados_recientes.isin(["ESTRES", "CRISIS"])]
        if len(malos):
            peores.append((eslabon, nombre, malos.index[-1].date(), str(malos.iloc[-1])))
    if peores:
        peores.sort(key=lambda item: item[2])
        eslabon, nombre, fecha_peor, estado_peor = peores[-1]
        parrafos.append(
            f"Para ubicarte en el mapa: el último episodio en estrés fue "
            f"{html.escape(nombre)} en {fecha_peor} ({html.escape(estado_peor)}), "
            f"justo en la ola que viviste entre octubre y noviembre. Hoy ese "
            f"eslabón está {html.escape(str(ultimo[f'{eslabon}_estado']))}."
        )

    return "".join(f"<p>{parrafo}</p>" for parrafo in parrafos)


def realidad_eslabon(
    d: pd.DataFrame, panel: pd.DataFrame, indicadores: pd.DataFrame, eslabon: str
) -> str:
    ultimo = d.iloc[-1]
    estado = str(ultimo[f"{eslabon}_estado"])
    tendencia = str(ultimo[f"{eslabon}_tendencia"])
    color = COLOR_ESTADO.get(estado, "#94a3b8")
    hechos = []
    if eslabon == "FUENTE":
        liquidez = panel["WALCL"].iloc[-1] - panel["RRP"].iloc[-1] - panel["TGA"].iloc[-1]
        hechos.append(
            f"<strong>Liquidez neta en el sistema</strong>: {_formato('WALCL', liquidez)} "
            f"(cambio en 4 semanas: {_formato('FUENTE_liquidez', indicadores['FUENTE_liquidez'].iloc[-1])})."
        )
        hechos.append(
            f"<strong>Reservas bancarias</strong>: {_formato('WRESBAL', panel['WRESBAL'].iloc[-1])}."
        )
        hechos.append(
            f"<strong>La cuenta del Tesoro (TGA)</strong>: {_formato('TGA', panel['TGA'].iloc[-1])} "
            f"(4 semanas: {_formato('FUENTE_tga', indicadores['FUENTE_tga'].iloc[-1])})."
        )
    elif eslabon == "CONDUCTOS":
        hechos.append(
            f"<strong>Tasa de la Fed hoy</strong>: {_formato('DFF', panel['DFF'].iloc[-1])} "
            f"(cambio en 6 meses: {_formato('CONDUCTOS_dff', indicadores['CONDUCTOS_dff'].iloc[-1])})."
        )
        hechos.append(
            f"<strong>Curva 10 años − 2 años</strong>: {_formato('CONDUCTOS_curva', indicadores['CONDUCTOS_curva'].iloc[-1])}."
        )
        hechos.append(
            f"<strong>Spread de crédito BAA</strong>: {_formato('CONDUCTOS_spread', indicadores['CONDUCTOS_spread'].iloc[-1])}."
        )
    elif eslabon == "BANCOS":
        hechos.append(
            f"<strong>Préstamos totales (TOTLL)</strong>: {_formato('TOTLL', panel['TOTLL'].iloc[-1])} "
            f"(4 semanas: {_formato('BANCOS_prestamos', indicadores['BANCOS_prestamos'].iloc[-1])})."
        )
        hechos.append(
            f"<strong>Sincronía reservas-préstamos</strong>: {_formato('BANCOS_corr', indicadores['BANCOS_corr'].iloc[-1])}."
        )
        hechos.append(
            f"<strong>Bancos endureciendo crédito (SLOOS)</strong>: {_formato('BANCOS_sloos', indicadores['BANCOS_sloos'].iloc[-1])}."
        )
    elif eslabon == "MERCADOS":
        hechos.append(
            f"<strong>Condiciones financieras (NFCI)</strong>: {_formato('MERCADOS_nfci', indicadores['MERCADOS_nfci'].iloc[-1])} "
            f"(8 semanas: {_formato('MERCADOS_nfci_vel', indicadores['MERCADOS_nfci_vel'].iloc[-1])})."
        )
        hechos.append(
            f"<strong>Volatilidad (VIX)</strong>: {_formato('MERCADOS_vix', indicadores['MERCADOS_vix'].iloc[-1])}."
        )
        hechos.append(
            f"<strong>Posicionamiento institucional</strong>: {_formato('MERCADOS_cot', indicadores['MERCADOS_cot'].iloc[-1])} en 4 semanas."
        )
    peor = str(ultimo[f"{eslabon}_peor"])
    salud = float(ultimo[f"{eslabon}_pct"])
    ind_peor = dx.INV_NOMBRES_IND.get(peor)
    pct_propio = float(ultimo[f"{ind_peor}_pct"]) if ind_peor else float("nan")
    pct_propio_txt = f"{pct_propio:.0%}" if pd.notna(pct_propio) else "s/d"
    return (
        f'<div class="eslabon" style="border-color:{color}">'
        f'<div class="eslabon-cab"><span class="eslabon-nombre">{html.escape(eslabon.title())}</span>'
        f'<span class="eslabon-estado" style="color:{color}">{html.escape(estado)}</span>'
        f'<span class="eslabon-tend">tendencia: {html.escape(tendencia)}</span></div>'
        + causa_tendencia(d, indicadores, eslabon) +
        f'<div class="eslabon-hechos">{"".join(f"<p>{hecho}</p>" for hecho in hechos)}</div>'
        f'<div class="eslabon-pie">El eslabón queda en percentil histórico {salud:.0%} — '
        f'{frase_percentil(salud)}. Su pieza más débil hoy es {html.escape(peor)} '
        f'(percentil propio {pct_propio_txt}).</div></div>'
    )


def refuerzo_conceptos(d: pd.DataFrame) -> str:
    ultimo = d.iloc[-1]
    claves = []
    debil = str(ultimo["eslabon_debil"])
    claves.append(str(ultimo[f"{debil}_peor"]).lower())
    for eslabon, _nombre, _sub in PASOS_TUBERIA[:4]:
        if str(ultimo[f"{eslabon}_tendencia"]) == "deteriorando":
            claves.append(str(ultimo[f"{eslabon}_peor"]).lower())
    terminos = set()
    for clave in claves:
        clave = _sin_tildes(clave)
        if "sloos" in clave:
            terminos.add("sloos")
        if "curva" in clave:
            terminos.add("curva")
        if "fed" in clave or "tasa" in clave:
            terminos.add("apretar")
        if "totll" in clave or "prestamo" in clave:
            terminos.add("totll")
        if "reserva" in clave:
            terminos.add("reservas")
        if "nfci" in clave or "financier" in clave:
            terminos.add("nfci")
    if str(ultimo["CHINA_estado"]) != "VIENTO_FAVOR":
        terminos.add("pulso_chino")
    if not terminos:
        terminos = {"percentil"}
    items = "".join(
        f"<details><summary>{html.escape(termino.replace('_', ' ').title())}</summary>"
        f"<p>{html.escape(REFUERZO[termino])}</p></details>"
        for termino in sorted(terminos)
    )
    return (
        '<div class="panel seccion"><h2>Refuerzo de conceptos (los de esta semana)</h2>'
        + items + "</div>"
    )


def fila_de_prueba(prueba: pd.DataFrame, alarma: str, activo: str, horizonte: str):
    sub = prueba[
        (prueba["alarma"] == alarma)
        & (prueba["activo"] == activo)
        & (prueba["horizonte"] == horizonte)
    ]
    if sub.empty:
        return None
    return sub.iloc[0]


def expediente(
    d: pd.DataFrame,
    historia: pd.DataFrame,
    prueba: pd.DataFrame,
    situaciones: pd.DataFrame,
) -> str:
    ultimo = d.iloc[-1]
    filas = []
    atencion = fila_de_prueba(prueba, "ALARMA_ATENCION", "SPY", "60d")
    if atencion is not None:
        filas.append(
            f"<li>En 16 años, cuando el sistema marcó <strong>ATENCIÓN/ESTRÉS/CRISIS</strong>, "
            f"SPY a 12 semanas cayó solo en {atencion['pct_negativos']:.0%} de "
            f"{int(atencion['n_episodios'])} episodios — menos que en semanas sanas "
            f"({atencion['pct_neg_sana']:.0%}). "
            f"<strong>Conclusión honesta: el sistema NO predice caídas del mercado "
            f"ancho, y no pretende hacerlo.</strong></li>"
        )
    mercados_btc = historia[
        (historia["sujeto"] == "MERCADOS")
        & (historia["estado"] == "ESTRES")
        & (historia["activo"] == "BTC")
        & (historia["horizonte"] == "60d")
    ]
    if not mercados_btc.empty:
        fila = mercados_btc.iloc[0]
        filas.append(
            f"<li>Lo que SÍ se repitió: con el eslabón <strong>MERCADOS</strong> en estrés, "
            f"<strong>Bitcoin</strong> cayó en {fila['pct_negativos']:.0%} de "
            f"{int(fila['n_episodios'])} episodios (mediana {fila['mediana']:+.1%}). "
            f"El activo más sensible responde al estrés de las tuberías.</li>"
        )
    estado_actual = str(ultimo["estado_global"])
    tend_actual = tendencia_global(d)
    ficha = situaciones[
        (situaciones["estado_global"] == estado_actual)
        & (situaciones["tendencia_global"] == tend_actual)
        & (situaciones["activo"] == "SPY")
        & (situaciones["horizonte"] == "60d")
    ]
    if not ficha.empty:
        ficha = ficha.iloc[0]
        filas.append(
            f"<li>Situaciones como la de hoy (<strong>{estado_actual} + {tend_actual}</strong>): "
            f"SPY a 12 semanas mediana {ficha['mediana']:+.1%}, negativo en "
            f"{ficha['pct_negativos']:.0%} de {int(ficha['n_episodios'])} episodios.</li>"
        )
    return (
        '<div class="panel seccion"><h2>El expediente (la prueba de fuego)</h2>'
        '<ul class="expediente">' + "".join(filas) + "</ul></div>"
    )


COLOR_LUZ = {"VERDE": "#25d366", "AMARILLA": "#facc15", "ROJA": "#ef4444"}


def bloque_semaforo(d: pd.DataFrame) -> str:
    from . import semaforo

    luz = str(semaforo.luz_de(d).iloc[-1])
    motivo = semaforo.motivo_de(d)
    color = COLOR_LUZ.get(luz, "#94a3b8")
    detalles = []
    if luz == "ROJA":
        frase = "Hay estrés o crisis en el sistema."
        if motivo["rojos"]:
            detalles.append("<li>En estrés: " + "; ".join(motivo["rojos"]) + ".</li>")
        if motivo["amarillos"]:
            detalles.append("<li>Además, en atención: " + "; ".join(motivo["amarillos"]) + ".</li>")
    elif luz == "AMARILLA":
        frase = "Hay piezas torciéndose en el sistema."
        if motivo["amarillos"]:
            detalles.append("<li>En atención: " + "; ".join(motivo["amarillos"]) + ".</li>")
    else:
        frase = "Las tuberías están sanas."
        if motivo["amarillos"]:
            detalles.append(
                "<li>Piezas deteriorándose sin estrés aún: "
                + "; ".join(motivo["amarillos"]) + ".</li>"
            )
    lista = "<ul class=\"luz-detalle\">" + "".join(detalles) + "</ul>" if detalles else ""
    return (
        '<div class="panel seccion"><h2>El semáforo del viernes</h2>'
        f'<div class="semaforo" style="border-color:{color}">'
        f'<div class="semaforo-luz" style="background:{color}"></div>'
        f'<div class="semaforo-texto"><div class="semaforo-frase">{html.escape(frase)}</div>'
        f'{lista}</div></div></div>'
    )


def camino_logico(d: pd.DataFrame, panel: pd.DataFrame) -> str:
    from . import semaforo

    ultimo = d.iloc[-1]
    luz = str(semaforo.luz_de(d).iloc[-1])
    ficha = semaforo.ficha_de_luz(d, panel)
    fila_luz = ficha[ficha["luz"] == luz]
    if fila_luz.empty:
        historico = "la historia no tiene suficientes casos para opinar con números"
    else:
        fila_luz = fila_luz.iloc[0]
        historico = (
            f"con esta luz, históricamente SPY a 12 semanas terminó en mediana "
            f"{fila_luz['mediana_60d']:+.1%}, negativo en {fila_luz['pct_negativos_60d']:.0%} "
            f"de {int(fila_luz['n_episodios'])} episodios (peor caso {fila_luz['peor_60d']:+.1%})"
        )
    vigilancia = []
    for eslabon, nombre, _sub in PASOS_TUBERIA[:4]:
        estado = str(ultimo[f"{eslabon}_estado"])
        tendencia = str(ultimo[f"{eslabon}_tendencia"])
        if estado in {"ATENCION", "ESTRES", "CRISIS"} or tendencia == "deteriorando":
            vigilancia.append(f"{nombre} ({str(ultimo[f'{eslabon}_peor']).lower()})")
    if vigilancia:
        mirar = "Mirar la próxima semana: " + "; ".join(vigilancia) + "."
    else:
        mirar = "Nada urgente que mirar: todas las piezas están estables."
    cambio = semaforo.texto_de_cambio(luz)
    return (
        '<div class="panel seccion"><h2>El camino lógico</h2>'
        f'<p>La luz de hoy es <strong>{html.escape(luz.lower())}</strong>: {html.escape(historico)}.</p>'
        f"<p>{html.escape(mirar)}</p>"
        f"<p>{html.escape(cambio)}</p>"
        '<p class="aviso">La luz describe las tuberías, no el precio: verde no es '
        "una garantía y roja no es una sentencia. El paso lo das vos.</p></div>"
    )


ORDEN_SENSIBILIDAD = ["BTC", "SMH", "QQQ", "GLD", "SPY"]


def retornos_4semanas(precios: pd.DataFrame) -> list[tuple[str, float]]:
    resultados = []
    for activo in ORDEN_SENSIBILIDAD:
        if activo not in precios.columns:
            continue
        serie = precios[activo].dropna()
        if len(serie) < 21:
            continue
        hoy = float(serie.iloc[-1])
        hace = float(serie.iloc[-21])
        resultados.append((activo, hoy / hace - 1))
    return resultados


def destino_en_numeros(precios: pd.DataFrame) -> str:
    resultados = retornos_4semanas(precios)
    if not resultados:
        return ""
    items = " · ".join(
        f"{activo} <span style=\"color:{'#25d366' if retorno >= 0 else '#ef4444'}\">"
        f"{retorno:+.1%}</span>"
        for activo, retorno in resultados
    )
    return (
        '<div class="destino"><span class="label">El destino en números '
        "(últimas 4 semanas, de más a menos sensible):</span><br>" + items + "</div>"
    )


def tuberia(d: pd.DataFrame, precios: pd.DataFrame) -> str:
    ultimo = d.iloc[-1]
    flechas = {"deteriorando": "▲", "mejorando": "▼", "estable": "●"}
    celdas = []
    for eslabon, nombre, subtitulo in PASOS_TUBERIA:
        if eslabon == "DESTINO":
            resultados = retornos_4semanas(precios)
            if resultados:
                peor = min(resultados, key=lambda item: item[1])
                estado = f"{peor[0]} {peor[1]:+.0%}"
                color = "#25d366" if peor[1] >= 0 else "#ef4444"
                flecha = ""
            else:
                estado = "s/d"
                color = "#94a3b8"
                flecha = ""
        else:
            estado = str(ultimo[f"{eslabon}_estado"])
            color = COLOR_ESTADO.get(estado, "#94a3b8")
            tendencia = str(ultimo[f"{eslabon}_tendencia"])
            flecha = (
                f'<span class="tubo-flecha" title="tendencia: {html.escape(tendencia)}">'
                f"{flechas.get(tendencia, '●')}</span>"
            )
        celdas.append(
            f'<div class="tubo-celda"><div class="tubo-nombre">{html.escape(nombre)}</div>'
            f'<div class="tubo-estado" style="color:{color}">{html.escape(estado)} {flecha}</div>'
            f'<div class="tubo-sub">{html.escape(subtitulo)}</div></div>'
        )
    china_estado = str(ultimo["CHINA_estado"])
    china_color = COLOR_ESTADO.get(china_estado, "#94a3b8")
    china = (
        f'<div class="china">CHINA (satélite): '
        f'<span style="color:{china_color};font-weight:800">{html.escape(china_estado)}</span>'
        f" — {html.escape(str(ultimo['CHINA_peor']))}</div>"
    )
    destino = destino_en_numeros(precios)
    return (
        '<div class="panel seccion"><h2>La foto de la tubería</h2>'
        '<div class="tuberia">' + "".join(celdas) + "</div>" + china + destino + "</div>"
    )


def vista_tecnica(d: pd.DataFrame, panel: pd.DataFrame) -> str:
    ultimo = d.iloc[-1]
    fila_panel = panel.iloc[-1]
    observacion = fila_panel.get("observation_date")
    cot_fecha = pd.Timestamp(observacion).date() if pd.notna(observacion) else "s/d"
    lineas = [
        "VISTA TÉCNICA ACUEDUCTO",
        f"Fecha: {d.index[-1].date()}",
        f"COT observado: {cot_fecha} (se publica los viernes 3:30 PM ET)",
        f"Estado global: {ultimo['estado_global']} (percentil histórico {float(ultimo['pct_global']):.0%})",
        f"Eslabón débil: {ultimo['eslabon_debil']}",
    ]
    for eslabon, nombre, _sub in PASOS_TUBERIA[:4]:
        lineas.append(
            f"{nombre}: {ultimo[f'{eslabon}_estado']} "
            f"(percentil histórico {float(ultimo[f'{eslabon}_pct']):.0%}, "
            f"{ultimo[f'{eslabon}_tendencia']}) por: {ultimo[f'{eslabon}_peor']}"
        )
    lineas.append(f"China: {ultimo['CHINA_estado']} por {ultimo['CHINA_peor']}")
    lineas.append("")
    lineas.append("DATOS FUENTE (panel point-in-time)")
    for columna in ["WALCL", "WRESBAL", "TGA", "RRP", "TOTLL", "DRTSCILM", "NFCI", "VIX", "DFF", "DGS10", "DGS2", "BAA10Y"]:
        lineas.append(f"{columna}: {_formato(columna, fila_panel.get(columna))}")
    lineas.append("")
    lineas.append(
        "Método: cada indicador se mide por su percentil dentro de su propia historia; "
        "el peor indicador del eslabón manda y cada eslabón se expresa como percentil "
        "histórico sobre sus últimos 5 años (mínimo 2.5; desde 40 se considera zona sana). "
        "La prueba de fuego (outputs/prueba_de_fuego.md) muestra aciertos y fracasos sin retoques."
    )
    return f"<details><summary>Vista técnica (para auditoría)</summary><pre>{html.escape(chr(10).join(lineas))}</pre></details>"


def construir_informe() -> str:
    from .panel import load_prices

    diagnostico, panel, historia, prueba, situaciones = load_informacion()
    indicadores = dx.build_indicadores(panel)
    precios = load_prices()
    fecha = diagnostico.index[-1].date()
    celdas_realidad = "".join(
        realidad_eslabon(diagnostico, panel, indicadores, eslabon)
        for eslabon, _n, _s in PASOS_TUBERIA[:4]
    )
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ACUEDUCTO — Informe del viernes</title>
<style>
:root {{ color-scheme: dark; --bg:#070b10; --panel:#101820; --line:#253241; --text:#e8eef5; --muted:#94a3b8; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:radial-gradient(circle at top left,#142033 0,#070b10 36rem); color:var(--text);
  font-family:Georgia,"Times New Roman",serif; line-height:1.65; }}
main {{ width:min(820px,calc(100vw - 24px)); margin:0 auto; padding:28px 0 48px; }}
h1 {{ font-size:22px; margin:0 0 2px; font-family:Inter,ui-sans-serif,sans-serif; }}
h2 {{ font-size:18px; margin:0 0 10px; font-family:Inter,ui-sans-serif,sans-serif; }}
.fecha {{ color:var(--muted); font-size:13px; margin-bottom:20px; font-family:Inter,sans-serif; }}
.panel {{ background:color-mix(in srgb,var(--panel) 92%,black); border:1px solid var(--line); border-radius:10px; padding:18px 20px; margin-bottom:14px; }}
.semaforo {{ display:flex; gap:16px; align-items:center; border:2px solid; border-radius:12px;
  padding:18px 20px; margin-bottom:14px; background:var(--panel); }}
.semaforo-luz {{ width:64px; height:64px; border-radius:50%; flex-shrink:0;
  box-shadow:0 0 30px currentColor; }}
.semaforo-texto {{ flex:1; }}
.semaforo-frase {{ font-size:20px; font-weight:850; font-family:Inter,ui-sans-serif,sans-serif; }}
.luz-detalle {{ margin:8px 0 0; padding-left:18px; font-size:14px; font-family:Inter,sans-serif; }}
.luz-detalle li {{ margin-bottom:2px; }}
p {{ margin:0 0 10px; font-size:16px; }}
.tuberia {{ display:grid; grid-template-columns:repeat(5,1fr); gap:8px; }}
.tubo-celda {{ background:#0c1218; border:1px solid var(--line); border-radius:8px; padding:10px; font-family:Inter,sans-serif; }}
.tubo-nombre {{ font-size:13px; font-weight:800; }}
.tubo-estado {{ font-size:15px; font-weight:850; margin:6px 0 2px; }}
.tubo-sub {{ color:var(--muted); font-size:11px; }}
.tubo-flecha {{ font-size:11px; }}
.china {{ margin-top:12px; font-size:14px; font-family:Inter,sans-serif; }}
.eslabon {{ border:2px solid; border-radius:10px; padding:14px 16px; margin-bottom:12px; background:var(--panel); }}
.eslabon-cab {{ display:flex; gap:10px; align-items:baseline; font-family:Inter,sans-serif; }}
.eslabon-nombre {{ font-size:16px; font-weight:850; }}
.eslabon-estado {{ font-size:15px; font-weight:850; }}
.eslabon-tend {{ color:var(--muted); font-size:12px; }}
.porque {{ font-size:14px; margin:6px 0 10px; padding:8px 12px; background:#0c1218;
  border:1px solid var(--line); border-radius:8px; }}
.porque strong {{ font-family:Inter,sans-serif; }}
.eslabon-hechos p {{ font-size:14px; margin:6px 0; }}
.eslabon-pie {{ color:var(--muted); font-size:13px; font-family:Inter,sans-serif; }}
.expediente li {{ margin-bottom:10px; }}
.decision p {{ font-size:16px; }}
.aviso {{ color:var(--muted); font-size:12px; font-family:Inter,sans-serif; }}
details {{ margin-bottom:6px; font-family:Inter,sans-serif; }}
summary {{ cursor:pointer; font-weight:700; }}
details p {{ color:var(--muted); margin:6px 0 0 16px; }}
pre {{ background:#081018; border:1px solid var(--line); border-radius:8px; padding:12px; overflow-x:auto;
  font-family:ui-monospace,Consolas,monospace; font-size:12px; white-space:pre-wrap; }}
</style>
</head>
<body>
<main>
<h1>ACUEDUCTO</h1>
<div class="fecha">Informe del viernes — {fecha}</div>
<p class="aviso">Cómo leer los números: el «percentil histórico» indica la posición de cada eslabón dentro de sus últimos 5 años; desde 40 se considera zona sana.</p>
{html.unescape(bloque_semaforo(diagnostico))}
<div class="panel seccion"><h2>La crónica de hoy</h2>{html.unescape(cronica(diagnostico, panel, indicadores))}</div>
{html.unescape(tuberia(diagnostico, precios))}
<div class="panel seccion"><h2>La realidad de cada eslabón</h2>{html.unescape(celdas_realidad)}</div>
{html.unescape(refuerzo_conceptos(diagnostico))}
{html.unescape(expediente(diagnostico, historia, prueba, situaciones))}
{html.unescape(camino_logico(diagnostico, panel))}
{html.unescape(vista_tecnica(diagnostico, panel))}
</main>
</body>
</html>
"""


def write_informe(html_text: str) -> Path:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUTS_DIR / "informe_viernes.html"
    out_path.write_text(html_text, encoding="utf-8")
    return out_path


def main() -> None:
    informe = construir_informe()
    out_path = write_informe(informe)
    print(f"Informe del viernes -> {out_path}")


if __name__ == "__main__":
    main()

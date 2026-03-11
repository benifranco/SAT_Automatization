import os
import re
import time
import unicodedata
import pandas as pd

from pathlib import Path
from playwright.sync_api import sync_playwright


SAT_URL = "https://portalsat.plataforma.sat.gob.mx/ConsultaRFC/"


def limpiar_texto(valor):
    if valor is None:
        return ""
    valor = str(valor).strip()
    valor = " ".join(valor.split())
    return valor


def normalizar_rfc(valor):
    valor = limpiar_texto(valor).upper()
    valor = valor.replace(" ", "")
    return valor


def quitar_acentos(texto):
    texto = str(texto)
    return "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )


def nombre_columna_normalizado(nombre):
    nombre = limpiar_texto(nombre).lower()
    nombre = quitar_acentos(nombre)
    nombre = re.sub(r"[^a-z0-9]+", "", nombre)
    return nombre


def encontrar_columna_rfc(columnas):
    for col in columnas:
        col_norm = nombre_columna_normalizado(col)
        if col_norm == "rfc":
            return col

    for col in columnas:
        col_norm = nombre_columna_normalizado(col)
        if "rfc" in col_norm:
            return col

    raise ValueError("No encontré una columna llamada RFC en el Excel.")


def partir_en_lotes(lista_registros, tamano=5000):
    for i in range(0, len(lista_registros), tamano):
        yield lista_registros[i:i + tamano]


def construir_archivo_sat_solo_rfc(registros, ruta_salida_txt):
    lineas = []
    for i, rfc in enumerate(registros, start=1):
        rfc = normalizar_rfc(rfc)
        lineas.append(f"{i}|{rfc}")
    Path(ruta_salida_txt).write_text("\n".join(lineas), encoding="utf-8")


def clasificar_resultado_a_bool(resultado):
    r = limpiar_texto(resultado).lower()
    r = quitar_acentos(r)

    if "no se encuentra registrado" in r:
        return False

    if "invalido" in r:
        return False

    if "incorrecta" in r:
        return False

    if "valido" in r and "invalido" not in r:
        return True

    return None


def parsear_respuesta_sat(ruta_txt):
    filas = []

    with open(ruta_txt, "r", encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.rstrip("\n").rstrip("\r")
            if not linea.strip():
                continue

            partes = linea.split("|")

            # Caso típico mínimo esperado para RFC-only:
            # indice|RFC|resultado
            if len(partes) == 3:
                indice = limpiar_texto(partes[0])
                rfc = normalizar_rfc(partes[1])
                resultado = limpiar_texto(partes[2])

            # Si SAT devuelve más columnas, conservamos la segunda como RFC
            # y tomamos la última como resultado.
            elif len(partes) >= 3:
                indice = limpiar_texto(partes[0])
                rfc = normalizar_rfc(partes[1])
                resultado = limpiar_texto(partes[-1])

            else:
                filas.append({
                    "indice": None,
                    "RFC": None,
                    "detalle_sat": linea,
                    "validado": None
                })
                continue

            filas.append({
                "indice": indice,
                "RFC": rfc,
                "detalle_sat": resultado,
                "validado": clasificar_resultado_a_bool(resultado)
            })

    return pd.DataFrame(filas)


def esperar_descarga(downloads, carpeta_descargas, timeout=120):
    inicio = time.time()

    while time.time() - inicio < timeout:
        if downloads:
            download = downloads.pop(0)
            nombre = download.suggested_filename
            ruta_destino = Path(carpeta_descargas) / nombre
            download.save_as(str(ruta_destino))
            return str(ruta_destino)
        time.sleep(1)

    raise TimeoutError("No se detectó ninguna descarga de respuesta del SAT.")


def subir_archivo_y_descargar_respuesta(page, ruta_archivo_txt, carpeta_descargas):
    downloads = []

    def on_download(download):
        downloads.append(download)

    page.on("download", on_download)

    file_inputs = page.locator("input[type='file']")
    total = file_inputs.count()

    if total == 0:
        raise RuntimeError("No encontré un input de archivo en la página. Puede que el portal haya cambiado.")

    input_file = None
    for i in range(total):
        candidato = file_inputs.nth(i)
        try:
            if candidato.is_visible():
                input_file = candidato
                break
        except:
            pass

    if input_file is None:
        input_file = file_inputs.nth(0)

    input_file.set_input_files(ruta_archivo_txt)

    posibles_botones_validar = [
        "text=Validar",
        "button:has-text('Validar')",
        "input[type='submit']"
    ]

    hizo_click = False
    for selector in posibles_botones_validar:
        try:
            page.locator(selector).first.click(timeout=5000)
            hizo_click = True
            break
        except:
            continue

    if not hizo_click:
        raise RuntimeError("No pude localizar el botón 'Validar'. El portal pudo haber cambiado.")

    try:
        return esperar_descarga(downloads, carpeta_descargas, timeout=120)
    except:
        print("\nNo vi la descarga automática.")
        print("Si el portal muestra un botón de descargar/guardar, haz clic manualmente en el navegador.")
        return esperar_descarga(downloads, carpeta_descargas, timeout=120)


def validar_lote_en_sat(ruta_txt_lote, carpeta_descargas):
    os.makedirs(carpeta_descargas, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()

        page.goto(SAT_URL, wait_until="domcontentloaded", timeout=120000)

        print("\nSe abrió el portal del SAT.")
        print("1) Resuelve el captcha manualmente.")
        print("2) Entra hasta la pantalla donde ya ves la carga masiva.")
        input("3) Cuando estés en esa pantalla, presiona ENTER aquí... ")

        ruta_respuesta = subir_archivo_y_descargar_respuesta(
            page=page,
            ruta_archivo_txt=ruta_txt_lote,
            carpeta_descargas=carpeta_descargas
        )

        browser.close()

    return ruta_respuesta


class ValidadorRFCSATExcel:
    def __init__(self, ruta_excel_entrada, carpeta_trabajo="sat_rfc_work"):
        self.ruta_excel_entrada = Path(ruta_excel_entrada)
        self.carpeta_trabajo = Path(carpeta_trabajo)

        self.carpeta_lotes = self.carpeta_trabajo / "lotes_txt"
        self.carpeta_respuestas = self.carpeta_trabajo / "respuestas_sat"
        self.carpeta_resultados = self.carpeta_trabajo / "resultados"

        self.carpeta_lotes.mkdir(parents=True, exist_ok=True)
        self.carpeta_respuestas.mkdir(parents=True, exist_ok=True)
        self.carpeta_resultados.mkdir(parents=True, exist_ok=True)

    def leer_rfcs_desde_excel(self):
        if not self.ruta_excel_entrada.exists():
            raise FileNotFoundError(f"No existe el archivo: {self.ruta_excel_entrada}")

        df = pd.read_excel(self.ruta_excel_entrada)

        if df.empty:
            raise ValueError("El Excel está vacío.")

        col_rfc = encontrar_columna_rfc(df.columns)

        df = df[[col_rfc]].copy()
        df.columns = ["RFC"]

        df["RFC"] = df["RFC"].apply(normalizar_rfc)
        df = df[df["RFC"] != ""].copy()
        df = df.drop_duplicates(subset=["RFC"]).reset_index(drop=True)

        if df.empty:
            raise ValueError("No encontré RFCs válidos no vacíos en el Excel.")

        return df

    def procesar(self):
        df_rfcs = self.leer_rfcs_desde_excel()
        rfcs = df_rfcs["RFC"].tolist()

        resultados_lotes = []

        for num_lote, lote in enumerate(partir_en_lotes(rfcs, 5000), start=1):
            print(f"\n========== LOTE {num_lote} ==========")
            print(f"RFCs en este lote: {len(lote)}")

            ruta_lote_txt = self.carpeta_lotes / f"lote_{num_lote:03d}.txt"
            construir_archivo_sat_solo_rfc(lote, ruta_lote_txt)

            print(f"Archivo SAT generado: {ruta_lote_txt}")

            carpeta_descargas_lote = self.carpeta_respuestas / f"lote_{num_lote:03d}"
            carpeta_descargas_lote.mkdir(parents=True, exist_ok=True)

            ruta_respuesta = validar_lote_en_sat(
                ruta_txt_lote=str(ruta_lote_txt),
                carpeta_descargas=str(carpeta_descargas_lote)
            )

            print(f"Respuesta descargada: {ruta_respuesta}")

            df_respuesta = parsear_respuesta_sat(ruta_respuesta)
            df_respuesta["lote"] = num_lote

            resultados_lotes.append(df_respuesta)

        if not resultados_lotes:
            raise RuntimeError("No hubo resultados para consolidar.")

        df_final = pd.concat(resultados_lotes, ignore_index=True)

        df_final["validado"] = df_final["validado"].map(
            lambda x: True if x is True else False if x is False else None
        )

        salida_excel = self.carpeta_resultados / "resultado_validacion_rfc.xlsx"
        salida_csv = self.carpeta_resultados / "resultado_validacion_rfc.csv"

        columnas_finales = ["RFC", "validado", "detalle_sat", "lote", "indice"]
        columnas_finales = [c for c in columnas_finales if c in df_final.columns]

        df_final = df_final[columnas_finales].copy()

        df_final.to_excel(salida_excel, index=False)
        df_final.to_csv(salida_csv, index=False, encoding="utf-8")

        print("\nProceso terminado.")
        print(f"Excel final: {salida_excel}")
        print(f"CSV final:   {salida_csv}")

        return df_final


if __name__ == "__main__":
    ruta_excel = Path(__file__).resolve().parent / "rfc_ejemplo.xlsx"

    validador = ValidadorRFCSATExcel(
        ruta_excel_entrada=ruta_excel,
        carpeta_trabajo="sat_rfc_work"
    )

    df_resultado = validador.procesar()
    print(df_resultado.head())

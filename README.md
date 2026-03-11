# Validador RFC SAT

Script en Python para consultar si un RFC es valido/no valido usando la pagina oficial del SAT.

Fecha de verificacion del flujo: **11 de marzo de 2026**.

## Lo que hace

- Abre el validador oficial del SAT.
- Espera a que resuelvas manualmente el CAPTCHA.
- Permite 2 modos:
  - RFC unico
  - Lote por CSV
- Devuelve resultados con estatus:
  - `VALIDO`
  - `INVALIDO`
  - `FORMATO_INVALIDO`
  - `DESCONOCIDO`

## Requisitos

- Python 3.10+
- Chromium de Playwright

## Instalacion

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

## Uso

### 1) RFC unico

```powershell
python sat_rfc_validator.py XAXX010101000
```

### 2) Lote por CSV

Archivo de ejemplo incluido: `rfc_ejemplo.csv` (10 RFCs).

```powershell
python sat_rfc_validator.py --csv-in rfc_ejemplo.csv --csv-out resultados_rfc.csv
```

El navegador se abrira una vez. Resuelves CAPTCHA manualmente y el script procesa todo el archivo.

Opciones utiles (para ambos modos):

```powershell
python sat_rfc_validator.py --csv-in rfc_ejemplo.csv --csv-out resultados_rfc.csv --timeout-captcha 420 --timeout-result 45
```

## Formato CSV de entrada

Puede ser cualquiera de estos:

```csv
rfc
FALB990122LW6
XAXX010101000
```

o sin encabezado (primera columna):

```csv
FALB990122LW6
XAXX010101000
```

## Ejemplo de salida

### Salida JSON (RFC unico)

```json
{
  "rfc": "XAXX010101000",
  "estatus": "VALIDO",
  "mensaje": "RFC valido.",
  "fuente": "SAT ValidaRFC",
  "url": "https://agsc.siat.sat.gob.mx/PTSC/ValidaRFC/index.jsf",
  "fecha_consulta": "2026-03-11T18:33:10"
}
```

### Salida CSV (lote)

Se genera `resultados_rfc.csv` con columnas:

- `linea_csv`
- `rfc`
- `estatus`
- `mensaje`
- `fecha_consulta`

## Fuentes oficiales SAT usadas para el flujo

- Pagina del tramite:
  https://wwwmat.sat.gob.mx/aplicacion/operacion/79615/valida-en-linea-rfc%C2%B4s-uno-a-uno-o-de-manera-masiva-hasta-5-mil-registros
- URL tecnica del validador (embebida en iframe):
  https://agsc.siat.sat.gob.mx/PTSC/ValidaRFC/index.jsf
- Guia oficial del SAT para validacion de RFC (PDF):
  https://www.sat.gob.mx/cs/Satellite?blobcol=urldata&blobheader=application%2Fpdf&blobheadername1=Expires&blobheadername2=content-disposition&blobheadername3=Sat-Content-Digest&blobheadername4=Content-Type&blobheadervalue1=0&blobheadervalue2=attachment%3B+filename%3DGuia_para_la_validacion_de_autenticidad_del_RFC.pdf&blobheadervalue3=sha-512%3D6i1Kx86rL4v0VvQ9N5pWDUP3bdpa1E5vN0OO6y8f3K5z1Me5kBqYHnA7z2pTH6oA1kVYdK8u3tey6vQ1jDkzQw%253D%253D&blobheadervalue4=application%2Fpdf&blobkey=id&blobtable=MungoBlobs&blobwhere=1579314878680&ssbinary=true

## Limitacion importante

SAT exige CAPTCHA en esta consulta. Por eso el flujo no puede ser totalmente automatico sin intervencion humana.

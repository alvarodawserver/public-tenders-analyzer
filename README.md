# Licitaciones de desarrollo web, software e IA del 24-11-2026

Reto práctico: sacar todas las licitaciones publicadas en España el **24 de noviembre de 2026** relacionadas con
desarrollo web, software e inteligencia artificial, con un importe **inferior a 70.000 €**, y de cada una extraer de
sus pliegos (PCAP/PPT) cuatro bloques: **qué piden**, **cuánto pagan**, **baremo** y **cierre**.

**Resultado:** 12 licitaciones seleccionadas y 3 dudosas (para revisión humana), en
[`data/out/resultado.pdf`](data/out/resultado.pdf) y [`data/out/resultado.csv`](data/out/resultado.csv). Cada dato
lleva debajo el documento, el apartado y la página de donde sale.

## Cómo está hecho

Todo es Python y funciona con ficheros locales. El flujo, paso a paso:

| Paso | Script | Qué hace |
|---|---|---|
| 1 | `src/parse_feed.py` | Lee los dos ZIP oficiales (XML en formato ATOM) y se queda con las licitaciones publicadas por primera vez el 24-11. Resultado: 575 licitaciones de cualquier tema. |
| 2 | `src/filter.py` | Filtra por CPV informático (72 y 48), palabras clave en castellano y catalán, e importe sin IVA < 70.000 €. Cada candidata se decide a mano en `data/out/revision_manual.csv`, con su motivo. |
| 3 | `src/check_exclusions.py` | Barrido de falsos negativos sobre lo descartado, con palabras más genéricas, para revisar a mano. |
| 4 | `src/list_documents.py` | Prepara la lista de pliegos a descargar de las licitaciones seleccionadas. |
| 5 | `src/extract_text.py` | Extrae el texto de cada PDF con `pypdf`, con la página marcada, para poder citar cada dato. |
| 6 | `src/build_result.py` | Junta las fichas en un CSV y en un PDF, ordenado por fecha de cierre. |

Entre los pasos 5 y 6, las fichas JSON de `data/out/bloques/` (una por licitación, con los cuatro bloques y la fuente
de cada dato) las rellenó **Claude leyendo los textos extraídos**, y no un script. Las comprobé después contra los
pliegos y la web.

### Qué decisiones se tomaron

- **Fecha de publicación:** la del primer anuncio de licitación en el perfil del contratante. El campo `updated`
  del feed no sirve: es la fecha del último anuncio.
- **Importe:** presupuesto base de licitación **sin IVA** < 70.000 €. Se guardan también el importe con IVA y el valor
  estimado. Si falta el importe con IVA, nunca se calcula: se toma del pliego o de la web.
- **Alcance:** las licencias y suscripciones de software entran, con una subcategoría aparte. El hardware y las
  telecomunicaciones quedan fuera. Los contratos mixtos y la ciberseguridad van a dudosas.
- **Lotes:** la lista principal se decide por el importe total de la licitación. Si el total supera 70.000 € pero
  un lote informático no, va a dudosas.
- **Regla de oro:** si un dato no está en el pliego, se escribe "No encontrado en el pliego". Nunca se inventa.

## Datos y robots.txt

Origen de los datos: **Ministerio de Hacienda**, datos abiertos de la Plataforma de Contratación del Sector Público
(ZIP de noviembre de 2026). Los enlaces exactos están en [`NOTES.md`](NOTES.md).

La Plataforma y varias plataformas autonómicas prohíben en su `robots.txt` el acceso automático. Por eso **todas las
descargas, los ZIP y los pliegos, se hicieron a mano desde el navegador**, y los scripts solo procesan ficheros que
ya están en `data/raw/`, que no se sube al repositorio.

## Cómo ejecutarlo

Requisitos: Python 3 (probado con 3.15) y, para generar el PDF, Microsoft Edge (si no está, `--no-pdf` genera solo el
CSV y el HTML).

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 1. Dejar los ZIP del feed en data/raw/ (descarga manual, ver NOTES.md)
& .\.venv\Scripts\python.exe src\parse_feed.py          # --date 2026-11-24 por defecto
& .\.venv\Scripts\python.exe src\filter.py
& .\.venv\Scripts\python.exe src\extract_text.py         # tras dejar los PDF en data\raw\docs\<expediente>\
& .\.venv\Scripts\python.exe src\build_result.py         # CSV + HTML + PDF
```

## Verificación

Comprobé a mano **más de veinte licitaciones** contra la web de la plataforma y los PDF, y esa revisión encontró
errores reales: el IVA no siempre es el 21 %, el identificador del feed parece un enlace pero no lo es, el feed de
Galicia envía el importe con IVA en el campo del importe sin IVA, y el primer filtro no leía los lotes. Todo está en
las tablas "Verificado a mano" y "Errores encontrados" de [`NOTES.md`](NOTES.md). También contrasté el resultado con
el buscador oficial de la Plataforma.

## Limitaciones

- Solo cuenta lo publicado ese día. Los contratos menores no están incluidos, porque no suelen tener pliegos.
- Por debajo de 70.000 € no hay ningún desarrollo a medida ese día: 10 de las 12 son licencias o software por
  suscripción, una es de IA y una de web.
- El feed de las plataformas autonómicas no trae el importe con IVA ni siempre el enlace al PCAP.
- Algunas fórmulas de precio están en imágenes dentro del PDF y no se pueden extraer con `pypdf`. Esas las leí a mano.

## Uso de IA

Este proyecto se ha hecho con **Claude Code** dentro de VS Code, con un `CLAUDE.md` con las reglas: fuentes
oficiales, no inventar datos y comprobar cada paso contra la fuente. [`NOTES.md`](NOTES.md) recoge qué se hizo y
[`EXPLICACIONES.md`](EXPLICACIONES.md) cómo funciona cada script.

## Autor

**Álvaro Vidal**: [GitHub](https://github.com/alvarodawserver) ·
[LinkedIn](https://www.linkedin.com/in/%C3%A1lvaro-vidal-ca%C3%B1as-117163302/)

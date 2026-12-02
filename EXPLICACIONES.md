# Explicaciones para entender el proyecto y contarlo en el vídeo

Notas de apoyo, paso a paso. NOTES.md registra *qué* se hizo (fuentes, errores, verificaciones); este fichero
explica *cómo funciona* y *por qué*, con ejemplos sencillos.

---

## Paso 1 — Conceptos básicos

- **robots.txt**: fichero de texto en la raíz de una web con normas para *robots* (programas que descargan
  páginas solos). La Plataforma de Contratación pone `Disallow: /` = ningún robot puede descargar nada. Una persona
  con su navegador no es un robot, así que **descargamos a mano** y nuestro código solo procesa ficheros locales.
- **Feed ATOM ("sindicación")**: formato XML para publicar novedades, como un RSS. Cada novedad es un `<entry>`.
  Aquí **cada entry es una versión de una licitación**: si se corrige, aparece otra entry con el mismo `<id>`.
  Cada fichero tiene máx. 500 entradas y enlaza al siguiente con `link rel="next"`; el ZIP mensual los trae todos.
- **CODICE**: el vocabulario XML de la contratación pública española. `cbc:` = dato simple (un texto, un número),
  `cac:` = bloque que contiene otros datos. Ej.: `cbc:ContractFolderID` = número de expediente.
- **Dos feeds**: la Plataforma estatal (PLACSP) y el de "agregación" (plataformas autonómicas: Cataluña, Euskadi,
  Andalucía…). El reto dice "en España", así que usamos los dos.
- **`updated` no es la fecha de publicación**: es la fecha del *último* anuncio. La fecha de publicación es la del
  **primer anuncio de licitación (`DOC_CN`) en el perfil del contratante**, porque el anuncio se republica cada
  vez que se corrige.

---

## Paso 2 — Qué hace `src/parse_feed.py`

### La idea general

Un XML es un árbol de etiquetas metidas unas dentro de otras, como carpetas dentro de carpetas:

```xml
<entry>
  <id>https://.../20693245</id>
  <cac-place-ext:ContractFolderStatus>
    <cbc:ContractFolderID>2026073_ASEs</cbc:ContractFolderID>
    <cac:ProcurementProject>
      <cbc:Name>Mapa estratégico del ruido...</cbc:Name>
      <cac:BudgetAmount>
        <cbc:TaxExclusiveAmount>62119.9</cbc:TaxExclusiveAmount>
      </cac:BudgetAmount>
    </cac:ProcurementProject>
  </cac-place-ext:ContractFolderStatus>
</entry>
```

El script hace tres cosas: **abrir** ese árbol, **navegar** hasta cada dato con una "ruta" (como
`C:\carpeta\subcarpeta\fichero`) y **guardar** los datos en una tabla (CSV).

### Lo que hay antes de las funciones

**Los `import`** traen herramientas que ya vienen con Python (no hay que instalar nada):
- `zipfile`: abre un ZIP y lee sus ficheros sin descomprimirlo en disco.
- `xml.etree.ElementTree` (abreviado `ET`): convierte el texto XML en un árbol que se puede recorrer.
- `csv`: escribe tablas en formato CSV, que Excel abre directamente.
- `argparse`: lee opciones de la línea de comandos, como `--date 2026-11-25`.
- `pathlib.Path`: maneja rutas de ficheros sin líos de `\` o `/` en Windows.

**`SOURCES`** es un diccionario (una lista de pares *nombre → valor*): asocia una etiqueta (`"placsp"`,
`"agregadas"`) con su ZIP.

**`NS` (namespaces)**: en el XML, `cbc:` es solo un apodo corto. El nombre real es una cadena larga
(`urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2`) declarada al principio del fichero.
ElementTree trabaja con los nombres reales, así que `NS` le dice "cuando escriba `cbc:`, me refiero a esta cadena
larga". En el código usamos apodos más cortos (`cbcx` en vez de `cbc-place-ext`) y funciona igual, porque lo que
cuenta es la cadena larga.

**`COLUMNS`** es la lista de columnas del CSV, en orden.

### `txt(node, path)` — "dame el texto que hay en esta ruta"

```python
txt(cfs, "cac:ProcurementProject/cbc:Name")   # → "Mapa estratégico del ruido..."
txt(cfs, "cac:ProcurementProject/cac:BudgetAmount/cbc:TotalAmount")  # → "" si no existe
```

Busca la etiqueta en esa ruta (empezando en el nodo que le pases) y devuelve su texto sin espacios sobrantes.
**Si la etiqueta no existe, devuelve `""` en vez de dar error.** Es importante: en agregadas `TotalAmount` no viene
nunca, y sin esto el script se pararía en la primera licitación.

### `first_cn_date(cfs)` — la regla de la fecha de publicación

Es lo que descubrimos en el paso 1, convertido en código. Una licitación tiene varios bloques `ValidNoticeInfo`
(uno por cada anuncio publicado):

```
DOC_CN | Perfil del contratante | 2026-10-25   ← primera publicación
DOC_CN | Perfil del contratante | 2026-11-02   ← republicada por una corrección
DOC_CN | DOUE                   | 2026-10-26
DOC_CAN_ADJ | ...                              ← adjudicación: se ignora
```

La función:
1. Descarta todo lo que no sea `DOC_CN` (anuncio de licitación).
2. Separa las fechas en dos listas: las del "Perfil del contratante" y las de otros medios.
3. Devuelve la **más pequeña** (`min`) de la lista del perfil; si está vacía, la de otros medios.

En el ejemplo devolvería `2026-10-25`, así que esa licitación **no** entra en la lista del 24-11.

Truco: las fechas en formato `AAAA-MM-DD` se pueden comparar como texto (`"2026-10-25" < "2026-11-02"` es verdad
también alfabéticamente), por eso `min` funciona sin convertirlas a fechas.

### `to_row(source, entry, cfs, pub_date)` — "aplana" una licitación en una fila

Coge el árbol de una licitación y devuelve un diccionario con una clave por columna:

```python
{"expediente": "2026073_ASEs", "organo": "Junta de Gobierno...", "importe_sin_iva": "62119.9", ...}
```

Cada línea es una llamada a `txt` con la ruta que apuntamos en NOTES.md. Dos detalles:
- **`cpv`**: una licitación puede tener varios CPV, así que se buscan todos (`findall`) y se unen con `;`
  → `"71313100;71222100;90742000"`.
- **`objeto`**: `txt(...) or txt(entry, "a:title")` significa "usa `cbc:Name`, y si está vacío, usa el título
  del entry". Un plan B.
- **Los importes se guardan como texto, tal cual vienen**. Convertirlos a número es trabajo del filtro (paso 3);
  así ninguna conversión puede alterar el dato original.

### `parse_zip(source, zip_path, date)` — recorre un ZIP entero

Es el corazón del script:

```
para cada fichero .atom dentro del ZIP:
    convertirlo en árbol (ET.fromstring)
    apuntar todos los <deleted-entry> (licitaciones dadas de baja)
    para cada <entry>:
        calcular su fecha de publicación (first_cn_date)
        si no es el 24-11 → saltarla (continue)
        convertirla en fila (to_row)
        si ya tenía esa licitación guardada, quedarse con la de "updated" más reciente
```

Lo de "quedarse con la más reciente" usa un diccionario `rows` cuya clave es el `id_feed` (el `<id>` del entry). Como un diccionario no
admite claves repetidas, cada licitación ocupa un solo hueco; cuando llega otra versión, se compara el `updated`
y solo se sustituye si es más nueva:

```python
old = rows.get(row["id_feed"])                       # ¿ya la tenía?
if old is None or row["updated"] > old["updated"]:   # no la tenía, o esta es más nueva
    rows[row["id_feed"]] = row                       # guardar / sustituir
```

Así, de todas las versiones que hay en el ZIP, salen exactamente 414 + 161 licitaciones sin duplicados. Con los
`deleted-entry` se hace lo mismo (se guarda la baja más reciente de cada una).

### `main()` — el director de orquesta

1. **`argparse`** lee `--date`; si no lo pones, usa `2026-11-24`.
2. Para cada ZIP de `SOURCES`: comprueba que existe (si falta, para con un mensaje claro) y llama a `parse_zip`.
3. **Marca las bajas**: si una licitación tiene un `deleted-entry` *posterior* a su última versión, rellena
   `baja_feed` con, por ejemplo, `"ANULADA 2026-11-27T..."`. Hoy han salido 0, pero el script está preparado.
4. Ordena las filas por órgano y expediente, para que el CSV sea fácil de revisar.
5. **`csv.DictWriter`** escribe el CSV: primero la cabecera con los nombres de columna (`writeheader`) y luego una
   línea por diccionario (`writerows`). Se guarda en `utf-8-sig` para que Excel muestre bien tildes y eñes.

### `if __name__ == "__main__": main()`

Significa "ejecuta `main()` solo si lanzas este fichero directamente". Si otro script lo importa (por ejemplo,
para reutilizar `first_cn_date` en el paso 3), no se ejecuta todo. Es una convención estándar de Python.

### Ojo: el identificador del feed no es un enlace

El `<id>` de cada entry **parece una URL** (`https://contrataciondelestado.es/sindicacion/
licitacionesPerfilContratante/21009835`) pero es solo un **identificador único**, como el DNI de la licitación
(§3.1.1 de la especificación). Si lo abres en el navegador, la PLACSP te manda a la portada, porque esa página no
existe. El enlace real a la licitación es la columna **`enlace`** (`entry/link/@href`).

Nos pasó al verificar el paso 2: en el CSV el identificador estaba en la columna B (`entry_id`) y el enlace bueno
escondido en la S, así que parecía que los enlaces estaban rotos. Arreglo: `enlace` pasó a la columna C, justo
después del expediente, y el identificador se renombró a `id_feed` y se movió al final, con los datos técnicos.
Lección: un CSV que otra persona va a revisar tiene que poner lo útil a la vista y apartar lo que puede confundir.

### ¿Por qué en VS Code se ven líneas sueltas como `278871.83,`?

En 21 licitaciones el **objeto tiene saltos de línea dentro del texto** (así lo escribió el órgano de
contratación). El formato CSV lo resuelve poniendo ese campo entre comillas, y Python y Excel lo leen como una sola
fila (575 en total). VS Code muestra el fichero en bruto, así que esas filas aparecen partidas en varias líneas.
No es un error, y no se "limpia" el texto para no alterar el dato original.

### Resultado

```
placsp: 414 tenders first published on 2026-11-24 (0 later withdrawn from the feed)
agregadas: 161 tenders first published on 2026-11-24 (0 later withdrawn from the feed)
total: 575 rows -> data\out\all_2026-11-24.csv
```

### Frase resumen para el vídeo

> "El script abre los dos ZIP oficiales sin descomprimirlos, recorre cada licitación del XML con las rutas de la
> especificación, calcula su fecha de publicación como el primer anuncio de licitación en el perfil del
> contratante, se queda solo con las del 24 de noviembre y, si una licitación aparece varias veces, guarda la
> versión más reciente. El resultado es un CSV con 575 licitaciones."

---

## Paso 3 — Qué hace `src/filter.py`

### Qué es un CPV

El **CPV** (*Common Procurement Vocabulary*) es un catálogo europeo de códigos de 8 cifras que clasifica *qué se
compra*. Es jerárquico, como un árbol: cada cifra concreta un poco más.

```
72000000  Servicios de TI: consultoría, desarrollo de software, Internet y apoyo
└─ 72200000  Servicios de programación de software y de consultoría
   └─ 72210000  Servicios de programación de paquetes de software
      └─ 72212000  Servicios de programación de software de aplicación
```

Por eso basta con mirar el **principio** del código: todo lo que empieza por `72` es un servicio informático, y
lo que empieza por `48`, software.

**Por qué el CPV no basta solo:** lo elige el órgano de contratación, y a veces se equivoca. En nuestros datos,
"evaluación del proyecto de un barco" venía con el CPV de *ordenadores*, y una "plataforma de clubs de lectura
virtuales" (software) venía con un CPV de *hardware*. Por eso se combinan **CPV + palabras clave + revisión a mano**.

### Las dos etapas

1. **Señales automáticas** (las calcula el script):
   - `cpv_it`: los CPV que empiezan por `72` o `48`.
   - `cpv_relacionado`: CPV vecinos (ordenadores, mantenimiento de equipos, telecomunicaciones). No bastan por sí
     solos; solo mandan la licitación a revisión.
   - `palabras_clave`: expresiones concretas encontradas en el objeto.
   - `estado_importe`: `ok` (entre 0 y 70.000 € sin IVA), `supera_70k` o `no_informado` (0 o vacío).
2. **Revisión manual**: cada candidata con importe `ok` o `no_informado` tiene una decisión escrita a mano en
   `data/out/revision_manual.csv` (incluir / dudoso / excluir, con subcategoría y motivo). El script la lee y
   reparte las licitaciones entre `selected.csv`, `borderline.csv` y `excluded.csv`. Si falta alguna decisión, la
   lista como **pendiente**: nada entra ni sale sin que una persona lo haya decidido.

¿Por qué no hacerlo todo automático? Porque eran solo 32 candidatas y el criterio tiene zonas grises (licencias,
contratos mixtos). Una decisión escrita con su motivo se puede revisar y defender; una regla automática que acierta
"casi siempre", no.

### Expresiones regulares (`KEYWORDS`)

Una **expresión regular** es un patrón para buscar texto. Algunos ejemplos del script:
- `aplicaci[oó]n` → los corchetes significan "una de estas letras": encuentra "aplicación" y "aplicacion".
- `(p[aá]gina|portal|sitio|lloc)s? web` → la barra `|` significa "o", y `s?` significa "con s o sin ella":
  encuentra "página web", "portales web", "lloc web"…
- `\bweb\b` → `\b` es un "borde de palabra": encuentra "web" suelta, pero no "webinar".
- `re.IGNORECASE` → no distingue mayúsculas de minúsculas.
- **"IA" va aparte y solo en mayúsculas** (`KEYWORD_IA`). Si no, encontraría las letras "ia" dentro de palabras
  como "Andalucía" o "materia".

Se descartaron palabras sueltas genéricas ("programa", "desarrollo", "plataforma", "licencia", "digital"): en la
exploración aparecían en obras, maratones, alimentos y plataformas elevadoras.

### Las funciones

- **`parse_amount(text)`** convierte el importe de texto a número (`"62119.9"` → `62119.9`). Si está vacío o no es
  un número, devuelve `None` en vez de dar error.
- **`signals(row)`** calcula las tres señales automáticas de una licitación.
- **`amount_status(row, review)`** clasifica el importe y añade **avisos** para el lector:
  - "importe con IVA >= 70.000 (entra por el criterio sin IVA)".
  - "importe con IVA no disponible en el feed" (siempre ocurre en agregadas).
  - "con IVA general (21 %) podría superar 70.000": aviso preventivo cuando falta el importe con IVA y
    sin IVA × 1,21 ≥ 70.000. **El 1,21 solo decide si se avisa; nunca se guarda como dato**, porque el IVA real
    puede ser otro (en Málaga era un 12,9 %).
  - Si el importe con IVA se leyó a mano en la web (`importe_con_iva_web` en la revisión), lo copia y lo etiqueta
    como "tomado de la web".
- **`load_review()`** lee `revision_manual.csv` y lo guarda en un diccionario cuya clave es el `id_feed`. Se usa el
  `id_feed` y no el expediente porque dos órganos distintos pueden tener el mismo número de expediente (p. ej. "1/2026").
- **`write_csv(path, rows, columns)`** escribe un CSV. `extrasaction="ignore"` significa "si la fila trae columnas
  de más, ignóralas".
- **`main()`** lo une todo: lee `all_<fecha>.csv`, calcula señales, aparta las que superan 70.000 €, aplica las
  decisiones manuales y escribe los cuatro ficheros de salida. Una regla de seguridad: si una licitación con importe
  **no informado** se marca como "incluir", el script la rebaja a "dudoso", porque no se puede afirmar que cuesta
  menos de 70.000 € si el dato no está.

### Lo que salió y lo que aprendimos

```
tenders read: 575; with some IT signal: 59
selected: 12 | borderline: 4 | excluded: 43 | pending manual review: 0
```

- Por debajo de 70.000 € **no hay ningún desarrollo a medida**: todos los contratos de desarrollo o mantenimiento
  evolutivo de ese día superan el límite. Quedan 10 de licencias/SaaS, 1 de IA (Reus: clasificación automática de
  documentos + chatbot) y 1 de web (ICUB: oficina técnica de proyectos web).
- **Dos errores encontrados al verificar:**
  1. Reus pedía un "xatbot" (chatbot en catalán) y la lista de palabras clave no lo tenía. Se añadió.
  2. El ICUB cuesta 57.953,80 € sin IVA pero **70.124,10 € con IVA**, y el filtro no avisaba porque el feed de
     agregadas no trae ese dato. Se añadió el aviso preventivo y la columna `importe_con_iva_web`.

### Frase resumen para el vídeo

> "Para filtrar combiné tres cosas: los códigos CPV de informática, palabras clave concretas en castellano y
> catalán, y una revisión manual de cada candidata con su motivo por escrito. El importe se filtra sin IVA por
> debajo de 70.000 €, y los casos frontera llevan un aviso. De 575 licitaciones salieron 59 con alguna señal
> informática y 12 seleccionadas: casi todas licencias o SaaS, una de IA y una de web."

---

## Paso 3b — Comprobar que las excluidas están bien excluidas

Un filtro se puede equivocar de dos maneras:
- **Falso positivo**: deja entrar algo que no es del tema (por ejemplo, una megafonía con un CPV que empieza por 48).
  Se ve fácil, porque está en la lista y se revisa a mano.
- **Falso negativo**: deja fuera algo que sí es del tema. Es más peligroso, porque **no aparece en ningún sitio**: las
  licitaciones sin ninguna señal informática ni siquiera llegan a `excluded.csv`.

Por eso este paso revisa las 43 excluidas visibles y también las ~500 "invisibles".

### 1. Los lotes: un fallo real

Un **lote** es un trozo de una licitación que se adjudica por separado. Ejemplo: un ayuntamiento licita
"territorio inteligente" en 5 lotes (tráfico, cámaras, redes, farolas y una plataforma de software). Una empresa
puede presentarse solo a uno. Cada lote tiene **su propio importe y sus propios CPV** (especificación, §4.11).

`parse_feed.py` no leía los lotes, y eso tenía dos consecuencias:
- Si los CPV de software solo estaban dentro de un lote, el filtro no los veía. Le pasó a `P4103400J-2026/000463-PCA`.
- No sabíamos si había algún lote por debajo de 70.000 €.

**Arreglo:** la función nueva `lot_info()` añade tres columnas: `num_lotes`, `importes_lotes` y `cpv_lotes`. Hay
100 licitaciones con lotes de 575. En `filter.py`, `signals()` mira también los CPV de los lotes, y
`amount_status()` tiene el estado nuevo `lote_bajo_70k`.

**Regla decidida:** el reto pide *licitaciones*, y un lote es solo una parte. La lista principal se decide por el
**importe total**. Si el total pasa de 70.000 € pero algún **lote informático** no llega, va a **dudosas** (es una
oportunidad de trabajo, pero no es la respuesta al reto). En `P4103400J`, el lote barato (68.471 €) era hardware de
red y el de software costaba 96.038 €, así que se excluyó.

> Curiosidad: la propia especificación tiene las etiquetas cambiadas en los importes de lote (pág. 61 dice que
> `TaxExclusiveAmount` es "con impuestos"), pero su ejemplo (pág. 62) demuestra lo contrario.

### 2. El barrido de falsos negativos: `src/check_exclusions.py`

Es como pescar con dos redes:
- **El filtro** es una red de malla fina: solo atrapa señales claras (CPV 72/48 y palabras concretas).
- **El barrido** es una red de malla gorda que se echa solo sobre lo que el filtro dejó pasar. Usa a propósito las
  palabras genéricas que el filtro descarta por ruidosas ("sistema", "programa", "datos", "licencia"…) y más
  familias de CPV.

No decide nada: escribe `revision_exclusiones.csv` para leerlo a mano, y elige 10 licitaciones **al azar con una
semilla fija** (siempre las mismas, para que cualquiera pueda repetir la comprobación) para verlas en la web.

**Resultado:** de 250 no candidatas (por debajo de 70.000 € o sin importe), la red gorda atrapó 83, y todas eran
ruido:
- "programa" → programas europeos (Interreg, Erasmus) y un programa de senderismo.
- "dominio" → "dominio público" (concesiones de bares), no dominios web.
- "red" → red de alcantarillado y Red de Espacios Naturales.

Ningún falso negativo. Solo hubo una duda, una auditoría ISO 9001 + ENS (seguridad), que se excluyó porque es
certificación y no software. **Esto confirma que hicimos bien en no meter palabras genéricas en el filtro.**

### 3. Comprobado a mano en la web

- 4 de las excluidas a mano (fibra + firewall de RTVE, megafonía de Cáceres, barco puerta de Ferrol y aviónica de
  Aena): todas bien excluidas.
- 3 de las excluidas por importe: el número que usamos es el **presupuesto base sin IVA**, no el **valor estimado**
  (que suma prórrogas y modificaciones, y en el BIFAP era justo el doble). Los importes de los lotes coinciden con la web.

### 4. Contraste con el buscador oficial de la PLACSP

Búsqueda en el navegador: CPV 72000000 y 48000000, fecha del 24/11 al 24/11.
- **Sin filtro de estado salen 213**: el buscador cuenta adjudicaciones, formalizaciones, republicaciones…
- **Con estado "Publicada" salen 46.** Las cruzamos una a una: 35 son nuestras, 4 son republicaciones y 7 se
  publicaron por primera vez antes del 24-11 (ese día solo se modificaron).
- **Conclusión:** la fecha del buscador es la de **última modificación**, no la de primera publicación. Una de ellas
  no tiene ningún anuncio fechado el 24-11 y sale igual. No falta ninguna licitación publicada por primera vez ese día.
- Las informáticas de menos de 70.000 € que solo se modificaron el 24-11 (4 casos) **no entran en el resultado**:
  el reto pide lo publicado ese día. Quedan en NOTES.md como categoría aparte, "frontera de fecha", por si alguien
  compara con el buscador y pregunta por ellas.

### Resultado

```
selected: 12 | borderline: 4 | excluded: 44 | pending manual review: 0
```

La lista principal no cambia (12 seleccionadas y 4 dudosas), pero ahora está **comprobada desde fuera**: las
excluidas, las invisibles y el buscador oficial.

### Frase resumen para el vídeo

> "Antes de bajar pliegos comprobé que el filtro no dejaba nada fuera. Encontré un fallo real: no leía los lotes, y
> una licitación tenía su CPV de software escondido dentro de un lote. Lo arreglé. Luego eché una red mucho más
> amplia sobre las 250 descartadas baratas, y todo era ruido. Por último comparé con el buscador oficial: sin filtrar
> salen 213 porque cuenta cualquier anuncio de ese día; filtrando por 'Publicada' salen 46, y las expliqué una a una."

---

## Paso 4 — Conseguir los pliegos: `src/list_documents.py`

### Qué problema resuelve
Para rellenar los 4 bloques hacen falta los **pliegos**: el PCAP (las reglas administrativas: dinero, baremo, plazos)
y el PPT (lo técnico: qué hay que hacer). El robots.txt de la PLACSP, de Galicia y de Euskadi prohíbe que un programa
los descargue, así que **los bajamos a mano**. El script no descarga nada: prepara la "lista de la compra".

### Qué hace, paso a paso
1. Lee `selected.csv` y `borderline.csv` (las 12 seleccionadas + las 4 dudosas).
2. Para cada licitación escribe en `data/out/pliegos_a_descargar.md`: órgano, objeto, importe, plataforma, página
   de la licitación y los enlaces al PCAP y al PPT que trae el feed. Si el feed no trae enlace (Galicia), pone
   "buscarlo en la página de la licitación". Cada documento tiene una casilla `[ ]` para marcarla al guardarlo.
3. Crea la carpeta vacía `data/raw/docs/<expediente>/` de cada licitación. Como un número de expediente lleva `/` y
   espacios, que no valen en un nombre de carpeta, la función `folder_name()` los cambia por `_`
   (`CONMIX-0310/2026` → `CONMIX-0310_2026`).

### Funciones
- **`folder_name(expediente)`**: convierte el expediente en un nombre de carpeta válido con una expresión regular:
  todo lo que no sea letra, número, punto o guion pasa a ser `_`.
- **`platform(url)`**: saca el dominio de un enlace (`contractaciopublica.cat`…) para saber en qué web están los
  documentos.
- **`entry(n, row, label)`**: escribe el bloque Markdown de una licitación y crea su carpeta.
- **`main()`**: recorre las seleccionadas y las dudosas y guarda el fichero.

### Lo que aprendimos descargando
- **El robots.txt de cada plataforma es distinto:** Cataluña permite programas (con horario), Galicia y Euskadi no.
  Para 16 licitaciones, todo a mano y con la misma regla.
- **"PCAP + PPT" no siempre basta.** En la PLACSP, algunos órganos ponen los datos clave en un anexo aparte (el
  "Anexo I de características" de Sevilla, el "Cuadro de características" de Santander). Esos anexos **no salen en
  la tabla de documentos**: hay que abrir la publicación del pliego en su vista **Html**. Lo detectamos comparando
  los documentos que lista cada anuncio (`DOC_CD…pdf`) con los que teníamos.
- **En Galicia** el PCAP se llama "Cláusulas administrativas" y se publica en gallego y en castellano.
- **El feed se puede equivocar:** en Galicia trae como importe *sin* IVA lo que el pliego dice que es *con* IVA.
  Por eso los importes del resultado salen del pliego.

---

## Paso 5a — Sacar el texto de los PDF: `src/extract_text.py`

### Qué problema resuelve
Un PDF no es texto plano: es un documento "dibujado". Para poder buscar en él ("¿dónde pone la fórmula del
precio?") hay que sacar su texto. Lo hace la librería **pypdf**.

### Qué hace, paso a paso
1. Recorre todos los PDF de `data/raw/docs/<expediente>/`.
2. De cada página saca el texto (`page.extract_text()`) y lo limpia un poco.
3. Lo guarda en `data/raw/text/<expediente>/<mismo nombre>.txt` con **una marca antes de cada página**:
   `=== página 12 ===`. Así cada dato que saquemos se puede citar con su página y comprobarlo en el PDF en segundos.
4. **Caché:** si un PDF ya tiene su `.txt`, se lo salta (salvo con `--force`). Cuando descargamos los dos anexos
   que faltaban, solo extrajo esos 2 y se saltó los 51 anteriores.
5. **Avisos:** si un PDF está roto, lo apunta y sigue con los demás. Si tiene menos de 200 caracteres por página de
   media, avisa de que probablemente es un **escaneado** (una foto del papel), que pypdf no puede leer. No hubo
   ninguno.

### Funciones
- **`clean(text)`**: junta los espacios repetidos y las líneas en blanco de más, pero mantiene los saltos de línea
  (ayudan a leer las tablas del baremo).
- **`extract(pdf_path)`**: abre el PDF con `PdfReader`, recorre sus páginas y devuelve el texto con las marcas de
  página, el número de páginas y el número de caracteres.
- **`main()`**: recorre los PDF, aplica la caché, escribe los `.txt` y muestra el resumen y los problemas.

### Limitaciones que hay que conocer
- **Las imágenes no se leen.** En el pliego de Madrid la fórmula del precio es una imagen: el texto extraído solo
  trae la leyenda de las variables. En esos casos hay que mirar el PDF.
- **Nombres de fichero con acentos:** algún PDF catalán se guardó con la "è" estropeada (`t�cnic`). El contenido se
  lee bien; es el problema de codificación de Windows del que avisaba CLAUDE.md.

---

## Paso 5b — Rellenar los 4 bloques: las fichas JSON de `data/out/bloques/`

### Cómo se hace
No es un script: Claude lee los textos de cada licitación en la conversación (sin API de pago) y escribe una ficha.
Para no leer 100 páginas enteras, primero **busca palabras clave** ("presupuesto base", "prórroga", "fórmula",
"anormal", "plazo de presentación"…) con un buscador auxiliar que dice en qué página aparece cada resultado, y luego
lee solo esas partes.

### Por qué JSON
Un **JSON** es un fichero de texto con datos ordenados en campos (`"importe_sin_iva": {...}`). Lo puede leer una
persona y también un programa. Así, el último script (el que genera el resultado final) solo tiene que leer las 16
fichas y maquetarlas en el Excel/CSV y en el PDF, sin copiar nada a mano.

### Qué lleva cada ficha
- **Datos básicos:** expediente, órgano, título, enlace y categoría (seleccionada o dudosa).
- **Qué piden:** 3-4 líneas + la fuente.
- **Cuánto pagan:** importe sin y con IVA, valor estimado, duración, prórrogas y forma de pago, **cada uno con su
  fuente** (documento, apartado y página, y una cita literal cuando ayuda).
- **Baremo:** lista de `criterio | puntos | cómo se calcula`, la fórmula del precio y la regla de la baja anormal.
- **Cierre:** la regla del pliego ("15 días naturales…"), la fecha y hora exactas y dónde se presenta.
- **Notas:** erratas o huecos de los pliegos.

### Reglas que seguimos
- **Nunca inventar.** Si un dato no está, se escribe "No encontrado en el pliego" y dónde se buscó.
- **El pliego manda sobre el feed.** Si no coinciden, se usa el pliego y se anota la diferencia.
- **Fecha de cierre:** muchos pliegos dan una regla ("10 días hábiles") y no una fecha. Entonces la fecha y la hora
  salen del **anuncio oficial**, se dice de dónde vienen y se comprueba que encajan con la regla, contando días
  hábiles sin fines de semana ni festivos (el 8-12 es festivo nacional).
- **Baja anormal "reglamentaria":** cuando el pliego dice "los parámetros reglamentarios", se refiere al art. 85
  del RGLCAP (RD 1098/2001), que fija los umbrales según el número de licitadores (25, 20 o 10 puntos porcentuales).

### Cosas curiosas encontradas en los pliegos (sirven para el vídeo)
- Antequera: el PPT dice "suscripciones por tres **meses**" y el PCAP "por tres **años**" (errata del PPT).
- Santander: la escala de experiencia salta de "3 o 4 entornos" a "6 o 7" y no dice cuánto vale tener 5.
- Madrid: prevé empezar el contrato el 1-12-2026, antes de que acabe el plazo de ofertas (11-12-2026).
- AMB (BIMcollab): el PPT lleva en la cabecera el número de expediente de otra licitación (los portátiles).
- Galicia (Invox): el feed manda 29.040 € como importe "sin IVA", pero es el importe **con** IVA; el pliego dice
  24.000 € sin IVA. Por eso el pliego manda sobre el feed.
- Vitoria (CA-Plex): el pliego da el valor estimado como 44.628,09 € en una línea y 44.628,08 € en el total.

### Las dos fórmulas de precio nuevas, con un ejemplo
Primero, un concepto: la **baja** es cuánto rebaja una oferta el presupuesto, en porcentaje.
Presupuesto de 24.000 € y oferta de 20.000 € → baja = (24.000 − 20.000) / 24.000 = **16,67 %**.

**Galicia: Vi = 100 × (Bi / Be)^(1/(8 − n))**
- `Bi` = baja de la oferta que se puntúa, `Be` = baja de la oferta más barata, `n` = número de ofertas.
- Ejemplo con 2 ofertas: A ofrece 20.000 € (baja del 16,67 %) y B ofrece 22.000 € (baja del 8,33 %).
  - A es la más barata: (16,67 / 16,67) = 1 → **100 puntos**.
  - B: (8,33 / 16,67) = 0,5. Con n = 2, el exponente es 1/(8 − 2) = 1/6, y 0,5^(1/6) = 0,89 → **89 puntos**.
  - Con una fórmula lineal (sin exponente), B sacaría solo 50. **El exponente suaviza las diferencias.**
- Si hubiera 5 ofertas, el exponente sería 1/3 y B sacaría 79. Con más de 5 se usa 1/2 y sacaría 71.
- **Idea para el vídeo:** cuantas más empresas se presentan, más pesa la diferencia de precio. Con pocas ofertas,
  rebajar mucho apenas da ventaja, y así se desanima a hacer bajas temerarias.

**Vitoria: Puntos = 75 × (baja de la oferta / baja máxima), con una baja máxima mínima del 10 %**
- Es una regla de tres: la oferta con la mayor baja saca los 75 puntos y las demás, en proporción.
- La trampa: si la mayor baja es inferior al 10 %, se calcula como si fuera del 10 %.
  - Ejemplo: A rebaja un 8 % y B un 5 %. La mayor baja (8 %) es inferior al 10 %, así que se usa 10 %.
  - A: 75 × 8/10 = **60 puntos**; B: 75 × 5/10 = **37,5 puntos**.
  - Sin esa regla, A sacaría 75 puntos por rebajar solo un 8 %. Así **nadie se lleva todos los puntos de precio
    con una rebaja simbólica**.
- Los otros 25 puntos no dependen del precio: 2 por cada año de experiencia por encima de 5 (máximo 10) y 0,5 por
  cada consulta extra de soporte que se ofrezca (máximo 15). Todo es automático: no hay ningún criterio "a juicio"
  de un técnico.

---

## Paso 6 — El resultado final: `src/build_result.py`

### Qué problema resuelve
Ya tenemos 12 fichas JSON, una por licitación, con los 4 bloques y la fuente de cada dato. Pero un JSON no se
entrega: quien corrige quiere **un documento que se lea**. Este script junta las 12 fichas y las convierte en:
- `data/out/resultado.csv`: una fila por licitación, para abrir en Excel, filtrar y ordenar.
- `data/out/resultado.html`: el informe maquetado (portada, resumen, una ficha por licitación, anexos).
- `data/out/resultado.pdf`: el mismo informe en PDF, que es el entregable.

**No lee los pliegos ni descarga nada.** Solo lee ficheros que ya tenemos en `data/out/`. Toda la "inteligencia"
(leer los pliegos) se hizo en el paso 5; este paso solo **maqueta**. Si corregimos un dato en una ficha, basta con
volver a ejecutar el script y el PDF sale actualizado.

### Cómo se ejecuta
```powershell
.\.venv\Scripts\python.exe src\build_result.py           # CSV + HTML + PDF
.\.venv\Scripts\python.exe src\build_result.py --no-pdf  # solo CSV + HTML
```

### Qué hace, paso a paso
1. **Carga las fichas** (`load_cards`): lee todos los `.json` de `data/out/bloques/` (no los de `excluidas/`) y los
   ordena por **fecha de cierre**, de la más urgente a la menos. Para una empresa eso es lo útil: saber cuál hay
   que preparar primero.
2. **Comprueba que no falta ninguna** (`check_cards_match_selection`): compara los expedientes de las fichas con los
   de `selected.csv`. Si sobra o falta alguna, se para con un error en vez de generar un PDF incompleto. Es una
   **red de seguridad**: un programa que falla en voz alta es mejor que uno que se equivoca en silencio.
3. **Escribe el CSV** (`write_csv`): una fila por licitación con todos los campos. El baremo se resume en una
   columna ("Precio (80); Memoria técnica (20)") porque una tabla no cabe en una celda.
4. **Escribe el HTML** (`render_html`): la portada con la fuente y los criterios, la tabla resumen, una sección por
   licitación (`render_card`), el anexo del art. 85 y la lista de dudosas (`render_borderline`).
5. **Imprime el PDF** (`print_pdf`): abre el HTML con Microsoft Edge **sin ventana** y le dice "imprímelo en PDF".

### Decisiones y por qué
- **¿Por qué HTML → PDF y no una librería de PDF?** Hacer tablas con HTML y CSS es sencillo y todo el mundo lo
  conoce. Las librerías de PDF (reportlab, etc.) obligan a colocar cada cosa con coordenadas. Además Edge ya está
  instalado en Windows, así que **no añadimos ninguna dependencia** (CLAUDE.md pide preguntar antes de añadirlas).
- **"Headless"** significa "sin cabeza", es decir, sin ventana: el navegador funciona igual, pero nadie lo ve. Es
  como pulsar Ctrl+P → "Guardar como PDF", pero desde un programa. Si Edge fallara, se puede hacer a mano: abrir
  `resultado.html` en el navegador e imprimir a PDF.
- **Perfil temporal (`--user-data-dir`)**: si ya tienes Edge abierto, un `msedge.exe` nuevo le pasaría el trabajo a
  esa ventana y terminaría enseguida sin hacer el PDF. Con un perfil propio y temporal, el Edge headless es
  independiente.
- **La "Á" de la ruta**: el HTML se abre con `html_path.as_uri()`, que convierte la ruta en
  `file:///C:/Users/%C3%81lvaro/...`. La `Á` se escribe codificada (`%C3%81`), como exige una URL. (Al hacer una
  captura con PowerShell sin codificarla, la página salía en blanco: justo el problema del que avisaba CLAUDE.md.)
- **CSV con `;` y `utf-8-sig`**: el Excel en español espera el punto y coma como separador (la coma es el decimal).
  `utf-8-sig` añade una marca invisible al principio (BOM) para que Excel lea bien las tildes y el €.
- **`html.escape`** (función `esc`): si un título trae un `<` o un `&`, el navegador lo tomaría por código HTML.
  `escape` lo convierte en texto seguro. Hay que hacerlo con todo el texto que viene de fuera.
- **Las fuentes, en gris y pequeño** (`src()`): el reto pide los datos "sacados directamente de los pliegos". Cada
  dato lleva debajo el documento, el apartado y la página, para comprobarlo en segundos.
- **Se borra el PDF viejo antes de generar el nuevo**: si Edge fallara, no queremos que un PDF antiguo pase por
  bueno.
- **Las dudosas, solo con enlace y motivo**: no responden al reto (son contratos mixtos de equipos y software),
  pero así quien corrija ve que se encontraron y por qué se apartaron.
- **Anexo del art. 85 RGLCAP**: cinco pliegos solo dicen "según el art. 85". Se resume la norma una vez al final,
  dejando claro que ese texto es de la ley y no del pliego.

### Funciones pequeñas que conviene entender
- `parse_deadline("09-12-2026, 23:59")` → `datetime(2026, 12, 9, 23, 59)`, con una expresión regular. Hace falta
  para poder ordenar: como texto, "02-12" y "28-12" no se ordenan bien por mes.
- `fmt_eur(25200)` → `"25.200,00 €"`. Python escribe `25,200.00` (formato inglés) y la función cambia comas por
  puntos usando una "X" como paso intermedio, para que no se pisen.
- `short_amount(...)`: en la tabla resumen solo cabe el importe, así que se corta lo que va entre paréntesis.

### Frase resumen para el vídeo
"El último script no lee los pliegos: solo junta las 12 fichas que ya habíamos verificado y las maqueta. Sale un
CSV para Excel y un PDF con una página por licitación, ordenadas por fecha de cierre y con la fuente de cada dato
debajo, para que cualquiera pueda comprobarlo. El PDF lo imprime Edge sin ventana, así que no añadí ninguna
librería nueva."

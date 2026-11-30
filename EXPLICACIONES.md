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

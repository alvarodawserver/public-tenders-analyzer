# NOTES — Reto licitaciones TI del 24-11-2026

## Fuentes usadas
Datos abiertos oficiales de la Plataforma de Contratación del Sector Público (PLACSP), publicados por el Ministerio
de Hacienda. Página índice:
https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx

| Conjunto de datos | Fichero usado (noviembre 2026) |
|---|---|
| Licitaciones en perfiles del contratante de la PLACSP, sin contratos menores | `https://contrataciondelsectorpublico.gob.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3_202611.zip` |
| Licitaciones de plataformas autonómicas (mecanismos de agregación), sin contratos menores | `https://contrataciondelsectorpublico.gob.es/sindicacion/sindicacion_1044/PlataformasAgregadasSinMenores_202611.zip` |
| Especificación del formato de sindicación y reutilización | `https://contrataciondelsectorpublico.gob.es/datosabiertos/especificacion-sindicacion.pdf` |
| Documento resumen de los datos | `https://contrataciondelsectorpublico.gob.es/datosabiertos/DGPE_PLACSP_ResumenDatosAbiertos.pdf` |

Según las páginas de Hacienda:
- Cada fichero `.atom` tiene como máximo 500 entradas, y los ficheros se encadenan con `link rel="next"`.
- Una licitación aparece una vez por cada modificación, así que hay que quedarse con la versión más reciente.
- El ZIP del mes en curso contiene las actualizaciones hasta el día anterior. Se actualiza a diario.

**Condiciones de reutilización** (aviso legal de Hacienda, Ley 37/2007 y RD 1495/2011): se permite el uso comercial y
no comercial. Hay que citar la fuente ("Origen de los datos: Ministerio de Hacienda") y la fecha de última
actualización, sin desnaturalizar la información.

### robots.txt: hallazgo y decisión (30-11-2026)
- `https://contrataciondelestado.es/robots.txt` y `https://contrataciondelsectorpublico.gob.es/robots.txt` contienen
  ambos `User-agent: *` / `Disallow: /`, es decir, **ningún programa automático puede descargar nada** de esos
  dominios: ni los feeds, ni los ZIP, ni los PDF de los pliegos. No hay `Crawl-delay`.
- El robots.txt de hacienda.gob.es solo bloquea unos PDF concretos, así que sus páginas informativas se pudieron leer.
- Hay una contradicción: los ficheros se publican como datos abiertos para reutilizar, pero el robots.txt del
  servidor que los aloja no deja que un programa los baje.
- **Decisión:** todas las descargas se hacen **a mano, desde el navegador** (una persona no es un robot). Los scripts
  solo procesan ficheros locales en `data/raw/`. Así se cumple el robots.txt al pie de la letra.

## Estructura del feed (especificación v. 17/09/2024, 250 págs.)
- Cada `<entry>` es **una versión** de un expediente. Todas las versiones del mismo expediente comparten `<id>`, y
  solo vale la que tiene el `<updated>` más reciente (§3.3.2, pág. 22).
- `entry/updated` = fecha del **último** anuncio publicado (§3.1.1 pág. 18 y §3.3.1 pág. 21). **No** es la fecha
  de publicación de la licitación.
- Paginación: `link rel="next"` apunta al siguiente fichero `.atom` dentro del mismo ZIP (§3.2, pág. 20).
- `at:deleted-entry` marca expedientes que han dejado de estar publicados, con tipo `ANULADA` o `CERRADA` (§3.1.2, pág. 18).
- Espacios de nombres reales: `cbc` = `urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2`,
  `cac` = `...CommonAggregateComponents-2`, `cbc-place-ext` / `cac-place-ext` = `urn:dgpe:names:draft:codice-place-ext:schema:xsd:...`.

### Campos que usaremos
Todas las rutas cuelgan de `entry/cac-place-ext:ContractFolderStatus` (abreviado `CFS`), salvo las de Atom.

| Campo | Ruta XML | Espec. | ¿Confirmado en entrada real? |
|---|---|---|---|
| Id único del expediente | `entry/id` | §3.1.1 p.17 | Sí (agregadas) |
| Enlace a la licitación | `entry/link/@href` | §3.1.1 p.18 | Sí. En agregadas apunta a la plataforma autonómica |
| Estado | `CFS/cbc-place-ext:ContractFolderStatusCode` (PUB, EV, ADJ, RES…) | §4.1 p.36 | Sí |
| Nº de expediente | `CFS/cbc:ContractFolderID` | §4.2 p.37 | Sí |
| Objeto / título | `CFS/cac:ProcurementProject/cbc:Name` (y `entry/title`) | §4.3 p.38 | Sí |
| Tipo de contrato | `CFS/cac:ProcurementProject/cbc:TypeCode` (2 = Servicios, por confirmar en la web) | §4.7 p.48 | Sí |
| CPV (0..n) | `CFS/cac:ProcurementProject/cac:RequiredCommodityClassification/cbc:ItemClassificationCode` | §4.6 p.46 | Sí |
| Presupuesto base **sin IVA** | `CFS/cac:ProcurementProject/cac:BudgetAmount/cbc:TaxExclusiveAmount` | §4.4 p.40 | Sí, con punto decimal |
| Presupuesto base **con IVA** | `CFS/cac:ProcurementProject/cac:BudgetAmount/cbc:TotalAmount` | §4.4 p.40 | **Ausente** en las entradas de agregadas revisadas |
| Valor estimado | `CFS/cac:ProcurementProject/cac:BudgetAmount/cbc:EstimatedOverallContractAmount` | §4.4 p.40 | Sí |
| Duración | `CFS/cac:ProcurementProject/cac:PlannedPeriod` (`StartDate`/`EndDate` o `DurationMeasure@unitCode`) | §4.5 p.43 | Sí (fechas) |
| Órgano de contratación | `CFS/cac-place-ext:LocatedContractingParty/cac:Party/cac:PartyName/cbc:Name` | §4.17 p.74 | Sí |
| Tipo de procedimiento | `CFS/cac:TenderingProcess/cbc:ProcedureCode` (1 = Abierto, 9 = Abierto simplificado, confirmado en la web) | §4.12 p.67 | Sí |
| Fin de plazo (fecha / hora) | `CFS/cac:TenderingProcess/cac:TenderSubmissionDeadlinePeriod/cbc:EndDate` y `cbc:EndTime` | §4.21 p.87 | Sí |
| Lugar de presentación | `CFS/cac:TenderingTerms/cac:TenderRecipientParty/...` | §4.20 p.85 | Pendiente |
| PCAP | `CFS/cac:LegalDocumentReference/cac:Attachment/cac:ExternalReference/cbc:URI` (+ `cbc:ID` = nombre del fichero) | §4.9 p.53 | Sí, aunque **falta** en las entradas de Andalucía |
| PPT | `CFS/cac:TechnicalDocumentReference/cac:Attachment/cac:ExternalReference/cbc:URI` | §4.9 p.53 | Sí, aunque falta en Andalucía |
| Anuncios publicados | `CFS/cac-place-ext:ValidNoticeInfo` → `cbc-place-ext:NoticeTypeCode` + `cac-place-ext:AdditionalPublicationStatus/cbc-place-ext:PublicationMediaName` + `.../cac-place-ext:AdditionalPublicationDocumentReference/cbc:IssueDate` | §4.39 p.167 | Sí |

### Recuento con datos reales (ZIP de noviembre, criterio de fecha de abajo)
| | Perfiles (PLACSP) | Agregadas (autonómicas) |
|---|---|---|
| Expedientes distintos en el ZIP | 38.150 | 14.904 |
| Publicadas por primera vez el 24-11-2026 | **414** | **161** |
| Con importe con IVA (`TotalAmount`) | 414 | 0 |
| Con enlace al PCAP | 412 | 122 |

Total: 575 licitaciones publicadas el 24-11, de cualquier tema. Los enlaces a pliegos del feed estatal apuntan a
`contrataciondelestado.es/FileSystem/servlet/GetDocumentByIdServlet`, que el robots.txt prohíbe: se descargan a mano.
Junto a `DOC_CN` suele aparecer también `DOC_CD`, que parece la publicación de los pliegos (sin confirmar; no se usa
para la fecha).

### Cómo se decide "publicada el 24-11-2026"
La fecha de publicación es **la fecha más antigua de un anuncio de licitación (`DOC_CN`) en el medio "Perfil del
contratante"**. Si no hay ninguno en el perfil, se usa la más antigua de `DOC_CN` en cualquier medio. No sirve
`entry/updated`, porque cambia con cada anuncio nuevo. Tampoco sirve "cualquier `DOC_CN` con fecha 24-11", porque
el anuncio de licitación se republica en el perfil cada vez que se corrige o se amplía el plazo (ver Errores).

## Criterios de filtrado
- Fecha: publicadas el 24-11-2026, según el criterio anterior.
- Importe: presupuesto base de licitación **sin IVA** < 70.000 €. Se guardan también con IVA y valor estimado.
- Temática: CPV de familias TI **+** palabras clave en el objeto (`src/filter.py`):
  - CPV informático: empieza por `72` (servicios de TI) o `48` (software).
  - CPV relacionado: `302` (ordenadores), `503` (mantenimiento de equipos), `516` (instalación de equipos) o
    `642` (telecomunicaciones). No basta por sí solo: solo manda la licitación a revisión.
  - Palabras clave concretas, en castellano y catalán (software, programari, aplicación informática, aplicatiu,
    página/portal/sitio/lloc web, sede electrónica, inteligencia artificial, IA en mayúsculas, chatbot, xatbot,
    SaaS, ERP, plataforma digital/virtual/tecnológica, sistema de información…). Las palabras sueltas genéricas
    ("programa", "desarrollo", "plataforma", "licencia", "digital") se descartaron porque en la exploración
    salían en obras, maratones, alimentos o plataformas elevadoras.
- **Alcance decidido por Álvaro:** las licencias y suscripciones de software comercial **entran**, con la
  subcategoría `licencias_saas`. El hardware puro y las telecomunicaciones **se excluyen**. Los contratos mixtos
  (equipos + software) y la ciberseguridad van a **dudosos**.
- **Revisión manual:** las 32 candidatas con importe válido o no informado tienen una decisión escrita a mano
  (incluir / dudoso / excluir, con subcategoría y motivo) en `data/out/revision_manual.csv`, que el filtro lee.
- **Resultado:** 575 → 59 con alguna señal informática → **12 seleccionadas**, 4 dudosas y 43 excluidas
  (27 por importe y 16 por revisión). Por debajo de 70.000 € no hay ningún desarrollo a medida: los contratos de
  desarrollo o mantenimiento evolutivo del día superan todos el límite. Quedan 10 de licencias/SaaS, 1 de IA
  (Reus) y 1 de web (ICUB).
- Revisada y descartada (sin señal suficiente): 2026-02, Fundación Mobility Lab, 42.000 €. Es un servicio de
  comunicación y difusión (CPV 79340000), no de software.
- Casos frontera: lista aparte con el motivo. Ya detectados en el paso 1:
  - Sin IVA < 70.000 pero con IVA ≥ 70.000 (p. ej. Alcorcón 2026073_ASEs: 62.119,90 / 75.165,08 €).
  - Importe sin IVA = 0, es decir, no informado (p. ej. Navantia 5100076819, con valor estimado de 1.200.000 €).
    **Un 0 no cuenta como "< 70.000"**.
  - Agregadas: el importe con IVA nunca viene en el feed. No se calcula; se pone "no disponible en el feed". Si
    sin IVA × 1,21 ≥ 70.000, se añade el aviso "con IVA podría superar 70.000". El 1,21 solo decide si se
    avisa; nunca se guarda como dato. Cuando el importe con IVA se ha leído a mano en la web, se guarda en
    `revision_manual.csv` (`importe_con_iva_web`) y se etiqueta como tomado de la web.

## Verificado a mano
| Paso | Licitación (expediente) | Qué se comparó | Resultado |
|---|---|---|---|
| 1 | CONTR 2026 0000320425 (Junta de Andalucía, Málaga; feed de agregadas) | Expediente, órgano, objeto, importe sin IVA, valor estimado, fecha de publicación, fin de plazo y procedimiento: XML frente a la página web | Todo coincide. El código de procedimiento 9 = "Abierto simplificado". La web muestra un importe con IVA de **7.517,04 €** que el feed no trae, y que **no** es 6.657,70 × 1,21 (8.055,82): el importe con IVA nunca se calcula, se toma de la fuente |
| 3 | 2026-065 (Calvià 2000; placsp) | Seleccionada frente a la web: importes, objeto, plazo, ¿es SaaS? | Coincide. 60.450 € sin IVA / 73.144,50 € con IVA: el aviso de IVA ≥ 70.000 es correcto |
| 3 | CONMIX-0310/2026 (Ajuntament de Reus; agregadas) | Lo mismo; ¿es de verdad IA o software? | Coincide. La web muestra un importe con IVA de 34.099,93 € que el feed no trae |
| 3 | 006_26001719 (Institut de Cultura de Barcelona; agregadas) | Lo mismo; ¿es desarrollo web? | Coincide. La web muestra un importe con IVA de **70.124,10 €**, por encima de 70.000, y el filtro no avisaba (ver Errores) |
| 2 | 2.26/30108.0216 (ADIF - Presidencia; placsp) | Fila del CSV `all_2026-11-24.csv` frente a la página de la PLACSP: expediente, órgano, objeto, importes, fecha de publicación, fin de plazo | Todo coincide |
| 2 | X2026002034 (Ajuntament d'Hostalric; agregadas, contractaciopublica.cat) | Lo mismo, frente a la plataforma catalana | Todo coincide |
| 2 | IBZ-132/2026 (Aena, Aeropuerto de Ibiza; placsp, elegida al azar) | Lo mismo, frente a la página de la PLACSP | Todo coincide |
| 1 | 2026073_ASEs (Ayto. de Alcorcón; feed estatal) | Expediente, órgano, objeto, importes sin IVA / con IVA / valor estimado, procedimiento, fecha de publicación y fin de plazo: XML frente a la página de la PLACSP | Todo coincide |

## Errores encontrados y cómo se arreglaron
| Paso | Error | Causa | Arreglo |
|---|---|---|---|
| 1 | La especificación se contradice: el texto dice `cbc:NoticeTypeCode` y el ejemplo `cbc-place-ext:NoticeTypeCode` (§4.39); el ejemplo del PPT usa `AdditionalDocumentReference` (§4.9); un importe de ejemplo lleva coma decimal (§4.4) | Errores del propio documento | Se comprobó en una entrada real: `cbc-place-ext:NoticeTypeCode`, `cbc:IssueDate`, `TechnicalDocumentReference` y punto decimal |
| 1 | La primera búsqueda de prueba (texto "DOC_CN" + texto "2026-11-24" en la entrada) devolvió una licitación publicada el 14-10 | El "2026-11-24" era la fecha del contrato (`TenderResult/Contract/IssueDate`), no la del anuncio | Leer el XML por su estructura (ElementTree) y no buscar texto suelto |
| 1 | Con "algún `DOC_CN` con fecha 24-11" salían 339 licitaciones en agregadas, algunas con el plazo ya vencido antes del 24 | El anuncio de licitación se republica en el perfil cada vez que se modifica (p. ej. el exp. 5-2026 tiene 7 `DOC_CN`, del 25-10 al 25-11) | Usar la fecha **más antigua** de `DOC_CN` en el perfil: quedan 161 en agregadas, todas con el plazo posterior al 24-11 |
| 2 | Al verificar el CSV, "ningún enlace funcionaba" y parecía que la web estaba en mantenimiento | Se estaba abriendo la columna B (`entry_id`), que tiene forma de URL pero es solo un identificador (§3.1.1); el enlace real estaba escondido en la columna S | Reordenar el CSV: `enlace` pasa a la columna C y el identificador se renombra a `id_feed` y va al final |
| 3 | La licitación de Reus pide un "xatbot" y la lista de palabras clave no lo detectaba (entró solo por su CPV) | El término catalán de chatbot no estaba en la lista | Añadido `xatbot` a las palabras clave |
| 3 | El ICUB (57.953,80 € sin IVA) pasó sin aviso, pero con IVA cuesta 70.124,10 € | El feed de agregadas no trae el importe con IVA, así que el aviso de IVA ≥ 70.000 no se podía calcular | Aviso preventivo cuando sin IVA × 1,21 ≥ 70.000, y columna `importe_con_iva_web` en la revisión manual con los valores leídos en la web |

## Limitaciones
- El robots.txt de la PLACSP prohíbe el acceso automático, así que feeds y pliegos se descargan a mano. Esto
  limita cuántos pliegos es razonable bajar.
- Los contratos menores se publican en otro conjunto de datos y no se incluyen, porque normalmente no tienen pliegos.
- Feed de agregadas: no trae el importe con IVA (`TotalAmount`) en ninguna de las 161 licitaciones del 24-11, y 39
  de ellas tampoco traen el enlace al PCAP (p. ej. las de Andalucía): habrá que buscarlo en la página de la licitación. Los pliegos de
  agregadas están en las plataformas autonómicas (contractaciopublica.cat, contratacion.euskadi.eus,
  juntadeandalucia.es…), y en el paso 4 hay que revisar el robots.txt de cada una.

## Cambios al plan general por el robots.txt
- Paso 2: no se descarga nada por script. `src/parse_feed.py` leerá directamente los ZIP de `data/raw/`.
- Paso 4: en vez de `fetch_docs.py`, un script generará `data/out/pliegos_a_descargar.md` con los enlaces de cada
  licitación seleccionada. Los PDF se guardan a mano en `data/raw/docs/<expediente>/`.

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

### robots.txt de las plataformas autonómicas (01-12, paso 4)
| Plataforma | robots.txt | Licitaciones seleccionadas o dudosas |
|---|---|---|
| contractaciopublica.cat | `Allow: /`, `Crawl-delay: 1`, `Visit-time: 18:00-07:00`, `Request-rate: 60/1m` | 6 |
| contratosdegalicia.gal | `disallow: /` salvo portada, inicio, preguntas, suscripción e instrucciones | 1 |
| contratacion.euskadi.eus | cientos de `Disallow`, entre ellos las páginas de anuncio (`/*expjaso…/*`) | 2 |
| contrataciondelestado.es (PLACSP) | `Disallow: /` | 7 |

**Decisión:** solo Cataluña permite el acceso automático, y con horario. Para 16 licitaciones no compensa escribir un
descargador, así que **todos los pliegos se descargan a mano** desde el navegador, con la misma regla para todas.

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
- **Lotes (decidido por Álvaro el 01-12):** el reto pide licitaciones, y un lote es solo una parte de una
  licitación. Por eso la lista principal se decide con el **importe total**. Si el total es ≥ 70.000 € pero algún
  **lote informático** es < 70.000 €, la licitación va a **dudosas**, con el lote indicado: no cuenta como
  respuesta al reto, pero sigue siendo una oportunidad de trabajo. Los CPV de los lotes también cuentan como señal.
- **Revisión manual:** las 32 candidatas con importe válido o no informado tienen una decisión escrita a mano
  (incluir / dudoso / excluir, con subcategoría y motivo) en `data/out/revision_manual.csv`, que el filtro lee.
- **Resultado (actualizado en el paso 5, tras leer los pliegos):** 575 → 60 con alguna señal informática →
  **12 seleccionadas**, 3 dudosas y 45 excluidas (27 por importe y 18 por revisión). En el paso 3b entró como
  candidata nueva P4103400J-2026/000463-PCA (por los CPV de sus lotes) y se excluyó a mano. En el paso 5, PR-2027-50
  pasó de dudosa a excluida al leer su PPT. Por debajo de 70.000 € no hay ningún desarrollo a medida: los contratos de
  desarrollo o mantenimiento evolutivo del día superan todos el límite. Quedan 10 de licencias/SaaS, 1 de IA
  (Reus) y 1 de web (ICUB).
- Revisada y descartada (sin señal suficiente): 2026-02, Fundación Mobility Lab, 42.000 €. Es un servicio de
  comunicación y difusión (CPV 79340000), no de software.
- Revisada en el barrido de falsos negativos y descartada: PA-SS-LIC/2027/000003 (Agencia SEKUENS, Asturias),
  11.658 €. Es una auditoría externa ISO 9001 + ENS (Esquema Nacional de Seguridad), es decir, una certificación de
  cumplimiento, no software, IA ni desarrollo web. Aunque toque la ciberseguridad, Álvaro decide excluirla.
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
| 3b | P4103400J-2026/000463-PCA (Ayto. de Coria del Río; placsp, 5 lotes) | Lotes leídos del feed (nombre, importe, CPV) frente a la web | Coincide. El único lote < 70.000 € (lote 3, 68.471,13 €) es hardware de red, paneles y megafonía; el de software (lote 5) cuesta 96.038,57 €. Excluida |
| 3b | S-04790-2026 (RTVE, Londres; placsp, 2 lotes) | Excluida a mano: ¿el lote con CPV 48732000 (software de seguridad) es una licencia? | No: el lote es solo instalar el firewall de la línea y no menciona licencias. Exclusión correcta (telecomunicaciones) |
| 3b | 1126.1026R (Diputación de Cáceres; placsp) | Excluida a mano: megafonía con CPV 48952000 | Coincide todo. El CPV 48952000 es "sistemas de megafonía" aunque empiece por 48. Exclusión correcta |
| 3b | 2026/AR42U/00003495E (Intendente de Ferrol; placsp) | Excluida a mano: barco puerta con CPV 30200000 | Solo equipo y material informático + asistencia técnica de ingeniería; nada de software. Exclusión correcta |
| 3b | DSA-458/2026 (Aena; placsp) | Excluida a mano: reparación de aviónica | Es radiocomunicaciones (reparación de equipos). Exclusión correcta |
| 3b | Barrido de falsos negativos (250 no candidatas < 70.000 € o sin importe) | Claude leyó los 250 títulos; Álvaro revisó varias y una muestra aleatoria de 10 (semilla 24112026) | Ningún falso negativo. Solo un caso dudoso (PA-SS-LIC/2027/000003, auditoría ISO 9001 + ENS), excluido. La red amplia atrapó 83, todas ruido ("programa" europeo, "dominio público", "red de alcantarillado"…): confirma que no hay que añadir palabras genéricas al filtro |
| 3b | 172/2026/148 (Ayto. de Paterna, firewall; placsp) | Excluida por importe: ¿el importe usado es el presupuesto base sin IVA y no el valor estimado? | Coincide: presupuesto base sin IVA de 87.920,64 € (> 70.000). Exclusión correcta |
| 3b | EJIE-2026-154 (EJIE, Gobierno Vasco, suscripciones Microsoft; agregadas) | Lo mismo, en la plataforma de Euskadi | Coincide: 133.391,40 € sin IVA. La web muestra un importe con IVA de unos 160.000 € (el feed no lo trae). Exclusión correcta |
| 3b | 2026/22706/034 (AEMPS, BIFAP; placsp, 2 lotes) | Lo mismo, y los importes de los lotes frente a la columna nueva `importes_lotes` | Coincide: 1.302.336 € sin IVA (no el valor estimado de 2.604.672 €); lote 1 de 280.225 € y lote 2 de 1.022.112 €, como el feed. Los dos lotes > 70.000: exclusión correcta |
| 5 | 300/2026/00590 (Ayto. de Madrid, clubs de lectura) | Fórmula del precio, que en el PDF es una imagen y pypdf no extrae | Álvaro la leyó en el PCAP, pág. 41: Y = M × X / K, la misma que se había deducido de la descripción |
| 5 | 310/26 (Ayto. de Santander, DocuWare) | Ficha frente al cuadro de características y la página de la licitación (fecha de cierre 10-12-2026, 23:59) | Coincide |
| 5 | 2026-065 (Calvià 2000, A3INNUVA) | Baremo de la ficha frente al PCAP, pág. 12 | Coincide: 80 puntos de valoración económica y 20 de criterios sujetos a juicio de valor |
| 5 | 006_26001719 (ICUB) | Fórmula del precio, que en el PDF es una imagen | Álvaro la leyó en el PCAP, pág. 21: Puntuación = ((precio unitario máx. − precio ofertado) / (precio unitario máx. − mejor precio ofertado)) × puntos máx. |
| 5 | 8004330008-2026-0011604 (Diputació de Tarragona) | Fórmula del precio reconstruida (el texto extraído aplanó la fracción) | Correcta: Pv = [1 − ((Ov − Om)/IL) × (1/VP)] × P, la de la Directriu 1/2020 |
| 5 | 914787/26 (AMB, BIMcollab) | Fórmula del precio, que en el PDF es una imagen | Álvaro la leyó en el PCAP, pág. 8: Pot = ((Pr − Of) / (Pr − Oe)) × 100. Encaja con las condiciones del texto (la oferta más baja saca 100 puntos y la igual al importe de referencia, 0) |
| 5 | PcPG/2026/829652 (AMTEGA, Invox) | Fórmula del precio reconstruida del texto aplanado | Álvaro la leyó en el PCAP, pág. 6: exponente 1/(8−n). Correcta |
| 6 | PcPG/2026/829652 (Galicia), 2026/CO_SSUM/0046 (Vitoria) y una tercera al azar | Ficha del PDF final frente a la página real de la licitación: importes, fecha de cierre y baremo | Todo coincide. Álvaro confirma que la estructura responde a lo que pide el reto |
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
| 3b | En el feed de agregadas, PcPG/2026/829652 (AMTEGA, Galicia) trae 29.040 € como importe **sin** IVA, pero su resolución de aprobación (FAE829652_1.pdf) dice "Orzamento base de licitación (con IVE): 29.040,00 €" y "Valor estimado (sen IVE): 24.000,00 €" | La plataforma gallega parece enviar en `TaxExclusiveAmount` el importe **con** IVA (24.000 × 1,21 = 29.040) | No cambia la selección: con o sin IVA está por debajo de 70.000. Las otras dos gallegas candidatas (829642 y 829643) superan 70.000 incluso quitando el IVA. En el resultado se usa el importe del pliego, no el del feed |
| 5 | Algunas fórmulas de precio no aparecen en el texto extraído (Madrid 300/2026/00590, ICUB 006_26001719, AMB 914787/26) o salen desordenadas (Tarragona, Presidència) | En esos PDF la fórmula es una imagen, o una fracción que pypdf aplana en una sola línea | Revisión a mano en el PDF. Madrid, ICUB y Tarragona ya están comprobadas; la de la AMB sigue pendiente y su ficha lo indica |
| 5 | PR-2027-50 (Presidència) estaba entre las dudosas | En el paso 3 solo se había leído el objeto; el PPT aclara que es revisión manual de documentos (unos 10 min por documento) con una herramienta corporativa ya existente | Álvaro la pasa a **excluida** en `revision_manual.csv`. Su ficha se guarda en `data/out/bloques/excluidas/` como justificación |
| 5 | La fórmula del precio de Galicia (PcPG/2026/829652) sale aplanada: "Vi=100×( Bi Be ) 1 8−n" | Fracción y exponente en el PDF, que pypdf convierte en una sola línea | Reconstruida como Vi = 100 × (Bi/Be)^(1/(8−n)) (2-5 ofertas) y ^(1/2) (más de 5). Álvaro la comprobó en el PDF, pág. 6: correcta |
| 5 | El PCAP de Vitoria (2026/CO_SSUM/0046) da el valor estimado como 44.628,09 € y, en el total de la misma tabla, 44.628,08 € | Errata de redondeo del propio pliego | Se usa 44.628,09 € (coincide con el feed y con el tipo de licitación) y se anota en la ficha |
| 6 | Una captura del HTML hecha con Edge desde PowerShell salía en blanco | La ruta con "Á" no estaba codificada en la URL `file:///` | El script usa `Path.as_uri()`, que la codifica (`%C3%81`). El PDF salió bien a la primera |
| 6 | En el PDF, los enlaces de la tabla de dudosas se partían en trozos ilegibles dentro de una columna estrecha | Las URL largas no caben en una celda | Las dudosas pasan a ser una lista con el enlace a todo el ancho |
| 4 | El PPT de 914787/26 (BIMcollab, AMB) lleva en la cabecera "Exp. 914778/2026", que es el número de otra licitación del mismo día (82 portátiles) | Error de copia del propio órgano en el documento | El contenido del PPT sí es de BIMcollab, así que es el documento correcto. Se anota para no confundirse |

## Contraste con el buscador oficial de la PLACSP (01-12, a mano en el navegador)
- Búsqueda: CPV 72000000 y 48000000, fecha de publicación del 24/11/2026 al 24/11/2026.
  - **Sin filtro de estado salen 213.** El buscador cuenta cualquier anuncio de ese día: adjudicaciones,
    formalizaciones, modificaciones, republicaciones… y seguramente también contratos menores.
  - **Con estado "Publicada" salen 46.** Para ver las licitaciones a las que todavía se puede presentar una oferta,
    hay que filtrar por estado.
- Lo mismo medido en el feed de la PLACSP (CPV 72/48, contando también los de los lotes): 117 licitaciones tienen
  algún anuncio fechado el 24-11 (42 adjudicaciones, 42 formalizaciones, 30 anuncios de licitación…), 156 tienen su
  última modificación ese día, y solo **21** se publicaron por primera vez ese día (nuestro criterio).
- De los 30 anuncios de licitación (`DOC_CN`) fechados el 24-11, 9 son republicaciones de licitaciones publicadas
  antes (del 18-10 al 23-11), y se excluyen bien.
- **Cruce uno a uno de las 46 "Publicada"** (Álvaro hizo capturas; Claude las transcribió y buscó cada expediente en los ZIP):
  - 35 están en nuestra lista de CPV 72/48: 19 de placsp y las 16 de agregadas.
  - 4 son republicaciones de la tabla de 9: 20261015-00373, CP00155/2026, DTC-445/2026 y 26/ANT/54046.
  - 7 no estaban en nuestra lista, pero las 7 están en los ZIP con la **primera publicación antes del 24-11**: 067-26
    (16-11), 1223/2026 (20-11), 2026/ETSAE0921/00001827E (06-11), CONTR 2026 0000164144 (23-11), 11/2026/PA (23-11),
    CON-2026-SE-0044 (03-11) y 2026/SP03032007/0000000707E (22-11). El 24-11 solo tuvieron una republicación, un
    documento nuevo (`DOC_CD`) o una modificación sin anuncio.
  - **Conclusión: la fecha del buscador es la de última modificación**, no la de primera publicación. 067-26 no tiene
    ningún anuncio con fecha 24-11 y sale igual. Ninguna licitación publicada por primera vez el 24-11 falta en
    nuestra lista.
  - De las nuestras, no salen en el buscador P4103400J-2026/000463-PCA (CPV de software solo dentro de los lotes;
    parece que el buscador solo mira el CPV general) y S-04790-2026 (motivo sin confirmar).
  - Error de lectura corregido: 2026/SP03032007/0000000707E (MENSADEF) no es la republicada
    2026/SP03032007/00000759E. Se parecen porque las publica el mismo órgano.
- Encontradas también en el buscador: 2026-065, 2026CONTRA000112 y 1126.1026R, entre otras.
- **Categoría aparte, "frontera de fecha" (decisión de Álvaro):** el resultado solo lleva licitaciones publicadas
  el 24-11. Las informáticas de menos de 70.000 € que el buscador muestra como del 24-11, pero que se publicaron
  antes, son casos extraordinarios: **no entran en el resultado ni se procesan en el paso 4**. Solo quedan
  documentadas aquí: 067-26 (10.500 €, 1.ª publicación el 16-11), 1223/2026 (33.057,85 €, 20-11),
  2026/ETSAE0921/00001827E (51.595 €, 06-11) y 26/ANT/54046 (34.500 € según la web, 13-11). CP00155/2026 (53.170 €)
  ni siquiera sería del tema: es un servicio de publicación de ofertas de empleo en un portal, no software.
- **Caso frontera de fecha:** DNA 412/2026 (mantenimiento de licencias SAP). Se publicó en el perfil el 23-11 y en
  el DOUE el 24-11. Con nuestro criterio es del 23-11, así que no entra en la lista.

## Resultado final (paso 6, 02-12)
- `src/build_result.py` junta las 12 fichas de `data/out/bloques/` y genera `data/out/resultado.csv` (una fila por
  licitación), `resultado.html` y `resultado.pdf` (28 páginas, impreso con Edge headless, sin dependencias nuevas).
- Orden: por fecha de cierre. Al final van un anexo con el art. 85 del RGLCAP (5 pliegos solo remiten a él) y las 3
  dudosas, solo con enlace y motivo (decisión de Álvaro: no tienen ficha completa).
- Ninguna ficha necesitó "No encontrado en el pliego": todos los datos aparecen en los pliegos. La fecha de cierre
  sale del anuncio oficial cuando el pliego solo da una regla, y la ficha lo dice.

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

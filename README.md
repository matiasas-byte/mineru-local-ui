# MinerU Local UI

Aplicacion local dockerizada para subir PDF, JPG, JPEG y PNG, procesarlos con MinerU de OpenDataLab y guardar salidas JSON/Markdown/texto en disco local.

## Requisitos

- Docker Desktop en Windows con WSL2 habilitado, o Docker Engine en Linux.
- Git opcional, solo si queres versionar el proyecto.
- Espacio libre suficiente para imagenes Docker, dependencias de MinerU y modelos.

MinerU puede tardar bastante en la primera ejecucion porque instala/prepara dependencias y puede descargar modelos. El backend usa `MINERU_BACKEND=pipeline` por defecto para priorizar CPU; puede ser lento en documentos grandes. GPU se puede agregar despues ajustando la imagen y el compose.

## Puertos

- Frontend: [http://localhost:3001](http://localhost:3001)
- Backend: [http://localhost:8001](http://localhost:8001)
- API base: [http://localhost:8001/api](http://localhost:8001/api)

## Crear carpeta

```powershell
mkdir C:\Mineru\Proyecto
cd C:\Mineru\Proyecto
```

## Levantar

```powershell
docker compose up -d --build
```

Despues abrir:

```text
http://localhost:3001
```

## Uso

1. Arrastra o selecciona uno o varios archivos PDF, JPG, JPEG o PNG.
2. Presiona `Procesar`.
3. La grilla muestra estado, progreso, mensaje, fecha de carga, duracion, paginas y caracteres extraidos.
4. Usa `Ver resultado` para abrir la vista avanzada con preview del original y tabs de resultados.
5. Usa los botones para descargar JSON, descargar Markdown o eliminar el job.

## Sprint 2

El Sprint 2 agrega seguimiento visual del procesamiento y una vista avanzada inspirada en MinerU WebUI.

La grilla principal ahora muestra:

- Estado y barra de progreso por archivo.
- Mensaje de progreso.
- Fecha de carga.
- Tiempo total de proceso.
- Caracteres extraidos y cantidad de paginas cuando esta disponible.

Estados posibles:

- `pending`: archivo creado, aun sin procesar.
- `queued`: archivo en cola.
- `processing`: procesamiento iniciado.
- `extracting`: MinerU esta ejecutando extraccion.
- `normalizing`: la app esta normalizando salidas.
- `completed`: resultado listo.
- `error`: fallo el procesamiento.

Si MinerU no expone progreso real, la app usa progreso estimado:

- 0% `pending`
- 10% `queued`
- 20% inicio de procesamiento
- 50% MinerU ejecutandose
- 75% normalizando salidas
- 90% generando preview y JSON
- 100% completado o error

El frontend consulta `GET /api/jobs` cada 2 segundos mientras existan jobs activos y detiene el polling cuando todos estan en `completed` o `error`.

La vista avanzada de resultado incluye:

- Preview del documento original.
- Apertura del original en una nueva pestana.
- Zoom basico.
- Tabs de `Markdown rendering`, `Markdown text`, `Plain text`, `JSON Content List` y `Tabla estructurada`.
- Render de Markdown con tablas GFM.
- Copia de texto/Markdown/JSON.
- Deteccion de tablas desde JSON o desde tablas Markdown.

## Sprint 3

El Sprint 3 agrega una capa posterior a MinerU para recibos de sueldo argentinos. No usa IA: primero aplica normalizacion de texto, regex tolerantes a OCR, parser de conceptos, validaciones matematicas y revision manual.

Archivos por job:

- `result.json`: salida general normalizada desde MinerU. No se sobrescribe con datos de recibo.
- `normalized_receipt.json`: JSON especifico de recibo de sueldo argentino.
- `normalized_receipt_review.json`: correccion manual guardada por el usuario.
- `validation_report.json`: reporte de validaciones, confianza y warnings.

La normalizacion intenta detectar:

- Empresa, CUIT, domicilio, caja jubilatoria y numero de inscripcion.
- Empleado, CUIL, legajo, categoria, seccion, ingreso y contratacion.
- Periodo, fechas de pago/deposito, banco, totales y neto.
- Conceptos liquidados con codigo, descripcion, unidad, haberes con/sin descuento y deducciones.
- Contribuciones patronales si aparecen en el texto.

La vista avanzada suma la pestana `Recibo normalizado`, con resumen, datos principales, tabla de conceptos, totales, advertencias y acciones para reprocesar, descargar/copiar JSON, editar y guardar correcciones.

### Confidence score

- `1.0`: patron claro y unico.
- `0.8`: hubo correccion menor de OCR.
- `0.6`: dato deducido por contexto.
- `0.4`: extraccion ambigua.
- `0.0`: no detectado.

El resumen muestra `receipt_confidence`, `field_confidence_avg` y `concepts_confidence_avg`.

### Validacion matematica

La validacion compara:

```text
total_with_discount + total_without_discount - total_deductions = net_amount
```

Estados:

- `ok`: diferencia menor a 1 peso.
- `warning`: diferencia menor a 100 pesos.
- `error`: diferencia mayor o igual a 100 pesos.
- `unknown`: faltan datos para calcular.

Los warnings quedan en `validation_report.json` y se muestran en la pestana `Recibo normalizado`.

## Donde quedan los datos

Todo queda bajo:

```text
C:\Mineru\Proyecto\data
```

Carpetas principales:

- `data/uploads`: archivos originales subidos.
- `data/outputs/<job_id>`: salidas de MinerU, `process.log`, `result.json`, `preview.txt` y Markdown si MinerU lo genera.
- `data/jobs.db`: base SQLite con metadatos y estados.

El JSON normalizado queda en:

```text
C:\Mineru\Proyecto\data\outputs\<job_id>\result.json
```

La duracion se muestra como tiempo total de proceso. Internamente el backend guarda `started_at`, `finished_at` y `duration_seconds` para calcularla, y copia esos datos al `result.json`.

## Ver logs

Logs del contenedor:

```powershell
docker compose logs -f mineru-backend
```

Logs por documento:

```text
C:\Mineru\Proyecto\data\outputs\<job_id>\process.log
```

## Detener

```powershell
docker compose down
```

## Borrar datos procesados

Detene los contenedores y elimina el contenido de:

```text
C:\Mineru\Proyecto\data
```

Luego volve a levantar:

```powershell
docker compose up -d --build
```

## Backend

Endpoints:

- `POST /api/upload`
- `GET /api/jobs`
- `GET /api/jobs/{job_id}`
- `GET /api/jobs/{job_id}/progress`
- `GET /api/jobs/{job_id}/original`
- `GET /api/jobs/{job_id}/preview`
- `GET /api/jobs/{job_id}/json`
- `GET /api/jobs/{job_id}/markdown`
- `GET /api/jobs/{job_id}/content-list`
- `GET /api/jobs/{job_id}/normalized`
- `GET /api/jobs/{job_id}/validation`
- `GET /api/jobs/{job_id}/accuracy`
- `POST /api/jobs/{job_id}/normalize`
- `PUT /api/jobs/{job_id}/normalized`
- `DELETE /api/jobs/{job_id}`

Estados:

- `pending`
- `queued`
- `processing`
- `extracting`
- `normalizing`
- `completed`
- `error`

Respuesta de progreso:

```json
{
  "job_id": "...",
  "status": "processing",
  "progress_percent": 50,
  "progress_message": "Procesando documento con MinerU...",
  "started_at": "...",
  "finished_at": null,
  "duration_seconds": null,
  "error_message": null
}
```

`result.json` final:

```json
{
  "job_id": "...",
  "filename": "...",
  "file_type": "pdf",
  "status": "completed",
  "started_at": "...",
  "finished_at": "...",
  "duration_seconds": 123,
  "text": "...",
  "markdown": "...",
  "pages": [],
  "tables": [],
  "content_list": [],
  "raw_outputs": []
}
```

`normalized_receipt.json` contiene:

```json
{
  "job_id": "...",
  "filename": "...",
  "document_type": "recibo_sueldo_argentina",
  "is_receipt": true,
  "receipt_confidence": 0.92,
  "company": {},
  "employee": {},
  "payroll": {},
  "concepts": [],
  "employer_contributions": {},
  "validation": {},
  "raw_sources": {}
}
```

Para reejecutar normalizacion:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8001/api/jobs/<job_id>/normalize
```

Para guardar una correccion manual, el frontend llama:

```text
PUT /api/jobs/<job_id>/normalized
```

Esto guarda `normalized_receipt_review.json` y no modifica `result.json`.

El comando ejecutado por job es:

```bash
mineru -p <input_path> -o <output_dir> -b pipeline
```

Podes cambiar el backend con:

```yaml
environment:
  MINERU_BACKEND: pipeline
```

## Frontend

El frontend usa React + Vite + TypeScript. En Docker se sirve con Nginx. La API se configura en build con:

```text
VITE_API_BASE_URL=http://localhost:8001/api
```

Para desarrollo local sin Docker:

```powershell
cd frontend
npm install
npm run dev
```

Para backend local sin Docker, instala dependencias Python y MinerU en un entorno virtual, define `DATA_DIR`, y ejecuta:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Notas

- No usa servicios externos ni claves API.
- El procesamiento corre localmente dentro del contenedor backend.
- La primera corrida puede ser lenta por descarga/preparacion de modelos.
- El modo CPU/pipeline es el punto de partida mas compatible.

# PDF-LEKTOR

REST API que recibe un archivo PDF y un **prompt** personalizado, extrae la información solicitada usando **Claude AI** y devuelve los datos en formato **JSON**.

Compatible con: páginas web, **Power Apps**, **Power Automate** y cualquier cliente HTTP.

---

## Arquitectura

```
PDF + Prompt  ──►  POST /api/v1/extract/  ──►  Claude AI  ──►  JSON
                                                              │
                                                              └─► storage/YYYY-MM-DD/<id>.json
```

---

## Inicio rápido

### 1. Configurar variables de entorno

```bash
cp .env.example .env
# Editar .env y colocar tu ANTHROPIC_API_KEY
```

### 2a. Con Docker (recomendado)

```bash
docker-compose up --build
```

### 2b. Sin Docker

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

La API queda disponible en `http://localhost:8000`
Documentación interactiva: `http://localhost:8000/docs`

---

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `POST` | `/api/v1/extract/` | Enviar PDF + prompt → obtener JSON |
| `GET`  | `/api/v1/extract/results` | Listar resultados almacenados |
| `GET`  | `/api/v1/extract/results/{id}` | Obtener un resultado por ID |
| `GET`  | `/health` | Estado del servicio |

---

## Uso desde cURL

```bash
curl -X POST http://localhost:8000/api/v1/extract/ \
  -H "Authorization: Bearer TU_TOKEN_SECRETO" \
  -F "file=@factura.pdf" \
  -F "prompt=Extrae: número de factura, fecha, monto total y nombre del proveedor." \
  -F "save_result=true"
```

### Respuesta de ejemplo

```json
{
  "id": "3f7a1b2c-...",
  "filename": "factura.pdf",
  "prompt": "Extrae: número de factura, fecha, monto total y nombre del proveedor.",
  "extracted_data": {
    "numero_factura": "F-2024-00123",
    "fecha": "2024-11-15",
    "monto_total": 4850.00,
    "proveedor": "Distribuidora ABC S.A."
  },
  "pages_processed": 2,
  "timestamp": "2024-11-15T14:30:00",
  "saved_to": "storage/2024-11-15/3f7a1b2c-....json"
}
```

---

## Uso desde Power Automate

1. Agregar acción **"HTTP"**.
2. Configurar:
   - **Método**: `POST`
   - **URI**: `https://tu-servidor/api/v1/extract/`
   - **Headers**:
     ```
     Authorization: Bearer TU_TOKEN_SECRETO
     ```
   - **Body** (tipo `multipart/form-data`):
     | Campo | Valor |
     |-------|-------|
     | `file` | Contenido binario del PDF |
     | `prompt` | `Extrae número de contrato y fecha de vencimiento.` |
     | `save_result` | `true` |
3. El paso siguiente recibe directamente el JSON con los datos extraídos.

---

## Uso desde Power Apps

```
// En una colección o variable de tipo texto
Set(
  varAPIUrl,
  "https://tu-servidor/api/v1/extract/"
);

// Llamada con el conector HTTP personalizado
Set(
  varResult,
  PDFLektorConector.ExtractPDF({
    file: varPDFBase64,
    prompt: "Extrae: nombre del cliente y número de póliza."
  })
);
```

> Para Power Apps se recomienda crear un **conector personalizado** importando el OpenAPI/Swagger disponible en `/openapi.json`.

---

## Ejemplos de prompts

| Caso de uso | Prompt |
|-------------|--------|
| Facturas | `Extrae: número de factura, fecha, subtotal, IVA, total y RFC del emisor. Devuelve los montos como números.` |
| Contratos | `Extrae: partes involucradas, fecha de inicio, fecha de vencimiento y valor del contrato.` |
| Currículums | `Extrae: nombre completo, correo electrónico, teléfono, último cargo y años de experiencia total.` |
| Reportes | `Resume los KPIs principales mencionados en el documento y devuélvelos como un array de objetos {kpi, valor, unidad}.` |
| Identificaciones | `Extrae: nombre, CURP, fecha de nacimiento y domicilio.` |

---

## Seguridad

- Configura `API_SECRET_TOKEN` en `.env` para proteger todos los endpoints con autenticación Bearer.
- Configura `ALLOWED_ORIGINS` para restringir CORS a los dominios de tu organización.
- El token se envía en el header: `Authorization: Bearer <token>`.

---

## Estructura del proyecto

```
PDF-LEKTOR/
├── app/
│   ├── main.py                  # FastAPI app, CORS, autenticación
│   ├── api/routes/
│   │   └── extract.py           # Endpoints HTTP
│   ├── services/
│   │   ├── pdf_service.py       # Extracción de texto del PDF
│   │   ├── ai_service.py        # Integración con Claude AI
│   │   └── storage_service.py   # Persistencia de resultados JSON
│   └── models/
│       └── schemas.py           # Modelos Pydantic
├── storage/                     # Resultados almacenados (git-ignorado)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## Variables de entorno

| Variable | Descripción | Default |
|----------|-------------|---------|
| `ANTHROPIC_API_KEY` | API key de Claude (requerida) | — |
| `CLAUDE_MODEL` | Modelo de Claude a usar | `claude-sonnet-4-6` |
| `API_SECRET_TOKEN` | Token Bearer para autenticación | *(sin auth)* |
| `STORAGE_DIR` | Directorio para guardar resultados | `storage` |
| `MAX_PDF_SIZE_MB` | Tamaño máximo del PDF en MB | `20` |
| `ALLOWED_ORIGINS` | Orígenes CORS separados por coma | `*` |

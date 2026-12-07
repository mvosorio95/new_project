# Pipeline de Prospección Comercial: Obras Activas en República Dominicana

Sistema modular en Python orientado a objetos para extraer proyectos inmobiliarios en fase **En construcción**, **En planos** o **Pre-venta**, cruzarlos con fideicomisos inmobiliarios vigentes y generar un libro Excel enriquecido para importación directa a CRM.

## Arquitectura del Proyecto

```text
python_pipeline/
├── __init__.py                    # Exportación de clases públicas
├── models.py                      # Dataclass ProyectoLead y normalización de estados
├── base_scraper.py                # Clase base abstracta BasePortalScraper + CheckpointManager (cada 25 leads)
├── drlistings_scraper.py          # Módulo 1: Scraper paginado y de detalle para DRListings RD
├── fiduciaria_popular_scraper.py  # Módulo 2: Scraper de fideicomisos vigentes en Fiduciaria Popular
├── crm_enrichment.py              # Módulo 3: Unificación Pandas, cruce, Prioridad_Venta y exportación .xlsx
├── main.py                        # Orquestador CLI ejecutable
└── requirements.txt               # Dependencias de Python
```

## Instalación

```bash
pip install -r python_pipeline/requirements.txt
playwright install chromium
```

## Ejecución

Desde la raíz del repositorio:

```bash
python -m python_pipeline.main
```

Opciones disponibles:
- `--max-paginas 5`: Limita la paginación en portales inmobiliarios.
- `--headed`: Abre Chromium visiblemente para inspeccionar navegación o resolver verificaciones interactivas.
- `--output-dir ./exportaciones`: Cambia la carpeta de salida del Excel y del checkpoint CSV.
- `--checkpoint-interval 25`: Ajusta cada cuántos proyectos se guarda el respaldo parcial en CSV.
- `--keep-checkpoint`: Mantiene el CSV temporal al finalizar.

## Salida Generada

Genera el archivo `Leads_Obras_Activas_RD_[FECHA_ACTUAL].xlsx` con dos pestañas:
1. **`Leads_CRM`**: Todos los proyectos unificados y deduplicados, incluyendo `Prioridad_Venta` (`ALTA`, `MEDIA`, `BAJA`) y `Termino_Busqueda_LinkedIn` (`Gerente de Compras <Nombre_Constructora>`).
2. **`Resumen_Constructoras`**: Agrupación por empresa constructora para asignación rápida al equipo comercial.

export function ArchitectureView() {
  const modules = [
    {
      index: '01.',
      title: 'Clase Base y Checkpoints',
      className: 'BasePortalScraper + CheckpointManager',
      source: 'python_pipeline/base_scraper.py',
      summary:
        'Provee ciclo de vida de Playwright (Chromium headless/headed), resolución segura de URLs con urllib.parse.urljoin, reintentos con backoff exponencial y parseo HTML con BeautifulSoup.',
      details: [
        'Bloqueo selectivo de fuentes/media para acelerar carga de listados.',
        'Guardado incremental en checkpoint_leads_rd.csv cada 25 proyectos extraídos.',
        'Recuperación automática de URLs ya procesadas al reiniciar tras caída de red.',
      ],
    },
    {
      index: '02.',
      title: 'Módulo 1 · Portales Inmobiliarios',
      className: 'DRListingsScraper(BasePortalScraper)',
      source: 'python_pipeline/drlistings_scraper.py',
      summary:
        'Rastrea todas las páginas de https://www.drlistings.com/es/proyectos/ filtrando exclusivamente proyectos En construcción, En planos o Pre-venta antes y después de visitar el detalle.',
      details: [
        'Extrae Nombre del Proyecto, Ubicación (Sector/Ciudad), Estado, Fecha Estimada de Entrega, Precio Desde y Constructora.',
        'Aislamiento por tarjeta con try/except individual para evitar que un HTML anómalo aborte la corrida.',
        'Paginación resiliente mediante selectores rel=next, enlaces numéricos y query params.',
      ],
    },
    {
      index: '03.',
      title: 'Módulo 2 · Fideicomisos Activos',
      className: 'FiduciariaPopularScraper(BasePortalScraper)',
      source: 'python_pipeline/fiduciaria_popular_scraper.py',
      summary:
        'Extrae fideicomisos inmobiliarios vigentes desde https://www.fiduciariapopular.do/Pages/proyectos.aspx capturando el componente SharePoint <c-projects-with-filters>.',
      details: [
        'Intercepta la respuesta JSON de /_api/web/lists/getbytitle(\'Pages\')/items para obtener Constructora, DP_Zona, DP_Estatus y contacto.',
        'Respaldo automático con BeautifulSoup sobre el DOM renderizado si la API no responde en el navegador.',
        'Filtra fideicomisos cerrados o liquidados manteniendo únicamente obras y desarrollos vigentes.',
      ],
    },
    {
      index: '04.',
      title: 'Módulo 3 · Cruce y Enriquecimiento CRM',
      className: 'LeadCRMEnricher',
      source: 'python_pipeline/crm_enrichment.py',
      summary:
        'Unifica ambos DataFrames en Pandas, normaliza nombres para fusionar proyectos presentes en portal y fiduciaria, y exporta a Leads_Obras_Activas_RD_[FECHA_ACTUAL].xlsx.',
      details: [
        'Prioridad_Venta: ALTA (En construcción), MEDIA (En planos / Pre-venta) y BAJA (Listo).',
        'Termino_Busqueda_LinkedIn: concatena "Gerente de Compras " + Nombre_Constructora.',
        'Libro Excel con dos hojas (Leads_CRM y Resumen_Constructoras), anchos ajustados y autofiltro.',
      ],
    },
  ];

  const schemaColumns = [
    { col: 'Nombre_Proyecto', origin: 'DRListings / Fiduciaria Popular', rule: 'Texto normalizado sin saltos de línea' },
    { col: 'Nombre_Constructora', origin: 'Ficha de detalle / Campo Constructora', rule: 'Fusionado entre fuentes si falta en una' },
    { col: 'Prioridad_Venta', origin: 'Columna calculada (Módulo 3)', rule: 'ALTA = En construcción · MEDIA = En planos · BAJA = Listo' },
    { col: 'Termino_Busqueda_LinkedIn', origin: 'Columna calculada (Módulo 3)', rule: '"Gerente de Compras " + Nombre_Constructora' },
    { col: 'Estado_Obra', origin: 'Portal / DP_Estatus', rule: 'Estandarizado a En construcción, En planos, Pre-venta o Listo' },
    { col: 'Ubicacion', origin: 'Sector/Ciudad o DP_Zona', rule: 'Ubicación geográfica en RD' },
    { col: 'Fecha_Entrega_Estimada', origin: 'Ficha técnica de proyecto', rule: 'Fecha o trimestre estimado' },
    { col: 'Precio_Desde', origin: 'Portal inmobiliario', rule: 'Moneda USD o DOP' },
    { col: 'Fiduciaria', origin: 'Módulo 2', rule: 'Fiduciaria Popular o N/A' },
    { col: 'URL_Proyecto', origin: 'urllib.parse.urljoin', rule: 'Clave única de deduplicación en checkpoint CSV' },
  ];

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Arquitectura del Pipeline y Flujo ETL
        </h1>
        <p className="mt-1 text-sm text-slate-600 max-w-3xl">
          Diseño orientado a objetos preparado para extender nuevos portales inmobiliarios dominicanos
          heredando de BasePortalScraper sin modificar el motor de cruce ni la exportación CRM.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {modules.map((mod) => (
          <article
            key={mod.index}
            className="bg-white border border-slate-200 rounded-xl p-6 flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between gap-4 text-xs text-slate-500">
                <span className="font-mono">{mod.source}</span>
                <span className="font-mono text-slate-700">{mod.className}</span>
              </div>
              <h2 className="mt-3 text-lg font-semibold text-slate-900">
                {mod.index} {mod.title}
              </h2>
              <p className="mt-2 text-sm text-slate-600 leading-relaxed">{mod.summary}</p>
              <ul className="mt-4 space-y-2 border-t border-slate-100 pt-4 text-xs text-slate-700">
                {mod.details.map((detail, i) => (
                  <li key={i} className="leading-relaxed">
                    • {detail}
                  </li>
                ))}
              </ul>
            </div>
          </article>
        ))}
      </div>

      <section className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Esquema de Salida CRM (Leads_Obras_Activas_RD_[FECHA_ACTUAL].xlsx)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Estructura exacta del DataFrame exportado en la hoja principal Leads_CRM.
            </p>
          </div>
          <span className="text-xs font-mono text-slate-500 tabular-nums shrink-0">
            {schemaColumns.length} columnas principales
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-medium">
                <th className="py-2.5 px-5">Columna Excel</th>
                <th className="py-2.5 px-5">Origen de Datos</th>
                <th className="py-2.5 px-5">Regla de Transformación</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {schemaColumns.map((row) => (
                <tr key={row.col} className="hover:bg-slate-50/70">
                  <td className="py-2.5 px-5 font-mono font-medium text-slate-900">{row.col}</td>
                  <td className="py-2.5 px-5 text-slate-600">{row.origin}</td>
                  <td className="py-2.5 px-5 text-slate-700">{row.rule}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="bg-white border border-slate-200 rounded-xl p-6">
        <h2 className="text-base font-semibold text-slate-900">
          Ejecución Local en Terminal
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Instala las dependencias de Python y los binarios de Chromium antes de lanzar la extracción:
        </p>
        <pre className="mt-3 p-4 rounded-lg bg-slate-950 text-slate-100 text-xs font-mono overflow-x-auto leading-6">
{`pip install -r python_pipeline/requirements.txt
playwright install chromium
python -m python_pipeline.main --output-dir ./exportaciones --checkpoint-interval 25`}
        </pre>
      </section>
    </div>
  );
}

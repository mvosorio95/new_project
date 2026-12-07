import initPy from '../../python_pipeline/__init__.py?raw';
import modelsPy from '../../python_pipeline/models.py?raw';
import baseScraperPy from '../../python_pipeline/base_scraper.py?raw';
import drlistingsPy from '../../python_pipeline/drlistings_scraper.py?raw';
import fiduciariaPy from '../../python_pipeline/fiduciaria_popular_scraper.py?raw';
import crmEnrichmentPy from '../../python_pipeline/crm_enrichment.py?raw';
import mainPy from '../../python_pipeline/main.py?raw';
import requirementsTxt from '../../python_pipeline/requirements.txt?raw';
import readmeMd from '../../python_pipeline/README.md?raw';

export interface PipelineFile {
  id: string;
  filename: string;
  zipPath: string;
  layer: string;
  summary: string;
  content: string;
  language: 'python' | 'text' | 'markdown';
}

export const PIPELINE_FILES: PipelineFile[] = [
  {
    id: 'main',
    filename: 'main.py',
    zipPath: 'python_pipeline/main.py',
    layer: 'Orquestador CLI',
    summary: 'Punto de entrada ejecutable que coordina los Módulos 1, 2 y 3 con gestión de checkpoints y logs.',
    content: mainPy,
    language: 'python',
  },
  {
    id: 'base_scraper',
    filename: 'base_scraper.py',
    zipPath: 'python_pipeline/base_scraper.py',
    layer: 'Clase Base y Checkpoints',
    summary: 'Clase abstracta BasePortalScraper con Playwright, BeautifulSoup, urllib.parse y CheckpointManager cada 25 registros.',
    content: baseScraperPy,
    language: 'python',
  },
  {
    id: 'drlistings_scraper',
    filename: 'drlistings_scraper.py',
    zipPath: 'python_pipeline/drlistings_scraper.py',
    layer: 'Módulo 1 · Portales',
    summary: 'Rastrea paginación y páginas de detalle en DRListings filtrando En construcción, En planos y Pre-venta.',
    content: drlistingsPy,
    language: 'python',
  },
  {
    id: 'fiduciaria_popular_scraper',
    filename: 'fiduciaria_popular_scraper.py',
    layer: 'Módulo 2 · Fideicomisos',
    zipPath: 'python_pipeline/fiduciaria_popular_scraper.py',
    summary: 'Extrae fideicomisos vigentes en Fiduciaria Popular interceptando la API SharePoint y parseando DOM con BeautifulSoup.',
    content: fiduciariaPy,
    language: 'python',
  },
  {
    id: 'crm_enrichment',
    filename: 'crm_enrichment.py',
    zipPath: 'python_pipeline/crm_enrichment.py',
    layer: 'Módulo 3 · CRM y Excel',
    summary: 'Unifica DataFrames con Pandas, cruza duplicados, calcula Prioridad_Venta y Termino_Busqueda_LinkedIn y exporta .xlsx.',
    content: crmEnrichmentPy,
    language: 'python',
  },
  {
    id: 'models',
    filename: 'models.py',
    zipPath: 'python_pipeline/models.py',
    layer: 'Modelos y Normalización',
    summary: 'Dataclass ProyectoLead y funciones de normalización textual sin acentos para estados y constructoras.',
    content: modelsPy,
    language: 'python',
  },
  {
    id: 'init',
    filename: '__init__.py',
    zipPath: 'python_pipeline/__init__.py',
    layer: 'Paquete Python',
    summary: 'Exporta las clases públicas del paquete python_pipeline.',
    content: initPy,
    language: 'python',
  },
  {
    id: 'requirements',
    filename: 'requirements.txt',
    zipPath: 'python_pipeline/requirements.txt',
    layer: 'Dependencias',
    summary: 'Especificación de versiones para playwright, beautifulsoup4, pandas y openpyxl.',
    content: requirementsTxt,
    language: 'text',
  },
  {
    id: 'readme',
    filename: 'README.md',
    zipPath: 'python_pipeline/README.md',
    layer: 'Documentación',
    summary: 'Guía de instalación, opciones de línea de comandos y estructura del libro Excel de salida.',
    content: readmeMd,
    language: 'markdown',
  },
];

// Implementación mínima estándar PKZIP (método Store sin compresión externa) para descargar el paquete completo
function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (let i = 0; i < bytes.length; i += 1) {
    crc ^= bytes[i];
    for (let j = 0; j < 8; j += 1) {
      const mask = -(crc & 1);
      crc = (crc >>> 1) ^ (0xedb88320 & mask);
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

export function buildPythonPackageZip(files: PipelineFile[]): Blob {
  const encoder = new TextEncoder();
  const localChunks: Uint8Array[] = [];
  const centralChunks: Uint8Array[] = [];
  let offset = 0;

  for (const file of files) {
    const nameBytes = encoder.encode(file.zipPath);
    const dataBytes = encoder.encode(file.content);
    const checksum = crc32(dataBytes);

    const localHeader = new ArrayBuffer(30 + nameBytes.length);
    const lv = new DataView(localHeader);
    lv.setUint32(0, 0x04034b50, true);
    lv.setUint16(4, 20, true);
    lv.setUint16(6, 0x0800, true);
    lv.setUint16(8, 0, true);
    lv.setUint16(10, 0, true);
    lv.setUint16(12, 0, true);
    lv.setUint32(14, checksum, true);
    lv.setUint32(18, dataBytes.length, true);
    lv.setUint32(22, dataBytes.length, true);
    lv.setUint16(26, nameBytes.length, true);
    lv.setUint16(28, 0, true);
    new Uint8Array(localHeader, 30).set(nameBytes);

    const localHeaderBytes = new Uint8Array(localHeader);
    localChunks.push(localHeaderBytes, dataBytes);

    const centralHeader = new ArrayBuffer(46 + nameBytes.length);
    const cv = new DataView(centralHeader);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(8, 0x0800, true);
    cv.setUint16(10, 0, true);
    cv.setUint16(12, 0, true);
    cv.setUint16(14, 0, true);
    cv.setUint32(16, checksum, true);
    cv.setUint32(20, dataBytes.length, true);
    cv.setUint32(24, dataBytes.length, true);
    cv.setUint16(28, nameBytes.length, true);
    cv.setUint16(30, 0, true);
    cv.setUint16(32, 0, true);
    cv.setUint16(34, 0, true);
    cv.setUint16(36, 0, true);
    cv.setUint32(38, 0, true);
    cv.setUint32(42, offset, true);
    new Uint8Array(centralHeader, 46).set(nameBytes);

    centralChunks.push(new Uint8Array(centralHeader));
    offset += localHeaderBytes.length + dataBytes.length;
  }

  let centralSize = 0;
  for (const chunk of centralChunks) {
    centralSize += chunk.length;
  }

  const endRecord = new ArrayBuffer(22);
  const ev = new DataView(endRecord);
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(4, 0, true);
  ev.setUint16(6, 0, true);
  ev.setUint16(8, files.length, true);
  ev.setUint16(10, files.length, true);
  ev.setUint32(12, centralSize, true);
  ev.setUint32(16, offset, true);
  ev.setUint16(20, 0, true);

  const endBytes = new Uint8Array(endRecord);
  const allParts = [...localChunks, ...centralChunks, endBytes];
  const totalBytes = allParts.reduce((acc, part) => acc + part.length, 0);
  const archiveBuffer = new ArrayBuffer(totalBytes);
  const archiveView = new Uint8Array(archiveBuffer);
  let cursor = 0;
  for (const part of allParts) {
    archiveView.set(part, cursor);
    cursor += part.length;
  }

  return new Blob([archiveBuffer], {
    type: 'application/zip',
  });
}

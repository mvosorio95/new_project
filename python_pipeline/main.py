"""Orquestador principal del pipeline de prospección comercial inmobiliaria en RD."""

from __future__ import annotations

import argparse
from datetime import datetime
import logging
import sys
from typing import Optional

from .base_scraper import CheckpointManager
from .crm_enrichment import LeadCRMEnricher
from .drlistings_scraper import DRListingsScraper
from .fiduciaria_popular_scraper import FiduciariaPopularScraper


def configurar_logging(verbose: bool = False) -> None:
    nivel = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=nivel,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def ejecutar_pipeline(
    max_paginas_portal: Optional[int] = None,
    headless: bool = True,
    directorio_salida: str = "output",
    checkpoint_csv: str = "output/checkpoint_leads_rd.csv",
    intervalo_checkpoint: int = 25,
    conservar_checkpoint: bool = False,
) -> str:
    """Ejecuta los 3 módulos del pipeline y retorna la ruta al archivo Excel generado."""
    logger = logging.getLogger("lead_pipeline_rd.main")
    fecha_actual = datetime.now().strftime("%Y-%m-%d")
    checkpoint = CheckpointManager(
        checkpoint_path=checkpoint_csv,
        intervalo=intervalo_checkpoint,
    )

    leads_portales = []
    leads_fiduciarias = []

    # Módulo 1: Scraping de Portales Inmobiliarios (DRListings RD)
    try:
        with DRListingsScraper(checkpoint_manager=checkpoint, headless=headless) as scraper_portal:
            leads_portales = scraper_portal.ejecutar(max_paginas=max_paginas_portal)
    except Exception as exc:
        logger.error("Error crítico en Módulo 1 (DRListings): %s", exc)

    # Módulo 2: Scraping de Fideicomisos Activos (Fiduciaria Popular)
    try:
        with FiduciariaPopularScraper(checkpoint_manager=checkpoint, headless=headless) as scraper_fid:
            leads_fiduciarias = scraper_fid.ejecutar()
    except Exception as exc:
        logger.error("Error crítico en Módulo 2 (Fiduciaria Popular): %s", exc)

    # Módulo 3: Cruce, Enriquecimiento CRM y Exportación Excel
    enriquecedor = LeadCRMEnricher()
    df_checkpoint = checkpoint.obtener_dataframe()
    df_final = enriquecedor.unificar_y_enriquecer(
        leads_portales=leads_portales,
        leads_fiduciarias=leads_fiduciarias,
        df_checkpoint=df_checkpoint,
    )

    ruta_excel = enriquecedor.exportar_excel(
        df=df_final,
        directorio_salida=directorio_salida,
        fecha_actual=fecha_actual,
    )

    if not df_final.empty and not conservar_checkpoint:
        checkpoint.limpiar_checkpoint()

    return ruta_excel


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pipeline de Lead Generation para obras activas en República Dominicana."
    )
    parser.add_argument(
        "--max-paginas",
        type=int,
        default=None,
        help="Límite opcional de páginas a recorrer en portales inmobiliarios.",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Ejecuta Chromium con interfaz gráfica visible (útil para depuración).",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        help="Directorio donde se guardará el Excel final y el checkpoint CSV.",
    )
    parser.add_argument(
        "--checkpoint-interval",
        type=int,
        default=25,
        help="Cantidad de proyectos entre cada guardado parcial en CSV (defecto: 25).",
    )
    parser.add_argument(
        "--keep-checkpoint",
        action="store_true",
        help="Conserva el CSV de checkpoint temporal después de exportar el Excel.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Activa logs detallados en consola.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    configurar_logging(verbose=args.verbose)
    ruta_generada = ejecutar_pipeline(
        max_paginas_portal=args.max_paginas,
        headless=not args.headed,
        directorio_salida=args.output_dir,
        checkpoint_csv=f"{args.output_dir}/checkpoint_leads_rd.csv",
        intervalo_checkpoint=args.checkpoint_interval,
        conservar_checkpoint=args.keep_checkpoint,
    )
    print(f"\nPipeline completado. Archivo CRM disponible en: {ruta_generada}")

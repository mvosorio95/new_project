"""Módulo 2: Scraper de fideicomisos inmobiliarios vigentes (Fiduciaria Popular)."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag
from playwright.sync_api import Response

from .base_scraper import BasePortalScraper, CheckpointManager
from .models import ProyectoLead, estandarizar_estado_obra, limpiar_espacios, normalizar_texto


logger = logging.getLogger("lead_pipeline_rd.fiduciaria_popular")


class FiduciariaPopularScraper(BasePortalScraper):
    """
    Extractor de fideicomisos inmobiliarios vigentes de Fiduciaria Popular RD.

    URL objetivo: https://www.fiduciariapopular.do/Pages/proyectos.aspx
    La página utiliza SharePoint + componente web `<c-projects-with-filters>` que consulta
    `/_api/web/lists/getbytitle('Pages')/items?...&Constructora&DP_Zona&DP_Estatus...`
    Este scraper combina la intercepción del payload JSON en Playwright con el parseo
    del DOM renderizado mediante BeautifulSoup para garantizar máxima resiliencia.
    """

    nombre_fuente = "Fiduciaria Popular"
    url_base = "https://www.fiduciariapopular.do/Pages/proyectos.aspx"
    nombre_fiduciaria = "Fiduciaria Popular"

    def __init__(
        self,
        checkpoint_manager: Optional[CheckpointManager] = None,
        headless: bool = True,
        timeout_ms: int = 40000,
    ) -> None:
        super().__init__(
            checkpoint_manager=checkpoint_manager,
            headless=headless,
            timeout_ms=timeout_ms,
        )

    @staticmethod
    def _limpiar_html_sharepoint(valor: Any) -> str:
        """Limpia fragmentos HTML incrustados en campos enriquecidos de SharePoint."""
        if valor is None:
            return ""
        texto_raw = str(valor)
        if "<" in texto_raw and ">" in texto_raw:
            soup = BeautifulSoup(texto_raw, "html.parser")
            return limpiar_espacios(soup.get_text(" ", strip=True))
        return limpiar_espacios(texto_raw)

    def _parsear_item_api(self, item: Dict[str, Any]) -> Optional[ProyectoLead]:
        """Transforma un registro JSON de la lista SharePoint de Fiduciaria Popular en ProyectoLead."""
        nombre = self._limpiar_html_sharepoint(
            item.get("DPTitle") or item.get("Title") or ""
        )
        if not nombre:
            return None

        constructora = self._limpiar_html_sharepoint(
            item.get("Constructora") or item.get("Promotora") or "No especificada"
        )
        ubicacion = self._limpiar_html_sharepoint(
            item.get("DP_Zona") or item.get("Zona") or "República Dominicana"
        )
        estatus_raw = self._limpiar_html_sharepoint(
            item.get("DP_Estatus") or item.get("Estatus") or "Fideicomiso Vigente"
        )
        tipo_fideicomiso = self._limpiar_html_sharepoint(
            item.get("DP_Tipo_Fideicomiso") or "Fideicomiso Inmobiliario"
        )
        telefono = self._limpiar_html_sharepoint(
            item.get("DP_Primer_Telefono") or item.get("DP_WhatsApp") or ""
        )
        correo = self._limpiar_html_sharepoint(item.get("DP_Correo") or "")

        # Construye URL del proyecto si existe slug o ruta relativa en SharePoint
        ruta_rel = (
            item.get("FileRef")
            or (item.get("FieldValuesAsHtml") or {}).get("FileRef")
            or item.get("DP_Web_Url")
            or ""
        )
        if isinstance(ruta_rel, dict):
            ruta_rel = ruta_rel.get("Url", "")
        url_proyecto = (
            urljoin("https://www.fiduciariapopular.do", str(ruta_rel))
            if ruta_rel
            else f"{self.url_base}#proyecto-{normalizar_texto(nombre).replace(' ', '-')}"
        )

        # Filtramos fideicomisos cerrados o inactivos si el campo lo indica explícitamente
        norm_estatus = normalizar_texto(estatus_raw)
        if any(inactivo in norm_estatus for inactivo in ("cerrado", "liquidado", "inactivo")):
            return None

        estado_std = estandarizar_estado_obra(estatus_raw)
        if estado_std == "No especificado" and estatus_raw:
            estado_std = estatus_raw

        return ProyectoLead(
            Nombre_Proyecto=nombre,
            Ubicacion=ubicacion,
            Estado_Obra=estado_std,
            Fecha_Entrega_Estimada="Consultar Fideicomiso",
            Precio_Desde="No especificado",
            Nombre_Constructora=constructora or "No especificada",
            Fiduciaria=self.nombre_fiduciaria,
            Tipo_Fideicomiso=tipo_fideicomiso,
            Fuente=self.nombre_fuente,
            URL_Proyecto=url_proyecto,
            Telefono_Contacto=telefono,
            Correo_Contacto=correo,
        )

    def _extraer_desde_dom(self, soup: BeautifulSoup) -> List[ProyectoLead]:
        """Extrae fideicomisos desde las tarjetas HTML renderizadas por Playwright si la API no fue interceptada."""
        leads: List[ProyectoLead] = []
        selectores_tarjetas = [
            "c-projects-with-filters .card",
            "c-projects-with-filters [class*='project']",
            ".project-card",
            ".card-proyecto",
            "div[class*='proyecto']",
        ]
        tarjetas: List[Tag] = []
        for sel in selectores_tarjetas:
            tarjetas = soup.select(sel)
            if tarjetas:
                break

        for idx, card in enumerate(tarjetas, start=1):
            try:
                nombre = self.extraer_texto_selector(
                    card,
                    ["h2", "h3", "h4", ".card-title", "[class*='title']"],
                )
                if not nombre:
                    continue

                texto = limpiar_espacios(card.get_text(" | ", strip=True))

                constructora = self.extraer_texto_selector(
                    card,
                    ["[class*='constructora']", "[class*='developer']", "[class*='promotora']"],
                )
                if not constructora:
                    match_c = re.search(
                        r"(?:Constructora|Promotora|Desarrolladora)\s*[:\-]\s*([^|\n]+)",
                        texto,
                        flags=re.IGNORECASE,
                    )
                    constructora = limpiar_espacios(match_c.group(1)) if match_c else "No especificada"

                ubicacion = self.extraer_texto_selector(
                    card,
                    ["[class*='zona']", "[class*='location']", "[class*='ubicacion']"],
                    defecto="República Dominicana",
                )
                estatus = self.extraer_texto_selector(
                    card,
                    ["[class*='estatus']", "[class*='status']", "[class*='estado']"],
                    defecto="En construcción",
                )

                enlace = card.select_one("a[href]")
                url_proyecto = (
                    self.resolver_url(enlace["href"], base=self.url_base)
                    if enlace and enlace.get("href")
                    else f"{self.url_base}#card-{idx}"
                )

                leads.append(
                    ProyectoLead(
                        Nombre_Proyecto=nombre,
                        Ubicacion=ubicacion,
                        Estado_Obra=estandarizar_estado_obra(estatus),
                        Fecha_Entrega_Estimada="Consultar Fideicomiso",
                        Precio_Desde="No especificado",
                        Nombre_Constructora=constructora,
                        Fiduciaria=self.nombre_fiduciaria,
                        Tipo_Fideicomiso="Fideicomiso Inmobiliario",
                        Fuente=self.nombre_fuente,
                        URL_Proyecto=url_proyecto,
                    )
                )
            except Exception as exc:
                logger.error("[%s] Error procesando tarjeta DOM #%d: %s", self.nombre_fuente, idx, exc)
                continue

        return leads

    def ejecutar(self, max_paginas: Optional[int] = None) -> List[ProyectoLead]:
        """Carga el portal de Fiduciaria Popular y extrae todos los fideicomisos vigentes."""
        logger.info("Iniciando scraping de fideicomisos en %s", self.url_base)
        page = self.nueva_pagina()
        items_api: List[Dict[str, Any]] = []

        def interceptar_respuesta(response: Response) -> None:
            try:
                if "_api/web/lists/getbytitle" in response.url and response.status == 200:
                    ctype = response.headers.get("content-type", "")
                    if "json" in ctype or "odata" in ctype:
                        payload = response.json()
                        # SharePoint REST OData v3/v4 devuelve `value` o `d.results`
                        registros = payload.get("value") or (payload.get("d") or {}).get("results") or []
                        if isinstance(registros, list):
                            items_api.extend(registros)
                            logger.info(
                                "[%s] Interceptados %d registros desde SharePoint REST API.",
                                self.nombre_fuente,
                                len(registros),
                            )
            except Exception as exc:
                logger.debug("[%s] Error leyendo respuesta JSON interceptada: %s", self.nombre_fuente, exc)

        page.on("response", interceptar_respuesta)

        try:
            if not self.navegar_con_reintento(
                page,
                self.url_base,
                wait_selector="c-projects-with-filters",
            ):
                logger.error("[%s] No se pudo cargar la página de fideicomisos.", self.nombre_fuente)
                return self.proyectos_extraidos

            # Espera breve adicional para hidratación del web component y scroll para disparar lazy loading
            page.wait_for_timeout(3000)
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(1500)

            leads_obtenidos: List[ProyectoLead] = []

            if items_api:
                for idx, raw_item in enumerate(items_api, start=1):
                    try:
                        lead = self._parsear_item_api(raw_item)
                        if lead:
                            leads_obtenidos.append(lead)
                    except Exception as exc:
                        logger.error(
                            "[%s] Error parseando ítem API #%d: %s",
                            self.nombre_fuente,
                            idx,
                            exc,
                        )
                        continue
            else:
                logger.info(
                    "[%s] Sin payload API interceptado; aplicando parseo DOM con BeautifulSoup.",
                    self.nombre_fuente,
                )
                soup = self.obtener_soup(page)
                leads_obtenidos = self._extraer_desde_dom(soup)

            for lead in leads_obtenidos:
                try:
                    if lead.URL_Proyecto in self.checkpoint.urls_procesadas:
                        continue
                    self.guardar_lead(lead)
                    logger.info(
                        "[%s] + Fideicomiso capturado: %s | %s | %s",
                        self.nombre_fuente,
                        lead.Nombre_Proyecto,
                        lead.Estado_Obra,
                        lead.Nombre_Constructora,
                    )
                except Exception as exc:
                    logger.error("[%s] Error registrando fideicomiso: %s", self.nombre_fuente, exc)
                    continue
        finally:
            self.checkpoint.guardar_parcial()
            page.close()

        logger.info(
            "[%s] Finalizado. Total fideicomisos vigentes extraídos: %d",
            self.nombre_fuente,
            len(self.proyectos_extraidos),
        )
        return self.proyectos_extraidos

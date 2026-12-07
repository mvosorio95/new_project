"""Módulo 1: Scraper de portales inmobiliarios dominicanos (DRListings Proyectos)."""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from bs4 import BeautifulSoup, Tag

from .base_scraper import BasePortalScraper, CheckpointManager
from .models import (
    ProyectoLead,
    es_estado_objetivo,
    estandarizar_estado_obra,
    limpiar_espacios,
    normalizar_texto,
)


logger = logging.getLogger("lead_pipeline_rd.drlistings")


class DRListingsScraper(BasePortalScraper):
    """
    Extractor de proyectos nuevos, en construcción, en planos o pre-venta en DRListings RD.

    URL objetivo: https://www.drlistings.com/es/proyectos/
    """

    nombre_fuente = "DRListings RD"
    url_base = "https://www.drlistings.com/es/proyectos/"

    # Selectores flexibles ordenados de más específico a genérico para resistir cambios menores de UI
    CARD_SELECTORS = [
        "article.property-item",
        "div.project-card",
        "div.listing-card",
        "article[class*='project']",
        "article[class*='property']",
        "div[class*='project-item']",
        "div[class*='property-card']",
        "main article",
    ]

    NEXT_PAGE_SELECTORS = [
        "a[rel='next']",
        "a.next",
        "li.next a",
        "a[aria-label*='Siguiente']",
        "a[aria-label*='Next']",
        ".pagination a:-soup-contains('Siguiente')",
        ".pagination a:-soup-contains('›')",
    ]

    def __init__(
        self,
        checkpoint_manager: Optional[CheckpointManager] = None,
        headless: bool = True,
        timeout_ms: int = 35000,
    ) -> None:
        super().__init__(
            checkpoint_manager=checkpoint_manager,
            headless=headless,
            timeout_ms=timeout_ms,
        )

    def _detectar_tarjetas(self, soup: BeautifulSoup) -> List[Tag]:
        """Localiza las tarjetas de proyecto dentro de una página de resultados."""
        for selector in self.CARD_SELECTORS:
            tarjetas = soup.select(selector)
            if tarjetas:
                return tarjetas

        # Respaldo heurístico: enlaces hacia /es/proyecto/ o /proyecto/
        enlaces_candidatos: List[Tag] = []
        vistos: Set[str] = set()
        for enlace in soup.select("a[href]"):
            href = enlace.get("href", "")
            if any(p in href for p in ("/es/proyecto", "/proyectos/", "/project/")) and href not in vistos:
                contenedor = enlace.find_parent(["article", "li", "div"])
                if contenedor and len(contenedor.get_text(strip=True)) > 20:
                    vistos.add(href)
                    enlaces_candidatos.append(contenedor)
        return enlaces_candidatos

    def _extraer_resumen_tarjeta(self, card: Tag, page_url: str) -> Optional[Dict[str, str]]:
        """
        Extrae URL, título preliminar y estado de obra desde una tarjeta de listado.
        Retorna None si el inmueble no corresponde a los estados objetivo.
        """
        enlace = card.select_one("a[href*='/proyecto'], a[href*='/project'], h2 a, h3 a, a[href]")
        if not enlace or not enlace.get("href"):
            return None

        url_detalle = self.resolver_url(enlace["href"], base=page_url)
        if not url_detalle or url_detalle.rstrip("/") == self.url_base.rstrip("/"):
            return None

        texto_completo_card = limpiar_espacios(card.get_text(" ", strip=True))
        estado_nodo = card.select_one(
            "[class*='status'], [class*='badge'], [class*='estado'], [class*='tag'], .label"
        )
        estado_preliminar = limpiar_espacios(
            estado_nodo.get_text(" ", strip=True) if estado_nodo else ""
        )

        # Verificamos el estado en la etiqueta o en el texto de la tarjeta
        candidato_estado = estado_preliminar or texto_completo_card
        if not es_estado_objetivo(candidato_estado):
            # Si la tarjeta no indica estado explícito, permitimos inspección de detalle sólo si menciona proyecto/entrega
            norm_card = normalizar_texto(texto_completo_card)
            if any(k in norm_card for k in ("listo para entrega", "entregado", "terminado", "reventa")):
                return None
            if not any(k in norm_card for k in ("construccion", "planos", "pre-venta", "preventa", "entrega")):
                return None

        titulo_nodo = card.select_one("h2, h3, h4, [class*='title'], [class*='name']")
        nombre_preliminar = limpiar_espacios(
            titulo_nodo.get_text(" ", strip=True) if titulo_nodo else enlace.get_text(" ", strip=True)
        )

        return {
            "url_detalle": url_detalle,
            "nombre_preliminar": nombre_preliminar,
            "estado_preliminar": estado_preliminar,
        }

    def _extraer_siguiente_pagina(self, soup: BeautifulSoup, current_url: str, pagina_actual: int) -> Optional[str]:
        """Obtiene la URL de la página siguiente mediante enlaces de paginación o query param."""
        for sel in self.NEXT_PAGE_SELECTORS:
            try:
                nodo = soup.select_one(sel)
            except Exception:
                nodo = None
            if nodo and nodo.get("href"):
                siguiente = self.resolver_url(nodo["href"], base=current_url)
                if siguiente and siguiente != current_url:
                    return siguiente

        # Búsqueda de enlaces numéricos ?page=N+1 o /page/N+1/
        siguiente_num = str(pagina_actual + 1)
        for a in soup.select(".pagination a[href], nav[aria-label*='pag'] a[href], a[href*='page=']"):
            href = a.get("href", "")
            texto = limpiar_espacios(a.get_text(strip=True))
            if texto == siguiente_num or f"page={siguiente_num}" in href or f"/page/{siguiente_num}" in href:
                siguiente = self.resolver_url(href, base=current_url)
                if siguiente and siguiente != current_url:
                    return siguiente

        # Fallback por parámetro de consulta si la página actual tuvo resultados pero no link explícito
        parsed = urlparse(current_url)
        qs = parse_qs(parsed.query)
        if "page" in qs:
            qs["page"] = [siguiente_num]
            nueva_query = urlencode(qs, doseq=True)
            return urlunparse(parsed._replace(query=nueva_query))
        return None

    def _parsear_pares_clave_valor(self, soup: BeautifulSoup) -> Dict[str, str]:
        """Extrae fichas técnicas (<dl>, tablas, <li> con ':') comunes en detalles de proyecto."""
        datos: Dict[str, str] = {}

        for dt in soup.select("dt"):
            dd = dt.find_next_sibling("dd")
            if dd:
                clave = normalizar_texto(dt.get_text(" ", strip=True)).rstrip(":")
                valor = limpiar_espacios(dd.get_text(" ", strip=True))
                if clave and valor:
                    datos[clave] = valor

        for tr in soup.select("table tr"):
            celdas = tr.select("th, td")
            if len(celdas) >= 2:
                clave = normalizar_texto(celdas[0].get_text(" ", strip=True)).rstrip(":")
                valor = limpiar_espacios(celdas[1].get_text(" ", strip=True))
                if clave and valor:
                    datos[clave] = valor

        for item in soup.select("li, div[class*='detail'], div[class*='feature'], div[class*='spec'], p"):
            texto = limpiar_espacios(item.get_text(" ", strip=True))
            if ":" in texto and len(texto) < 160:
                clave_raw, valor_raw = texto.split(":", 1)
                clave = normalizar_texto(clave_raw)
                valor = limpiar_espacios(valor_raw)
                if clave and valor and clave not in datos:
                    datos[clave] = valor

        return datos

    @staticmethod
    def _buscar_en_diccionario(diccionario: Dict[str, str], palabras_clave: Tuple[str, ...]) -> str:
        for clave, valor in diccionario.items():
            if any(pk in clave for pk in palabras_clave):
                return valor
        return ""

    def _extraer_detalle_proyecto(
        self,
        page,
        resumen: Dict[str, str],
    ) -> Optional[ProyectoLead]:
        """Visita la URL de detalle de un proyecto y extrae todos los campos requeridos."""
        url_detalle = resumen["url_detalle"]
        if not self.navegar_con_reintento(page, url_detalle, wait_selector="h1"):
            logger.warning("[%s] No se pudo cargar el detalle: %s", self.nombre_fuente, url_detalle)
            return None

        soup = self.obtener_soup(page)
        ficha = self._parsear_pares_clave_valor(soup)
        texto_pagina = limpiar_espacios(soup.get_text(" ", strip=True))

        nombre_proyecto = self.extraer_texto_selector(
            soup,
            ["h1", "[class*='project-title']", "[class*='listing-title']"],
            defecto=resumen.get("nombre_preliminar", "Proyecto sin nombre"),
        )

        ubicacion = (
            self.extraer_texto_selector(
                soup,
                [
                    "[class*='location']",
                    "[class*='address']",
                    "[class*='ubicacion']",
                    "[data-testid='location']",
                ],
            )
            or self._buscar_en_diccionario(ficha, ("ubicacion", "sector", "ciudad", "zona", "direccion"))
            or "República Dominicana"
        )

        estado_raw = (
            self._buscar_en_diccionario(ficha, ("estado", "estatus", "fase", "etapa"))
            or self.extraer_texto_selector(
                soup,
                ["[class*='status']", "[class*='estado']", "[class*='phase']"],
                defecto=resumen.get("estado_preliminar", ""),
            )
        )
        if not estado_raw:
            match_estado = re.search(
                r"(En\s+construcci[oó]n|En\s+planos|Pre-?venta)",
                texto_pagina,
                flags=re.IGNORECASE,
            )
            estado_raw = match_estado.group(1) if match_estado else ""

        # Confirmamos el filtro estricto de fase activa en el detalle
        if not es_estado_objetivo(estado_raw):
            logger.debug(
                "[%s] Proyecto omitido por estado '%s': %s",
                self.nombre_fuente,
                estado_raw,
                nombre_proyecto,
            )
            return None

        fecha_entrega = (
            self._buscar_en_diccionario(
                ficha, ("entrega", "fecha estimada", "fecha de entrega", "finalizacion")
            )
            or self.extraer_texto_selector(soup, ["[class*='delivery']", "[class*='entrega']"])
        )
        if not fecha_entrega:
            match_fecha = re.search(
                r"(?:Entrega|Estimada)\s*[:\-]?\s*([A-Za-zÁÉÍÓÚáéíóú0-9\s/\-]{4,30})",
                texto_pagina,
                flags=re.IGNORECASE,
            )
            fecha_entrega = limpiar_espacios(match_fecha.group(1)) if match_fecha else "No especificada"

        precio_desde = (
            self.extraer_texto_selector(
                soup,
                ["[class*='price']", "[class*='precio']", "[data-testid='price']"],
            )
            or self._buscar_en_diccionario(ficha, ("precio", "desde", "usd", "dop"))
        )
        if not precio_desde:
            match_precio = re.search(
                r"(?:Desde\s*)?((?:US\$|USD|RD\$|DOP)\s?[\d,\.]+)",
                texto_pagina,
                flags=re.IGNORECASE,
            )
            precio_desde = limpiar_espacios(match_precio.group(1)) if match_precio else "No especificado"

        constructora = (
            self._buscar_en_diccionario(
                ficha,
                ("constructora", "desarrolladora", "promotora", "developer", "constructor"),
            )
            or self.extraer_texto_selector(
                soup,
                [
                    "[class*='developer']",
                    "[class*='constructora']",
                    "[class*='builder']",
                    "[class*='promoter']",
                ],
            )
        )
        if not constructora:
            match_const = re.search(
                r"(?:Constructora|Desarrolladora|Promotora)\s*[:\-]\s*([A-ZÁÉÍÓÚÑ0-9][A-Za-zÁÉÍÓÚáéíóúÑñ0-9\s&.,\-]{2,70})",
                texto_pagina,
            )
            constructora = limpiar_espacios(match_const.group(1)) if match_const else "No especificada"

        telefono = self._buscar_en_diccionario(ficha, ("telefono", "tel", "whatsapp", "contacto"))
        correo = self._buscar_en_diccionario(ficha, ("correo", "email", "e-mail"))

        return ProyectoLead(
            Nombre_Proyecto=nombre_proyecto,
            Ubicacion=ubicacion,
            Estado_Obra=estandarizar_estado_obra(estado_raw),
            Fecha_Entrega_Estimada=fecha_entrega,
            Precio_Desde=precio_desde,
            Nombre_Constructora=constructora,
            Fiduciaria="N/A",
            Tipo_Fideicomiso="N/A",
            Fuente=self.nombre_fuente,
            URL_Proyecto=url_detalle,
            Telefono_Contacto=telefono,
            Correo_Contacto=correo,
        )

    def ejecutar(self, max_paginas: Optional[int] = None) -> List[ProyectoLead]:
        """Recorre todas las páginas de DRListings y extrae los proyectos activos filtrados."""
        logger.info("Iniciando scraping en %s (%s)", self.nombre_fuente, self.url_base)
        page_listado = self.nueva_pagina()
        page_detalle = self.nueva_pagina()

        url_actual: Optional[str] = self.url_base
        pagina_num = 1
        urls_visitadas_paginacion: Set[str] = set()

        try:
            while url_actual:
                if max_paginas and pagina_num > max_paginas:
                    logger.info("[%s] Límite de páginas alcanzado (%d).", self.nombre_fuente, max_paginas)
                    break
                if url_actual in urls_visitadas_paginacion:
                    break
                urls_visitadas_paginacion.add(url_actual)

                logger.info("[%s] Procesando página %d: %s", self.nombre_fuente, pagina_num, url_actual)
                if not self.navegar_con_reintento(page_listado, url_actual):
                    logger.error("[%s] Falló carga de página %d. Deteniendo paginación.", self.nombre_fuente, pagina_num)
                    break

                soup_listado = self.obtener_soup(page_listado)
                tarjetas = self._detectar_tarjetas(soup_listado)
                logger.info("[%s] %d tarjetas detectadas en página %d.", self.nombre_fuente, len(tarjetas), pagina_num)

                if not tarjetas:
                    break

                for idx, card in enumerate(tarjetas, start=1):
                    try:
                        resumen = self._extraer_resumen_tarjeta(card, url_actual)
                        if not resumen:
                            continue

                        url_det = resumen["url_detalle"]
                        if url_det in self.checkpoint.urls_procesadas:
                            logger.debug("[%s] Saltando URL ya en checkpoint: %s", self.nombre_fuente, url_det)
                            continue

                        lead = self._extraer_detalle_proyecto(page_detalle, resumen)
                        if lead:
                            self.guardar_lead(lead)
                            logger.info(
                                "[%s] + Lead capturado: %s | %s | %s",
                                self.nombre_fuente,
                                lead.Nombre_Proyecto,
                                lead.Estado_Obra,
                                lead.Nombre_Constructora,
                            )
                        self.pausa_humana()
                    except Exception as exc:
                        # Aislamiento por tarjeta: un error en un anuncio nunca aborta el pipeline
                        logger.error(
                            "[%s] Error procesando tarjeta #%d en página %d: %s",
                            self.nombre_fuente,
                            idx,
                            pagina_num,
                            exc,
                            exc_info=False,
                        )
                        continue

                url_actual = self._extraer_siguiente_pagina(soup_listado, url_actual, pagina_num)
                pagina_num += 1
                if url_actual:
                    self.pausa_humana()
        finally:
            self.checkpoint.guardar_parcial()
            page_listado.close()
            page_detalle.close()

        logger.info(
            "[%s] Finalizado. Total proyectos activos extraídos: %d",
            self.nombre_fuente,
            len(self.proyectos_extraidos),
        )
        return self.proyectos_extraidos

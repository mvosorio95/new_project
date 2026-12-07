"""Clase base extensible para scrapers de portales inmobiliarios y fiduciarias."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
import logging
import os
import random
import time
from typing import Dict, List, Optional, Set
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import pandas as pd
from playwright.sync_api import Browser, BrowserContext, Page, TimeoutError as PlaywrightTimeoutError, sync_playwright

from .models import ProyectoLead, limpiar_espacios


logger = logging.getLogger("lead_pipeline_rd")


class CheckpointManager:
    """Gestiona el guardado incremental cada N proyectos en un archivo CSV temporal."""

    def __init__(
        self,
        checkpoint_path: str = "checkpoint_leads_rd.csv",
        intervalo: int = 25,
    ) -> None:
        self.checkpoint_path = checkpoint_path
        self.intervalo = max(1, intervalo)
        self._registros: List[Dict[str, object]] = []
        self._urls_procesadas: Set[str] = set()
        self._cargar_si_existe()

    def _cargar_si_existe(self) -> None:
        """Recupera registros previos si existe un checkpoint de una corrida interrumpida."""
        if not os.path.exists(self.checkpoint_path):
            return
        try:
            df = pd.read_csv(self.checkpoint_path, dtype=str).fillna("")
            if not df.empty:
                self._registros = df.to_dict(orient="records")
                if "URL_Proyecto" in df.columns:
                    self._urls_procesadas = {
                        str(u).strip()
                        for u in df["URL_Proyecto"].tolist()
                        if str(u).strip()
                    }
                logger.info(
                    "Checkpoint recuperado desde %s (%d registros previos).",
                    self.checkpoint_path,
                    len(self._registros),
                )
        except Exception as exc:
            logger.warning(
                "No se pudo leer el checkpoint previo %s: %s",
                self.checkpoint_path,
                exc,
            )

    @property
    def urls_procesadas(self) -> Set[str]:
        return self._urls_procesadas

    @property
    def total_registros(self) -> int:
        return len(self._registros)

    def registrar(self, proyecto: ProyectoLead) -> None:
        """Agrega un proyecto y persiste el CSV automáticamente cada `intervalo` registros."""
        data = proyecto.to_dict()
        url = str(data.get("URL_Proyecto", "")).strip()
        if url and url in self._urls_procesadas:
            return
        self._registros.append(data)
        if url:
            self._urls_procesadas.add(url)

        if len(self._registros) % self.intervalo == 0:
            self.guardar_parcial()

    def guardar_parcial(self) -> None:
        """Escribe el estado acumulado en el CSV temporal de respaldo."""
        if not self._registros:
            return
        try:
            df = pd.DataFrame(self._registros)
            ruta_dir = os.path.dirname(self.checkpoint_path)
            if ruta_dir:
                os.makedirs(ruta_dir, exist_ok=True)
            df.to_csv(self.checkpoint_path, index=False, encoding="utf-8-sig")
            logger.info(
                "[Checkpoint] Guardado parcial: %d proyectos persistidos en %s",
                len(self._registros),
                self.checkpoint_path,
            )
        except Exception as exc:
            logger.error("Error guardando checkpoint CSV: %s", exc)

    def obtener_dataframe(self) -> pd.DataFrame:
        """Retorna un DataFrame con todos los registros acumulados."""
        if not self._registros:
            return pd.DataFrame()
        return pd.DataFrame(self._registros)

    def limpiar_checkpoint(self) -> None:
        """Elimina el CSV temporal tras finalizar exitosamente el pipeline."""
        if os.path.exists(self.checkpoint_path):
            try:
                os.remove(self.checkpoint_path)
                logger.info("Checkpoint temporal eliminado: %s", self.checkpoint_path)
            except OSError as exc:
                logger.warning("No se pudo eliminar checkpoint %s: %s", self.checkpoint_path, exc)


class BasePortalScraper(ABC):
    """
    Clase base abstracta para scrapers de portales inmobiliarios y fiduciarias en RD.

    Proporciona:
    - Ciclo de vida unificado de Playwright (Chromium headless/headed con headers realistas).
    - Parseo HTML con BeautifulSoup (`lxml` / `html.parser`).
    - Resolución segura de URLs mediante `urllib.parse.urljoin`.
    - Manejo resiliente de errores por tarjeta individual sin abortar el proceso global.
    - Integración directa con `CheckpointManager` cada 25 registros.
    """

    nombre_fuente: str = "PortalBase"
    url_base: str = ""

    def __init__(
        self,
        checkpoint_manager: Optional[CheckpointManager] = None,
        headless: bool = True,
        timeout_ms: int = 35000,
        max_reintentos: int = 3,
        pausa_entre_requests: tuple[float, float] = (1.0, 2.5),
    ) -> None:
        self.checkpoint = checkpoint_manager or CheckpointManager()
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.max_reintentos = max_reintentos
        self.pausa_entre_requests = pausa_entre_requests
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self.proyectos_extraidos: List[ProyectoLead] = []

    def __enter__(self) -> "BasePortalScraper":
        self.iniciar_navegador()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.cerrar_navegador()

    def iniciar_navegador(self) -> None:
        """Inicializa Playwright y configura un contexto con User-Agent de escritorio."""
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        self._context = self._browser.new_context(
            viewport={"width": 1366, "height": 900},
            locale="es-DO",
            timezone_id="America/Santo_Domingo",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/128.0.0.0 Safari/537.36"
            ),
        )
        # Evita cargar recursos pesados innecesarios (fuentes/videos) acelerando el rastreo
        self._context.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in {"media", "font"}
            else route.continue_(),
        )

    def cerrar_navegador(self) -> None:
        """Cierra ordenadamente contexto, navegador y sesión de Playwright."""
        try:
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception as exc:
            logger.debug("Error cerrando recursos de Playwright: %s", exc)

    def nueva_pagina(self) -> Page:
        if not self._context:
            self.iniciar_navegador()
        assert self._context is not None
        page = self._context.new_page()
        page.set_default_timeout(self.timeout_ms)
        return page

    def resolver_url(self, href: str, base: Optional[str] = None) -> str:
        """Construye URLs absolutas válidas usando urllib.parse.urljoin."""
        if not href:
            return ""
        href_limpio = href.strip()
        if href_limpio.startswith(("javascript:", "mailto:", "tel:", "#")):
            return ""
        url_abs = urljoin(base or self.url_base, href_limpio)
        parsed = urlparse(url_abs)
        if parsed.scheme not in {"http", "https"}:
            return ""
        return url_abs

    def navegar_con_reintento(
        self,
        page: Page,
        url: str,
        wait_selector: Optional[str] = None,
    ) -> bool:
        """Navega a una URL con backoff exponencial y espera opcional de selector."""
        for intento in range(1, self.max_reintentos + 1):
            try:
                response = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except PlaywrightTimeoutError:
                    # Muchos portales mantienen conexiones analytics abiertas; continuamos
                    pass

                if wait_selector:
                    try:
                        page.wait_for_selector(wait_selector, timeout=10000)
                    except PlaywrightTimeoutError:
                        logger.debug("Selector %s no apareció en %s", wait_selector, url)

                if response and response.status >= 400:
                    logger.warning(
                        "[%s] HTTP %s al acceder a %s (intento %d/%d)",
                        self.nombre_fuente,
                        response.status,
                        url,
                        intento,
                        self.max_reintentos,
                    )
                    if response.status in (403, 429, 503):
                        time.sleep(2.5 * intento)
                        continue
                return True
            except PlaywrightTimeoutError:
                logger.warning(
                    "[%s] Timeout en %s (intento %d/%d)",
                    self.nombre_fuente,
                    url,
                    intento,
                    self.max_reintentos,
                )
            except Exception as exc:
                logger.warning(
                    "[%s] Error de red en %s (intento %d/%d): %s",
                    self.nombre_fuente,
                    url,
                    intento,
                    self.max_reintentos,
                )
            time.sleep(1.5 * intento)
        return False

    def obtener_soup(self, page: Page) -> BeautifulSoup:
        """Extrae el HTML renderizado actual de Playwright hacia BeautifulSoup."""
        html = page.content()
        return BeautifulSoup(html, "html.parser")

    def pausa_humana(self) -> None:
        """Introduce una pausa aleatoria breve para no saturar el portal destino."""
        low, high = self.pausa_entre_requests
        time.sleep(random.uniform(low, high))

    def guardar_lead(self, lead: ProyectoLead) -> None:
        """Registra el lead en memoria y dispara el checkpoint automático cada 25 ítems."""
        lead.Fuente = lead.Fuente or self.nombre_fuente
        lead.Fecha_Extraccion = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.proyectos_extraidos.append(lead)
        self.checkpoint.registrar(lead)

    @staticmethod
    def extraer_texto_selector(soup: BeautifulSoup, selectores: List[str], defecto: str = "") -> str:
        """Prueba una lista priorizada de selectores CSS y retorna el primer texto no vacío."""
        for sel in selectores:
            nodo = soup.select_one(sel)
            if nodo:
                texto = limpiar_espacios(nodo.get_text(" ", strip=True))
                if texto:
                    return texto
        return defecto

    @abstractmethod
    def ejecutar(self, max_paginas: Optional[int] = None) -> List[ProyectoLead]:
        """Método principal que cada scraper concreto debe implementar."""
        raise NotImplementedError

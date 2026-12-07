export type PrioridadVenta = 'ALTA' | 'MEDIA' | 'BAJA';

export interface RawProjectInput {
  id: string;
  Nombre_Proyecto: string;
  Nombre_Constructora: string;
  Estado_Obra: string;
  Ubicacion: string;
  Fecha_Entrega_Estimada: string;
  Precio_Desde: string;
  Fiduciaria: string;
  Fuente: 'DRListings RD' | 'Fiduciaria Popular';
}

export interface EnrichedCrmLead {
  Nombre_Proyecto: string;
  Nombre_Constructora: string;
  Prioridad_Venta: PrioridadVenta;
  Termino_Busqueda_LinkedIn: string;
  Estado_Obra: string;
  Ubicacion: string;
  Fecha_Entrega_Estimada: string;
  Precio_Desde: string;
  Fiduciaria: string;
  Fuente: string;
}

export function normalizarTexto(texto: string): string {
  return texto
    .trim()
    .replace(/\s+/g, ' ')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

export function estandarizarEstadoObra(estado: string): string {
  const norm = normalizarTexto(estado);
  if (!norm) return 'No especificado';
  if (norm.includes('construccion') || norm.includes('obra') || norm.includes('ejecucion')) {
    return 'En construcción';
  }
  if (norm.includes('plano')) return 'En planos';
  if (norm.includes('pre-venta') || norm.includes('preventa')) return 'Pre-venta';
  if (
    norm.includes('listo') ||
    norm.includes('terminado') ||
    norm.includes('entregado') ||
    norm.includes('completado')
  ) {
    return 'Listo';
  }
  return estado.trim();
}

export function calcularPrioridadVenta(estadoObra: string): PrioridadVenta {
  const norm = normalizarTexto(estadoObra);
  if (norm.includes('construccion') || norm.includes('ejecucion') || norm.includes('obra')) {
    return 'ALTA';
  }
  if (norm.includes('plano') || norm.includes('pre-venta') || norm.includes('preventa')) {
    return 'MEDIA';
  }
  if (
    norm.includes('listo') ||
    norm.includes('terminado') ||
    norm.includes('entregado') ||
    norm.includes('completado')
  ) {
    return 'BAJA';
  }
  return 'MEDIA';
}

export function generarTerminoLinkedIn(nombreConstructora: string): string {
  const limpio = nombreConstructora.trim();
  const norm = normalizarTexto(limpio);
  if (!limpio || norm === 'no especificada' || norm === 'n/a' || norm === 'desconocida') {
    return 'Gerente de Compras Constructora República Dominicana';
  }
  return `Gerente de Compras ${limpio}`;
}

function esVacio(valor: string): boolean {
  const norm = normalizarTexto(valor);
  return norm === '' || norm === 'n/a' || norm === 'no especificado' || norm === 'no especificada' || norm === 'consultar fideicomiso';
}

export function unificarYEnriquecer(inputs: RawProjectInput[]): EnrichedCrmLead[] {
  const grupos = new Map<string, RawProjectInput[]>();

  for (const item of inputs) {
    const clave = normalizarTexto(item.Nombre_Proyecto);
    if (!clave) continue;
    const lista = grupos.get(clave) ?? [];
    lista.push(item);
    grupos.set(clave, lista);
  }

  const resultado: EnrichedCrmLead[] = [];

  for (const items of grupos.values()) {
    const base = { ...items[0] };
    let estado = estandarizarEstadoObra(base.Estado_Obra);
    const fuentes = [base.Fuente as string];

    for (let i = 1; i < items.length; i += 1) {
      const extra = items[i];
      if (!fuentes.includes(extra.Fuente)) {
        fuentes.push(extra.Fuente);
      }
      if (esVacio(base.Nombre_Constructora) && !esVacio(extra.Nombre_Constructora)) {
        base.Nombre_Constructora = extra.Nombre_Constructora;
      }
      if (esVacio(base.Ubicacion) && !esVacio(extra.Ubicacion)) {
        base.Ubicacion = extra.Ubicacion;
      }
      if (esVacio(base.Fecha_Entrega_Estimada) && !esVacio(extra.Fecha_Entrega_Estimada)) {
        base.Fecha_Entrega_Estimada = extra.Fecha_Entrega_Estimada;
      }
      if (esVacio(base.Precio_Desde) && !esVacio(extra.Precio_Desde)) {
        base.Precio_Desde = extra.Precio_Desde;
      }
      if (esVacio(base.Fiduciaria) && !esVacio(extra.Fiduciaria)) {
        base.Fiduciaria = extra.Fiduciaria;
      }
      const estadoExtra = estandarizarEstadoObra(extra.Estado_Obra);
      if (estado !== 'En construcción' && estadoExtra === 'En construcción') {
        estado = 'En construcción';
      }
    }

    const constructoraFinal = base.Nombre_Constructora.trim() || 'No especificada';
    resultado.push({
      Nombre_Proyecto: base.Nombre_Proyecto.trim(),
      Nombre_Constructora: constructoraFinal,
      Prioridad_Venta: calcularPrioridadVenta(estado),
      Termino_Busqueda_LinkedIn: generarTerminoLinkedIn(constructoraFinal),
      Estado_Obra: estado,
      Ubicacion: base.Ubicacion.trim() || 'República Dominicana',
      Fecha_Entrega_Estimada: base.Fecha_Entrega_Estimada.trim() || 'No especificada',
      Precio_Desde: base.Precio_Desde.trim() || 'No especificado',
      Fiduciaria: base.Fiduciaria.trim() || 'N/A',
      Fuente: fuentes.join(' + '),
    });
  }

  const orden: Record<PrioridadVenta, number> = { ALTA: 0, MEDIA: 1, BAJA: 2 };
  return resultado.sort((a, b) => orden[a.Prioridad_Venta] - orden[b.Prioridad_Venta]);
}

export function exportarLeadsCSV(leads: EnrichedCrmLead[]): string {
  const headers = [
    'Nombre_Proyecto',
    'Nombre_Constructora',
    'Prioridad_Venta',
    'Termino_Busqueda_LinkedIn',
    'Estado_Obra',
    'Ubicacion',
    'Fecha_Entrega_Estimada',
    'Precio_Desde',
    'Fiduciaria',
    'Fuente',
  ];

  const escapeCell = (val: string) => `"${String(val).replace(/"/g, '""')}"`;
  const rows = leads.map((lead) =>
    [
      lead.Nombre_Proyecto,
      lead.Nombre_Constructora,
      lead.Prioridad_Venta,
      lead.Termino_Busqueda_LinkedIn,
      lead.Estado_Obra,
      lead.Ubicacion,
      lead.Fecha_Entrega_Estimada,
      lead.Precio_Desde,
      lead.Fiduciaria,
      lead.Fuente,
    ]
      .map(escapeCell)
      .join(',')
  );

  return '\uFEFF' + [headers.join(','), ...rows].join('\n');
}

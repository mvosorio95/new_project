import { Download, Plus, RotateCcw, Search, Trash2 } from 'lucide-react';
import { FormEvent, useMemo, useState } from 'react';
import {
  EnrichedCrmLead,
  PrioridadVenta,
  RawProjectInput,
  exportarLeadsCSV,
  unificarYEnriquecer,
} from '../utils/crmRules';

const INITIAL_RULE_CASES: RawProjectInput[] = [
  {
    id: 'case-1',
    Nombre_Proyecto: 'Ejemplo A · Torre Residencial',
    Nombre_Constructora: 'Constructora Prueba Alpha',
    Estado_Obra: 'En construcción',
    Ubicacion: 'Piantini, Santo Domingo',
    Fecha_Entrega_Estimada: 'Q4 2027',
    Precio_Desde: 'USD 245,000',
    Fiduciaria: 'N/A',
    Fuente: 'DRListings RD',
  },
  {
    id: 'case-2',
    Nombre_Proyecto: 'Ejemplo A · Torre Residencial',
    Nombre_Constructora: 'Constructora Prueba Alpha',
    Estado_Obra: 'En construccion',
    Ubicacion: 'Santo Domingo',
    Fecha_Entrega_Estimada: 'Consultar Fideicomiso',
    Precio_Desde: 'No especificado',
    Fiduciaria: 'Fiduciaria Popular',
    Fuente: 'Fiduciaria Popular',
  },
  {
    id: 'case-3',
    Nombre_Proyecto: 'Ejemplo B · Residencial Costero',
    Nombre_Constructora: 'Desarrolladora Beta SRL',
    Estado_Obra: 'En planos',
    Ubicacion: 'Bávaro, Punta Cana',
    Fecha_Entrega_Estimada: '2028',
    Precio_Desde: 'USD 135,000',
    Fiduciaria: 'N/A',
    Fuente: 'DRListings RD',
  },
  {
    id: 'case-4',
    Nombre_Proyecto: 'Ejemplo C · Plaza Comercial',
    Nombre_Constructora: 'Grupo Constructor Gamma',
    Estado_Obra: 'Listo para entrega',
    Ubicacion: 'Santiago de los Caballeros',
    Fecha_Entrega_Estimada: 'Inmediata',
    Precio_Desde: 'RD$ 12,500,000',
    Fiduciaria: 'Fiduciaria Popular',
    Fuente: 'Fiduciaria Popular',
  },
];

export function CrmRulesTesterView() {
  const [rawInputs, setRawInputs] = useState<RawProjectInput[]>(INITIAL_RULE_CASES);
  const [searchQuery, setSearchQuery] = useState('');
  const [priorityFilter, setPriorityFilter] = useState<'TODAS' | PrioridadVenta>('TODAS');

  const [nombreProyecto, setNombreProyecto] = useState('');
  const [constructora, setConstructora] = useState('');
  const [estadoObra, setEstadoObra] = useState('En construcción');
  const [ubicacion, setUbicacion] = useState('Naco, Santo Domingo');
  const [fuente, setFuente] = useState<'DRListings RD' | 'Fiduciaria Popular'>('DRListings RD');

  const enrichedLeads: EnrichedCrmLead[] = useMemo(
    () => unificarYEnriquecer(rawInputs),
    [rawInputs]
  );

  const filteredLeads = useMemo(() => {
    return enrichedLeads.filter((lead) => {
      const matchesPriority =
        priorityFilter === 'TODAS' || lead.Prioridad_Venta === priorityFilter;
      const q = searchQuery.trim().toLowerCase();
      const matchesQuery =
        !q ||
        lead.Nombre_Proyecto.toLowerCase().includes(q) ||
        lead.Nombre_Constructora.toLowerCase().includes(q) ||
        lead.Ubicacion.toLowerCase().includes(q);
      return matchesPriority && matchesQuery;
    });
  }, [enrichedLeads, priorityFilter, searchQuery]);

  const handleAddCase = (e: FormEvent) => {
    e.preventDefault();
    if (!nombreProyecto.trim()) return;
    const nuevo: RawProjectInput = {
      id: `case-${Date.now()}`,
      Nombre_Proyecto: nombreProyecto.trim(),
      Nombre_Constructora: constructora.trim() || 'No especificada',
      Estado_Obra: estadoObra,
      Ubicacion: ubicacion.trim() || 'República Dominicana',
      Fecha_Entrega_Estimada: '2027',
      Precio_Desde: fuente === 'DRListings RD' ? 'USD 180,000' : 'No especificado',
      Fiduciaria: fuente === 'Fiduciaria Popular' ? 'Fiduciaria Popular' : 'N/A',
      Fuente: fuente,
    };
    setRawInputs((prev) => [...prev, nuevo]);
    setNombreProyecto('');
    setConstructora('');
  };

  const handleExportCSV = () => {
    const csv = exportarLeadsCSV(filteredLeads);
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const fecha = new Date().toISOString().slice(0, 10);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Validacion_Reglas_CRM_${fecha}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const renderPriorityLabel = (priority: PrioridadVenta) => {
    if (priority === 'ALTA') {
      return <span className="font-mono font-semibold text-emerald-700">ALTA</span>;
    }
    if (priority === 'MEDIA') {
      return <span className="font-mono font-semibold text-amber-700">MEDIA</span>;
    }
    return <span className="font-mono font-semibold text-slate-500">BAJA</span>;
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Validador Interactivo de Reglas CRM
          </h1>
          <p className="mt-1 text-sm text-slate-600 max-w-3xl">
            Banco de pruebas local que replica la lógica de Módulo 3 (crm_enrichment.py).
            Agrega filas de prueba de ambas fuentes para verificar cruce por nombre, asignación de
            Prioridad_Venta y generación de Termino_Busqueda_LinkedIn.
          </p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => setRawInputs(INITIAL_RULE_CASES)}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0"
          >
            <RotateCcw className="w-3.5 h-3.5 text-slate-500" />
            <span>Restaurar casos</span>
          </button>
          <button
            type="button"
            onClick={() => setRawInputs([])}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors whitespace-nowrap shrink-0"
          >
            <Trash2 className="w-3.5 h-3.5 text-slate-500" />
            <span>Limpiar tabla</span>
          </button>
        </div>
      </div>

      <form
        onSubmit={handleAddCase}
        className="bg-white border border-slate-200 rounded-xl p-5 grid grid-cols-1 md:grid-cols-6 gap-3 items-end"
      >
        <div className="md:col-span-2">
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Nombre del Proyecto (prueba cruce usando mismo nombre)
          </label>
          <input
            type="text"
            value={nombreProyecto}
            onChange={(e) => setNombreProyecto(e.target.value)}
            placeholder="Ej. Ejemplo A · Torre Residencial"
            className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-600"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Constructora
          </label>
          <input
            type="text"
            value={constructora}
            onChange={(e) => setConstructora(e.target.value)}
            placeholder="Ej. Constructora Delta"
            className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-600"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Ubicación
          </label>
          <input
            type="text"
            value={ubicacion}
            onChange={(e) => setUbicacion(e.target.value)}
            placeholder="Naco, Santo Domingo"
            className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-600"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Estado de la Obra
          </label>
          <select
            value={estadoObra}
            onChange={(e) => setEstadoObra(e.target.value)}
            className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <option value="En construcción">En construcción</option>
            <option value="En planos">En planos</option>
            <option value="Pre-venta">Pre-venta</option>
            <option value="Listo">Listo</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Origen Simulado
          </label>
          <select
            value={fuente}
            onChange={(e) => setFuente(e.target.value as 'DRListings RD' | 'Fiduciaria Popular')}
            className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <option value="DRListings RD">DRListings RD</option>
            <option value="Fiduciaria Popular">Fiduciaria Popular</option>
          </select>
        </div>
        <div className="md:col-span-6 flex justify-end">
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-slate-900 rounded-lg hover:bg-slate-800 transition-colors whitespace-nowrap shrink-0"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Agregar entrada</span>
          </button>
        </div>
      </form>

      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filtrar proyecto o constructora..."
                className="pl-8 pr-3 py-1.5 text-xs border border-slate-200 rounded-lg w-64 focus:outline-none focus:ring-2 focus:ring-blue-600"
              />
            </div>

            <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-lg">
              {(['TODAS', 'ALTA', 'MEDIA', 'BAJA'] as const).map((prio) => (
                <button
                  key={prio}
                  type="button"
                  onClick={() => setPriorityFilter(prio)}
                  className={`px-2.5 py-1 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                    priorityFilter === prio
                      ? 'bg-white text-slate-900 shadow-sm'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {prio}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-4">
            <span className="text-xs text-slate-500 font-mono tabular-nums">
              {rawInputs.length} entradas crudas · {filteredLeads.length} leads unificados
            </span>
            <button
              type="button"
              onClick={handleExportCSV}
              disabled={filteredLeads.length === 0}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 disabled:opacity-40 transition-colors whitespace-nowrap shrink-0"
            >
              <Download className="w-3.5 h-3.5 text-slate-500" />
              <span>Exportar CSV prueba</span>
            </button>
          </div>
        </div>

        {filteredLeads.length === 0 ? (
          <div className="p-12 text-center">
            <p className="text-sm font-medium text-slate-900">
              No hay filas en la tabla de validación
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Agrega una entrada arriba o restaura los casos de prueba para comprobar el cruce de fuentes.
            </p>
            <button
              type="button"
              onClick={() => {
                setRawInputs(INITIAL_RULE_CASES);
                setPriorityFilter('TODAS');
                setSearchQuery('');
              }}
              className="mt-4 inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-slate-900 rounded-lg hover:bg-slate-800 transition-colors"
            >
              Cargar casos de prueba
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-medium">
                  <th className="py-2.5 px-4">Prioridad_Venta</th>
                  <th className="py-2.5 px-4">Nombre_Proyecto</th>
                  <th className="py-2.5 px-4">Nombre_Constructora</th>
                  <th className="py-2.5 px-4">Estado_Obra</th>
                  <th className="py-2.5 px-4">Fiduciaria</th>
                  <th className="py-2.5 px-4">Fuente Unificada</th>
                  <th className="py-2.5 px-4">Termino_Busqueda_LinkedIn</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredLeads.map((lead, idx) => (
                  <tr key={`${lead.Nombre_Proyecto}-${idx}`} className="hover:bg-slate-50/80">
                    <td className="py-2.5 px-4 whitespace-nowrap">
                      {renderPriorityLabel(lead.Prioridad_Venta)}
                    </td>
                    <td className="py-2.5 px-4 font-medium text-slate-900">
                      {lead.Nombre_Proyecto}
                    </td>
                    <td className="py-2.5 px-4 text-slate-700">{lead.Nombre_Constructora}</td>
                    <td className="py-2.5 px-4 text-slate-700 whitespace-nowrap">
                      {lead.Estado_Obra}
                    </td>
                    <td className="py-2.5 px-4 text-slate-600 whitespace-nowrap">
                      {lead.Fiduciaria}
                    </td>
                    <td className="py-2.5 px-4 text-slate-600">{lead.Fuente}</td>
                    <td className="py-2.5 px-4 font-mono text-slate-700">
                      {lead.Termino_Busqueda_LinkedIn}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

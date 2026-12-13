// Tipos de POST /co/supersociedades/companies-search/v1 (ver CROMA.md).

export type Macrosector =
  | 'any'
  | 'agropecuario'
  | 'minero'
  | 'manufactura'
  | 'construccion'
  | 'comercio'
  | 'servicios'
  | 'transporte';

export interface BusquedaEmpresas {
  query?: string;
  department?: string;
  macrosector?: Macrosector;
  fiscal_year?: number;
  page: number;
  per_page: number;
}

/** Un reporte financiero de una empresa. Montos en miles de COP. */
export interface Empresa {
  id: string;
  filing_id: string | null;
  document_number: string;
  name: string;
  fiscal_year: number;
  cutoff_date: string | null;
  ciiu_code: string | null;
  sector: string | null;
  macrosector: string | null;
  department: string | null;
  city: string | null;
  supervision_status: string | null;
  revenue: number | null;
  net_income: number | null;
  total_assets: number | null;
}

/** Sobre de paginación común a los endpoints dataset de Croma. */
export interface PaginaCroma<T> {
  as_of: string;
  results: T[];
  count: number;
  page: number;
  per_page: number;
  total: number;
  total_is_exact: boolean;
  total_pages: number;
}

export interface RespuestaCroma<T> {
  data: T;
}

export interface ErrorCroma {
  error: {
    type: string;
    code: string;
    message: string;
    param?: string;
  };
}

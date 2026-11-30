export const brl = (v?: number | null) =>
  v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 2 })
export const num = (v?: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR'))
export const pct = (v?: number | null) => (v == null ? '—' : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`)
export const NOME_FUNIL: Record<string, string> = { casa: 'Casa', mercado: 'Mercado', acai: 'Mercado', perfume: 'Perfume', vip: 'VIP', bebe: 'Bebê' }
export const COR_FUNIL: Record<string, string> = { casa: '#0f9f73', mercado: '#4f5bd5', acai: '#4f5bd5', perfume: '#d4891c' }
export function diaHoje() {
  return new Date(Date.now() - 3 * 3600_000).toISOString().slice(0, 10)
}

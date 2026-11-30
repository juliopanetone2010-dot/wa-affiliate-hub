/** Barra horizontal simples para rankings (valor + rótulo sempre visíveis). */
export default function BarraH({ itens, cor: _cor = '#0f9f73', moeda = false }: {
  itens: { rotulo: React.ReactNode; valor: number; extra?: React.ReactNode }[]; cor?: string; moeda?: boolean
}) {
  const fmt = (v: number) => (moeda ? v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) : v.toLocaleString('pt-BR'))
  const max = Math.max(1, ...itens.map((i) => i.valor))
  return (
    <ul className="space-y-2.5">
      {itens.map((i, k) => (
        <li key={k} title={fmt(i.valor)}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-[13px]">
            <span className="truncate">{i.rotulo}</span>
            <span className="num shrink-0 font-semibold">{fmt(i.valor)}{i.extra}</span>
          </div>
          <div className="h-2.5 rounded-full bg-fundo">
            <div className={`h-2.5 rounded-full ${k === 0 ? 'bg-noite' : 'bg-lima'}`} style={{ width: `${Math.max(2, (i.valor / max) * 100)}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

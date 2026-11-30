/** Barra horizontal simples para rankings (valor + rótulo sempre visíveis). */
export default function BarraH({ itens, cor = '#0f9f73', fmt = (v: number) => v.toLocaleString('pt-BR') }: {
  itens: { rotulo: React.ReactNode; valor: number; extra?: React.ReactNode }[]; cor?: string; fmt?: (v: number) => string
}) {
  const max = Math.max(1, ...itens.map((i) => i.valor))
  return (
    <ul className="space-y-2.5">
      {itens.map((i, k) => (
        <li key={k} title={`${fmt(i.valor)}`}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-[13px]">
            <span className="truncate">{i.rotulo}</span>
            <span className="num shrink-0 font-semibold">{fmt(i.valor)}{i.extra}</span>
          </div>
          <div className="h-2 rounded-full bg-fundo">
            <div className="h-2 rounded-full" style={{ width: `${Math.max(2, (i.valor / max) * 100)}%`, background: cor }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

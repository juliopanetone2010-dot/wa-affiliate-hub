'use client'
import { useState } from 'react'

type Serie = { chave: string; nome: string; cor: string }

function Legenda({ series }: { series: Serie[] }) {
  if (series.length < 2) return null
  return (
    <div className="mb-3 flex flex-wrap gap-4 text-xs text-apagado">
      {series.map((s) => (
        <span key={s.chave} className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-[3px]" style={{ background: s.cor }} />
          {s.nome}
        </span>
      ))}
    </div>
  )
}

/** Barras verticais empilhadas com tooltip por coluna. */
export function Barras({ dados, x, series, altura = 200, moeda = false, destaque = false }: {
  dados: Record<string, any>[]; x: string; series: Serie[]; altura?: number; moeda?: boolean; destaque?: boolean
}) {
  const [foco, setFoco] = useState<number | null>(null)
  destaque = destaque || series.length === 1
  const fmt = (v: number) => (moeda ? v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) : v.toLocaleString('pt-BR'))
  const totais = dados.map((d) => series.reduce((s, k) => s + (Number(d[k.chave]) || 0), 0))
  const iMax = totais.indexOf(Math.max(...totais))
  const max = Math.max(1, ...totais)
  const passo = max <= 5 ? 1 : Math.ceil(max / 4 / 5) * 5
  const topo = Math.ceil(max / passo) * passo
  const linhas = Array.from({ length: Math.floor(topo / passo) + 1 }, (_, i) => i * passo)
  return (
    <div>
      <Legenda series={series} />
      <div className="relative flex" style={{ height: altura }}>
        <div className="num relative w-8 shrink-0 text-[10px] text-apagado">
          {linhas.map((l) => (
            <span key={l} className="absolute right-2 -translate-y-1/2" style={{ bottom: `${(l / topo) * 100}%`, transform: 'translateY(50%)' }}>{l}</span>
          ))}
        </div>
        <div className="relative flex-1">
          {linhas.map((l) => (
            <div key={l} className="absolute inset-x-0 border-t border-dotted border-[#c9cbd1]" style={{ bottom: `${(l / topo) * 100}%` }} />
          ))}
          <div className="absolute inset-0 flex items-end gap-[3px]">
            {dados.map((d, i) => (
              <div key={i} className="relative flex h-full flex-1 cursor-default flex-col justify-end" onMouseEnter={() => setFoco(i)} onMouseLeave={() => setFoco(null)}>
                {foco === i && <div className="absolute inset-0 rounded-md bg-fundo" />}
                <div className={`relative mx-auto flex w-full ${destaque ? 'max-w-[48px]' : 'max-w-[26px]'} flex-col-reverse gap-[2px]`} style={{ height: `${(totais[i] / topo) * 100}%` }}>
                  {series.map((s, si) => {
                    const v = Number(d[s.chave]) || 0
                    if (!v) return null
                    const ultimo = series.slice(si + 1).every((o) => !(Number(d[o.chave]) || 0))
                    const pico = destaque && i === iMax
                    const cor = destaque ? (pico ? '#ffffff' : '#d9dbe0') : s.cor
                    return <div key={s.chave} className={pico ? 'hachura border border-noite/70' : ''} style={{ flexGrow: v, backgroundColor: cor, borderRadius: ultimo ? (destaque ? '14px 14px 4px 4px' : '6px 6px 0 0') : 0, minHeight: 2 }} />
                  })}
                  {destaque && i === iMax && totais[i] > 0 && foco !== i && (
                    <span className="absolute -top-8 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-lima px-2.5 py-1 text-[11px] font-bold text-noite">{d[x]} · {fmt(totais[i])}</span>
                  )}
                </div>
                {foco === i && (
                  <div className="pointer-events-none absolute bottom-full left-1/2 z-20 mb-2 min-w-[130px] -translate-x-1/2 rounded-xl bg-tinta px-3 py-2 text-xs text-white shadow-lg">
                    <div className="mb-1 font-semibold">{d[x]}</div>
                    {series.map((s) => (
                      <div key={s.chave} className="flex items-center justify-between gap-3">
                        <span className="inline-flex items-center gap-1.5 text-slate-300"><span className="h-2 w-2 rounded-sm" style={{ background: s.cor }} />{s.nome}</span>
                        <span className="num font-semibold">{fmt(Number(d[s.chave]) || 0)}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="ml-8 mt-2 flex gap-[3px] text-[10px] text-apagado">
        {dados.map((d, i) => (
          <div key={i} className="flex-1 text-center">{dados.length > 16 && i % 3 !== 0 ? '' : d[x]}</div>
        ))}
      </div>
    </div>
  )
}

/** Linhas no tempo: pontos [epoch, valor]. Crosshair com tooltip. */
export function Linhas({ series, altura = 220 }: { series: { nome: string; cor: string; pontos: [number, number][] }[]; altura?: number }) {
  const [foco, setFoco] = useState<number | null>(null)
  const todos = series.flatMap((s) => s.pontos)
  if (!todos.length) return <div className="py-10 text-center text-sm text-apagado">Sem leituras no período.</div>
  const xs = todos.map((p) => p[0]), ys = todos.map((p) => p[1])
  const x0 = Math.min(...xs), x1 = Math.max(...xs)
  const yMin = Math.min(...ys), yMax = Math.max(...ys)
  const pad = Math.max(2, (yMax - yMin) * 0.1)
  const lo = Math.max(0, Math.floor(yMin - pad)), hi = Math.ceil(yMax + pad)
  const W = 1000, H = altura
  const px = (t: number) => ((t - x0) / Math.max(1, x1 - x0)) * W
  const py = (v: number) => H - ((v - lo) / Math.max(1, hi - lo)) * H
  const fmtH = (t: number) => new Date(t * 1000).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
  const tFoco = foco == null ? null : x0 + (foco / W) * (x1 - x0)
  const valorEm = (pts: [number, number][], t: number) => {
    let v: number | null = null
    for (const p of pts) { if (p[0] <= t) v = p[1]; else break }
    return v
  }
  return (
    <div>
      <Legenda series={series.map((s) => ({ chave: s.nome, nome: s.nome, cor: s.cor }))} />
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="w-full overflow-visible" style={{ height: H }}
          onMouseMove={(e) => { const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect(); setFoco(((e.clientX - r.left) / r.width) * W) }}
          onMouseLeave={() => setFoco(null)}>
          <defs><pattern id="hach-linhas" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#18181b" strokeWidth="1.4" opacity=".5" /></pattern></defs>
          {[0, 0.2, 0.4, 0.6, 0.8, 1].map((f) => <line key={f} x1={W * f} x2={W * f} y1={0} y2={H} stroke="#c9cbd1" strokeDasharray="2 5" vectorEffect="non-scaling-stroke" />)}
          {series[0] && series[0].pontos.length > 1 && (
            <polygon fill="url(#hach-linhas)" points={`${px(series[0].pontos[0][0])},${H} ${series[0].pontos.map((p) => `${px(p[0])},${py(p[1])}`).join(' ')} ${px(series[0].pontos[series[0].pontos.length - 1][0])},${H}`} />
          )}
          {series.map((s) => (
            <polyline key={s.nome} fill="none" stroke={s.cor} strokeWidth={2} vectorEffect="non-scaling-stroke" strokeLinejoin="round"
              points={s.pontos.map((p) => `${px(p[0])},${py(p[1])}`).join(' ')} />
          ))}
          {foco != null && <line x1={foco} x2={foco} y1={0} y2={H} stroke="#94a3b8" vectorEffect="non-scaling-stroke" />}
        </svg>
        <div className="num pointer-events-none absolute -left-1 top-0 flex h-full -translate-x-full flex-col justify-between pr-1 text-[10px] text-apagado">
          <span>{hi}</span><span>{lo}</span>
        </div>
        {foco != null && tFoco != null && (
          <div className="pointer-events-none absolute top-2 z-20 rounded-xl bg-tinta px-3 py-2 text-xs text-white shadow-lg" style={{ left: `min(calc(${(foco / W) * 100}% + 12px), calc(100% - 190px))` }}>
            <div className="mb-1 font-semibold">{fmtH(tFoco)}</div>
            {series.map((s) => {
              const v = valorEm(s.pontos, tFoco)
              return v == null ? null : (
                <div key={s.nome} className="flex items-center justify-between gap-4">
                  <span className="inline-flex items-center gap-1.5 text-slate-300"><span className="h-2 w-2 rounded-sm" style={{ background: s.cor }} />{s.nome}</span>
                  <span className="num font-semibold">{v}</span>
                </div>
              )
            })}
          </div>
        )}
      </div>
      <div className="mt-2 flex justify-between text-[10px] text-apagado"><span>{fmtH(x0)}</span><span>{fmtH(x1)}</span></div>
    </div>
  )
}

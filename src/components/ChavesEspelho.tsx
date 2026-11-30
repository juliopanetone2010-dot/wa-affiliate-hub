'use client'
import { useState } from 'react'

type Flags = { espelhar: boolean; prioridade: boolean; tudo: boolean }
const NOME: Record<string, string> = { casa: 'Casa', mercado: 'Mercado' }
const ROTULO: Record<keyof Flags, [string, string]> = {
  espelhar: ['Espelhar', 'posta as ofertas desse grupo nos nossos'],
  prioridade: ['Prioridade', 'as ofertas dele passam na frente da fila'],
  tudo: ['Passa tudo', 'aceita qualquer nicho, não só os do grupo'],
}

export default function ChavesEspelho({ grupo, config }: { grupo: string; config: Record<string, Flags> }) {
  const [cfg, setCfg] = useState(config)
  const [msg, setMsg] = useState('')
  async function trocar(funil: string, campo: keyof Flags) {
    const valor = !cfg[funil][campo]
    setCfg((c) => ({ ...c, [funil]: { ...c[funil], [campo]: valor } }))
    const r = await fetch('/api/painel/acao', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ acao: 'espelho_grupo', params: { funil, grupo, campo, valor } }) })
    setMsg(r.ok ? 'Salvo: vale em até 1 minuto.' : 'Não salvou.')
  }
  if (!Object.keys(cfg).length) return <p className="text-xs text-apagado">Grupo só observado (fora do espelho).</p>
  return (
    <div className="space-y-2">
      {Object.entries(cfg).map(([funil, f]) => (
        <div key={funil} className="flex flex-wrap items-center gap-2 text-xs">
          <span className="w-16 font-semibold text-tinta">{NOME[funil] || funil}</span>
          {(Object.keys(ROTULO) as (keyof Flags)[]).map((campo) => (
            <button key={campo} type="button" title={ROTULO[campo][1]} onClick={() => trocar(funil, campo)} aria-pressed={f[campo]}
              className={`rounded-full border px-2.5 py-1 font-medium transition ${f[campo] ? 'border-esmeralda bg-esmeralda-fundo text-esmeralda-escuro' : 'border-borda bg-white text-apagado hover:text-tinta'}`}>
              {f[campo] ? '✓ ' : ''}{ROTULO[campo][0]}
            </button>
          ))}
        </div>
      ))}
      {msg && <p className="text-[11px] text-esmeralda-escuro">{msg}</p>}
    </div>
  )
}

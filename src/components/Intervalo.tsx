'use client'
import { useState } from 'react'

type Cfg = { espelho_intervalo_min?: number | null; robo_preenche_min?: number | null }

function Linha({ funil, nome, cfg }: { funil: string; nome: string; cfg: Cfg }) {
  const [esp, setEsp] = useState(String(cfg.espelho_intervalo_min ?? 3))
  const [robo, setRobo] = useState(String(cfg.robo_preenche_min ?? 3))
  const [msg, setMsg] = useState('')
  async function salvar() {
    const r = await fetch('/api/painel/acao', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ acao: 'intervalo', params: { funil, espelho_min: Number(esp), robo_min: Number(robo) } }) })
    setMsg(r.ok ? 'Salvo: vale em até 1 minuto.' : 'Não salvou.')
  }
  return (
    <div className="rounded-xl bg-fundo p-4">
      <div className="mb-3 text-sm font-semibold">{nome}</div>
      <div className="grid grid-cols-2 gap-3">
        <label className="text-xs text-apagado">Espelho: um post a cada
          <span className="mt-1 flex items-center gap-1"><input type="number" min={1} max={120} value={esp} onChange={(e) => setEsp(e.target.value)} className="campo w-20" /> min</span>
        </label>
        <label className="text-xs text-apagado">Robô garimpa se o grupo ficar parado
          <span className="mt-1 flex items-center gap-1"><input type="number" min={2} max={240} value={robo} onChange={(e) => setRobo(e.target.value)} className="campo w-20" /> min</span>
        </label>
      </div>
      <div className="mt-3 flex items-center gap-3">
        <button className="botao-pri" onClick={salvar}>Salvar</button>
        {msg && <span className="text-xs text-esmeralda-escuro">{msg}</span>}
      </div>
    </div>
  )
}

export default function Intervalo({ config }: { config: Record<string, Cfg> }) {
  return (
    <section className="cartao p-5">
      <h2 className="titulo-sec">Ritmo de postagem</h2>
      <p className="mt-0.5 text-xs text-apagado">O espelho posta no máximo uma oferta a cada X minutos. Se o grupo ficar Y minutos sem nada, o robô entra com o garimpo próprio. Turbo e Desacelerar partem desse valor.</p>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        {config.casa && <Linha funil="casa" nome="Casa (#20 e #29)" cfg={config.casa} />}
        {config.mercado && <Linha funil="mercado" nome="Fitness (#23)" cfg={config.mercado} />}
      </div>
    </section>
  )
}

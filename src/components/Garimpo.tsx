'use client'
import { useState } from 'react'
import ListaOfertas, { type ItemOferta } from './ListaOfertas'

type Grupo = { id: string; nome: string }

const SUGERIDOS = ['ar condicionado split inverter', 'smart tv', 'geladeira frost free', 'air fryer', 'lavadora de roupas', 'micro-ondas',
  'ventilador', 'robô aspirador', 'cafeteira', 'panela elétrica de arroz', 'fogão', 'climatizador', 'freezer', 'aspirador vertical']

export default function Garimpo({ grupos, ultimo }: { grupos: Grupo[]; ultimo: any }) {
  const [termos, setTermos] = useState<string[]>(['ar condicionado split inverter', 'smart tv', 'geladeira frost free'])
  const [novo, setNovo] = useState('')
  const [desconto, setDesconto] = useState(30)
  const [funil, setFunil] = useState('casa')
  const [postar, setPostar] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [res, setRes] = useState<any>(ultimo)
  const [msg, setMsg] = useState('')

  const alternar = (t: string) => setTermos((x) => (x.includes(t) ? x.filter((y) => y !== t) : [...x, t]))

  async function garimpar() {
    setOcupado(true); setMsg('')
    const r = await fetch('/api/painel/garimpar', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ termos, desconto_min: desconto }) })
    const j = await r.json().catch(() => ({}))
    setOcupado(false)
    if (!r.ok) { setMsg(j.erro || `erro ${r.status}`); return }
    setRes(j)
    const novos = (j.itens || []).filter((x: any) => !x.postado_em)
    if (postar && !novos.length && j.itens?.length) setMsg('As ofertas achadas já saíram nos grupos nas últimas 24 h; nada novo para postar.')
    if (postar && novos.length) {
      const m = novos[0]
      const p = await fetch('/api/painel/acao', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ acao: 'postar_agora', itens: [{ chave: m.chave, mlb: m.mlb, nome: m.nome, url: m.url, por: m.por, de: m.de, foto: m.foto, funil, origem: 'garimpo', loja: 'Mercado Livre' }] }) })
      setMsg(p.ok ? `Pedido para postar "${m.nome.slice(0, 50)}" enviado. Sai em até 1 minuto (veja em Ações).` : 'Não consegui pedir o post.')
    }
  }

  const itens: ItemOferta[] = (res?.itens || []).map((x: any) => ({
    chave: x.chave, mlb: x.mlb, nome: x.nome, foto: x.foto, loja: 'Mercado Livre', por: x.por, de: x.de, desconto: x.desconto,
    url: x.url, funil, origem: `garimpo: ${x.termo}`,
    extra: [x.postado_em ? `⚠ já postado às ${x.postado_em.slice(11, 16)} (não repete em 24 h)` : '', x.preco_pix ? `no Pix R$ ${x.preco_pix.toLocaleString('pt-BR')}` : '', x.comissao_pct ? `comissão ${x.comissao_pct}%` : '', x.vendidos ? `+${x.vendidos} vendidos` : ''].filter(Boolean).join(' · '),
  }))

  return (
    <div className="space-y-6">
      <section className="cartao p-5">
        <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
          <div>
            <div className="rotulo mb-2">O que garimpar</div>
            <div className="flex flex-wrap gap-2">
              {[...new Set([...SUGERIDOS, ...termos])].map((t) => (
                <button key={t} type="button" onClick={() => alternar(t)} aria-pressed={termos.includes(t)}
                  className={`rounded-full border px-3 py-1.5 text-[13px] font-medium transition ${termos.includes(t) ? 'border-esmeralda bg-esmeralda-fundo text-esmeralda-escuro' : 'border-borda bg-white text-apagado hover:text-tinta'}`}>
                  {t}
                </button>
              ))}
            </div>
            <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (novo.trim()) { alternar(novo.trim().toLowerCase()); setNovo('') } }}>
              <input value={novo} onChange={(e) => setNovo(e.target.value)} placeholder="outro produto (ex.: lava e seca 11kg)" className="campo flex-1" aria-label="Outro produto" />
              <button className="botao-sec">Adicionar</button>
            </form>
          </div>
          <div className="space-y-4">
            <div>
              <label htmlFor="desc" className="rotulo">Desconto mínimo: <b className="text-tinta">{desconto}%</b></label>
              <input id="desc" type="range" min={10} max={70} step={5} value={desconto} onChange={(e) => setDesconto(Number(e.target.value))} className="mt-2 w-full accent-emerald-600" />
            </div>
            <div>
              <label htmlFor="funil" className="rotulo">Postar em</label>
              <select id="funil" value={funil} onChange={(e) => setFunil(e.target.value)} className="campo mt-1 w-full">
                <option value="casa">Casa (#20 e #29)</option>
                <option value="mercado">Mercado (#1)</option>
              </select>
            </div>
            <label className="flex cursor-pointer items-start gap-2 text-sm">
              <input type="checkbox" checked={postar} onChange={(e) => setPostar(e.target.checked)} className="mt-1 h-4 w-4 accent-emerald-600" />
              <span>Postar a melhor oferta no grupo agora<span className="block text-xs text-apagado">a de maior desconto; o link sai como meli.la</span></span>
            </label>
            <button onClick={garimpar} disabled={!termos.length || ocupado} className="botao-pri h-11 w-full">
              {ocupado ? 'Garimpando no Mercado Livre…' : `Garimpar agora (${termos.length})`}
            </button>
            {msg && <p className="text-xs font-medium text-esmeralda-escuro">{msg}</p>}
          </div>
        </div>
      </section>

      {res && (
        <div>
          <div className="mb-3 text-sm text-apagado">
            {res.itens?.length || 0} ofertas com {res.desconto_min}% ou mais · garimpo de {res.quando}
            {res.erros?.length ? <span className="ml-2 text-perigo">{res.erros.join(' · ')}</span> : null}
          </div>
          {itens.length ? <ListaOfertas itens={itens} grupos={grupos} modo="garimpo" /> : <div className="cartao p-8 text-center text-sm text-apagado">Nada com esse desconto agora. Baixe o desconto mínimo ou troque os produtos.</div>}
        </div>
      )}
    </div>
  )
}

'use client'
import { useEffect, useState } from 'react'
import ListaOfertas, { type ItemOferta } from './ListaOfertas'

type Grupo = { id: string; nome: string }

const GERAIS = '__gerais__'
const BLOCOS: [string, string[]][] = [
  ['Todos os nichos', [GERAIS]],
  ['Casa e eletro', ['ar condicionado split inverter', 'smart tv', 'geladeira frost free', 'air fryer', 'lavadora de roupas', 'micro-ondas',
    'ventilador', 'climatizador', 'robô aspirador', 'aspirador vertical', 'cafeteira', 'jogo de panelas', 'panela elétrica de arroz', 'fogão', 'freezer']],
  ['Ferramentas', ['parafusadeira', 'furadeira', 'lavadora de alta pressão']],
  ['Roupas e calçados', ['camiseta masculina', 'tênis masculino', 'tênis feminino', 'calça jeans', 'moletom', 'kit cueca', 'kit meias']],
  // 30/11: o grupo de mercado virou Ofertas Fitness #23
  ['Fitness (grupo #23)', ['whey protein', 'creatina', 'pré treino', 'barra de proteína', 'pasta de amendoim', 'tênis corrida',
    'legging fitness', 'top fitness', 'camiseta dry fit', 'smartwatch', 'halter', 'coqueteleira', 'multivitamínico']],
]
const nomeTermo = (t: string) => (t === GERAIS ? 'ofertas gerais (todos os nichos)' : t)
const post = (rota: string, corpo: unknown) =>
  fetch(`/api/painel/${rota}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })

function Piloto({ termos, funilPadrao }: { termos: string[]; funilPadrao: string }) {
  const [estado, setEstado] = useState<any>(null)
  const [modo, setModo] = useState<'vende' | 'termos'>('vende')
  const [aCada, setACada] = useState(15)
  const [horas, setHoras] = useState(2)
  const [desc, setDesc] = useState(35)
  const [funil, setFunil] = useState(funilPadrao)
  const [msg, setMsg] = useState('')
  const carregar = () => fetch('/api/painel/piloto').then((r) => r.json()).then(setEstado).catch(() => null)
  useEffect(() => { carregar(); const id = setInterval(carregar, 30000); return () => clearInterval(id) }, [])
  const atual = estado?.pilotos?.[funil]

  async function ligar(ativo: boolean) {
    setMsg('')
    const r = await post('piloto', { ativo, funil, modo, termos, a_cada_min: aCada, horas, desconto_min: desc })
    const j = await r.json().catch(() => ({}))
    setMsg(r.ok ? (ativo ? 'Piloto ligado: o primeiro post sai em até 1 minuto.' : 'Piloto desligado.') : j.erro || 'falhou')
    carregar()
  }

  return (
    <section className="cartao p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="titulo-sec">Piloto automático</h2>
          <p className="mt-0.5 text-xs text-apagado">Garimpa e posta sozinho nas próximas horas, sem repetir o que saiu nas últimas 6 h.</p>
        </div>
        {atual?.ativo
          ? <span className="pilula bg-esmeralda-fundo text-esmeralda-escuro">ligado até {String(atual.ate).slice(11, 16)} · {atual.postados || 0} posts</span>
          : <span className="pilula bg-slate-100 text-slate-600">desligado</span>}
      </div>
      {atual?.status && <p className="mt-2 text-xs text-apagado">Último: {atual.status}</p>}
      <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-5">
        <div className="xl:col-span-2">
          <div className="rotulo mb-1">O que postar</div>
          <label className="flex items-start gap-2 text-sm"><input type="radio" checked={modo === 'vende'} onChange={() => setModo('vende')} className="mt-1 accent-emerald-600" />
            <span>O que a gente mais vende<span className="block text-xs text-apagado">{(estado?.termos_que_vendem || []).slice(0, 6).join(', ') || 'pelas comissões do ML'}</span></span></label>
          <label className="mt-2 flex items-start gap-2 text-sm"><input type="radio" checked={modo === 'termos'} onChange={() => setModo('termos')} className="mt-1 accent-emerald-600" />
            <span>Os produtos marcados acima<span className="block text-xs text-apagado">{termos.map(nomeTermo).join(', ') || 'nenhum marcado'}</span></span></label>
        </div>
        <div>
          <label className="rotulo" htmlFor="pa">Postar a cada</label>
          <select id="pa" value={aCada} onChange={(e) => setACada(Number(e.target.value))} className="campo mt-1 w-full">
            {[5, 10, 15, 20, 30, 45, 60, 120].map((v) => <option key={v} value={v}>{v} min</option>)}
          </select>
          <label className="rotulo mt-3 block" htmlFor="ph">Durante</label>
          <select id="ph" value={horas} onChange={(e) => setHoras(Number(e.target.value))} className="campo mt-1 w-full">
            {[0.5, 1, 2, 3, 4, 6, 8, 12, 24].map((v) => <option key={v} value={v}>{v < 1 ? '30 min' : `${v} h`}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="pd" className="rotulo">Desconto mínimo: <b className="text-tinta">{desc}%</b></label>
          <input id="pd" type="range" min={10} max={70} step={5} value={desc} onChange={(e) => setDesc(Number(e.target.value))} className="mt-2 w-full accent-emerald-600" />
          <label className="rotulo mt-3 block" htmlFor="pf">Grupo</label>
          <select id="pf" value={funil} onChange={(e) => setFunil(e.target.value)} className="campo mt-1 w-full">
            <option value="casa">Casa (#20 e #29)</option>
            <option value="mercado">Fitness (#23)</option>
          </select>
        </div>
        <div className="flex flex-col justify-end gap-2">
          <button className="botao-pri h-11" disabled={modo === 'termos' && !termos.length} onClick={() => ligar(true)}>{atual?.ativo ? 'Religar com estes ajustes' : 'Ligar piloto'}</button>
          {atual?.ativo && <button className="botao-sec h-11" onClick={() => ligar(false)}>Desligar</button>}
        </div>
      </div>
      {msg && <p className="mt-3 text-xs font-medium text-esmeralda-escuro">{msg}</p>}
    </section>
  )
}

export default function Garimpo({ grupos, ultimo, inicial }: { grupos: Grupo[]; ultimo: any; inicial?: string[] }) {
  const [termos, setTermos] = useState<string[]>(inicial || ['ar condicionado split inverter', 'smart tv', 'geladeira frost free'])
  const [novo, setNovo] = useState('')
  const [desconto, setDesconto] = useState(30)
  const [funil, setFunil] = useState('casa')
  const [postar, setPostar] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [loja, setLoja] = useState<'ambas' | 'ml' | 'amazon'>('ambas')
  const [res, setRes] = useState<any>(ultimo)
  const [msg, setMsg] = useState('')

  const alternar = (t: string) => setTermos((x) => (x.includes(t) ? x.filter((y) => y !== t) : [...x, t]))
  const extras = termos.filter((t) => !BLOCOS.some(([, l]) => l.includes(t)))

  const [livre, setLivre] = useState('')
  async function garimpar(lista?: string[]) {
    const busca = lista || termos
    setOcupado(true); setMsg('')
    const r = await post('garimpar', { termos: busca, desconto_min: desconto, loja })
    const j = await r.json().catch(() => ({}))
    setOcupado(false)
    if (!r.ok) { setMsg(j.erro || `erro ${r.status}`); return }
    setRes(j)
    if (postar && j.itens?.length) {
      const m = j.itens[0]
      const p = await post('acao', { acao: 'postar_agora', itens: [{ chave: m.chave, mlb: m.mlb, nome: m.nome, url: m.url, por: m.preco_cupom || m.por, de: m.de, foto: m.foto, funil, origem: 'garimpo', loja: m.loja || 'Mercado Livre', asin: m.asin, pix: !!m.pix, cupom: m.cupom || undefined }] })
      setMsg(p.ok ? `Pedido para postar "${m.nome.slice(0, 50)}" enviado. Sai em até 1 minuto (veja em Ações).` : 'Não consegui pedir o post.')
    }
  }

  const itens: ItemOferta[] = (res?.itens || []).map((x: any) => ({
    chave: x.chave, mlb: x.mlb, asin: x.asin, nome: x.nome, foto: x.foto, loja: x.loja || 'Mercado Livre', por: x.preco_cupom || x.por, de: x.de,
    desconto: x.preco_cupom && x.de ? Math.round(1000 * (x.de - x.preco_cupom) / x.de) / 10 : x.desconto,
    url: x.url, funil, origem: `garimpo: ${x.termo}`, pix: !!x.pix, cupom: x.cupom || undefined,
    extra: [x.cupom_info ? (x.cupom ? `🎟️ ${x.cupom_info}` : 'sem cupom') : '', x.abaixo_min ? `abaixo do mínimo (${Math.round(x.desconto || 0)}% off)` : '', x.postado_em ? `já saiu hoje às ${x.postado_em.slice(11, 16)}` : '', x.pix ? 'preço no Pix' : '', x.comissao_pct ? `comissão ${x.comissao_pct}%` : '', x.vendidos ? `+${x.vendidos} vendidos` : ''].filter(Boolean).join(' · '),
  }))

  const Chip = ({ t }: { t: string }) => (
    <button type="button" onClick={() => alternar(t)} aria-pressed={termos.includes(t)}
      className={`rounded-full border px-3 py-1.5 text-[13px] font-medium transition ${termos.includes(t) ? 'border-esmeralda bg-esmeralda-fundo text-esmeralda-escuro' : 'border-borda bg-white text-apagado hover:text-tinta'}`}>
      {nomeTermo(t)}
    </button>
  )

  return (
    <div className="space-y-6">
      {/* 30/11 Julio: "se eu digitar o que eu quero garimpar ... ele tem que ler e garimpar, cria uma parte pra isso" */}
      <section className="cartao p-5">
        <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={(e) => { e.preventDefault(); if (livre.trim()) garimpar([livre.trim()]) }}>
          <div className="flex-1">
            <label htmlFor="livre" className="rotulo">O que você quer garimpar?</label>
            <input id="livre" value={livre} onChange={(e) => setLivre(e.target.value)} className="campo mt-1 w-full"
              placeholder="ex.: absorvente, papel higiênico e ofertas para casa · lava e seca 11kg · tênis nike" />
            <p className="mt-1 text-[11px] text-apagado">Escreve do seu jeito: o servidor separa os produtos (vírgula ou “e”), ignora “ofertas”, “para”… e troca nicho (casa, limpeza, pet, bebê, mercado) pelos produtos dele.</p>
          </div>
          <button type="submit" disabled={!livre.trim() || ocupado} className="botao-pri h-11 shrink-0 px-6">{ocupado ? 'Garimpando…' : 'Garimpar isso'}</button>
        </form>
      </section>
      <section className="cartao p-5">
        <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
          <div className="space-y-3">
            {BLOCOS.map(([titulo, lista]) => (
              <div key={titulo}>
                <div className="rotulo mb-1.5">{titulo}</div>
                <div className="flex flex-wrap gap-2">{lista.map((t) => <Chip key={t} t={t} />)}</div>
              </div>
            ))}
            {extras.length > 0 && <div className="flex flex-wrap gap-2">{extras.map((t) => <Chip key={t} t={t} />)}</div>}
            <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (novo.trim()) { alternar(novo.trim().toLowerCase()); setNovo('') } }}>
              <input value={novo} onChange={(e) => setNovo(e.target.value)} placeholder="outro produto (ex.: lava e seca 11kg)" className="campo flex-1" aria-label="Outro produto" />
              <button className="botao-sec">Adicionar</button>
            </form>
          </div>
          <div className="space-y-4">
            {/* 11/12 Julio: "coloca opção de garimpar só na Amazon" */}
            <div>
              <div className="rotulo">Onde garimpar</div>
              <div role="group" aria-label="Onde garimpar" className="mt-1 flex rounded-full bg-white p-1 shadow-cartao">
                {([['ambas', 'ML + Amazon'], ['ml', 'Só ML'], ['amazon', 'Só Amazon']] as const).map(([v, n]) => (
                  <button key={v} type="button" onClick={() => setLoja(v)} aria-pressed={loja === v} className={`aba flex-1 ${loja === v ? 'aba-ativa' : ''}`}>{n}</button>
                ))}
              </div>
            </div>
            <div>
              <label htmlFor="desc" className="rotulo">Desconto mínimo: <b className="text-tinta">{desconto}%</b></label>
              <input id="desc" type="range" min={10} max={70} step={5} value={desconto} onChange={(e) => setDesconto(Number(e.target.value))} className="mt-2 w-full accent-emerald-600" />
            </div>
            <div>
              <label htmlFor="funil" className="rotulo">Postar em</label>
              <select id="funil" value={funil} onChange={(e) => setFunil(e.target.value)} className="campo mt-1 w-full">
                <option value="casa">Casa (#20 e #29)</option>
                <option value="mercado">Fitness (#23)</option>
              </select>
            </div>
            <label className="flex cursor-pointer items-start gap-2 text-sm">
              <input type="checkbox" checked={postar} onChange={(e) => setPostar(e.target.checked)} className="mt-1 h-4 w-4 accent-emerald-600" />
              <span>Postar a melhor oferta no grupo agora<span className="block text-xs text-apagado">a de maior desconto; o link sai como meli.la ou com a tag da Amazon</span></span>
            </label>
            <button onClick={() => garimpar()} disabled={!termos.length || ocupado} className="botao-pri h-11 w-full">
              {ocupado ? `Garimpando ${loja === 'amazon' ? 'na Amazon' : loja === 'ml' ? 'no Mercado Livre' : 'no ML e na Amazon'}…` : `Garimpar agora (${termos.length})`}
            </button>
            <p className="text-[11px] leading-relaxed text-apagado">Fica de fora o que saiu nos grupos nos últimos 10 minutos.</p>
            {msg && <p className="text-xs font-medium text-esmeralda-escuro">{msg}</p>}
          </div>
        </div>
      </section>

      <Piloto termos={termos} funilPadrao={funil} />

      {res && (
        <div>
          <div className="mb-3 text-sm text-apagado">
            {(res.itens || []).filter((x: any) => !x.abaixo_min).length} ofertas com {res.desconto_min}% ou mais{(res.itens || []).some((x: any) => x.abaixo_min) ? ` · sem ${res.desconto_min}%+ em alguns produtos: mostro os melhores deles, marcados "abaixo do mínimo"` : ''} · garimpo de {res.quando}
            {res.erros?.length ? <span className="ml-2 text-perigo">{res.erros.join(' · ')}</span> : null}
            {res.buscados?.length ? <div className="mt-1 text-xs">Entendi e busquei: <b>{res.buscados.filter((t: string) => t !== '__gerais__').join(', ') || 'ofertas gerais'}</b>{res.entendi?.length ? ` (${res.entendi.join('; ')})` : ''}</div> : null}
          </div>
          {itens.length ? <ListaOfertas itens={itens} grupos={grupos} modo="garimpo" /> : <div className="cartao p-8 text-center text-sm text-apagado">Nada com esse desconto agora. Baixe o desconto mínimo ou troque os produtos.</div>}
        </div>
      )}
    </div>
  )
}

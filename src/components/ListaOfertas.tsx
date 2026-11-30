'use client'
import { useMemo, useState } from 'react'
import Icone from './Icone'

export type ItemOferta = {
  chave: string; nome: string; foto?: string; loja?: string; por?: number | null; de?: number | null
  desconto?: number | null; cupom?: string; link?: string; url?: string; data?: string; funil?: string
  origem?: string; grupos?: string[]; favorito?: boolean; nicho?: string; extra?: string; mlb?: string; asin?: string; pix?: boolean
}
type Grupo = { id: string; nome: string }

const brl = (v?: number | null) => (v == null || !v ? '' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }))
const COR: Record<string, string> = { casa: '#0f9f73', mercado: '#4f5bd5', perfume: '#d4891c' }

async function enviar(rota: string, corpo: unknown) {
  const r = await fetch(`/api/painel/${rota}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.erro || `erro ${r.status}`)
  return j
}

export default function ListaOfertas({ itens, grupos, modo = 'postadas' }: { itens: ItemOferta[]; grupos: Grupo[]; modo?: 'postadas' | 'fila' | 'sugestao' | 'garimpo' }) {
  const [sel, setSel] = useState<Set<string>>(new Set())
  const [fav, setFav] = useState<Set<string>>(new Set(itens.filter((i) => i.favorito).map((i) => i.chave)))
  const [turbo, setTurbo] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; texto: string } | null>(null)
  const [destinos, setDestinos] = useState<Set<string>>(new Set())
  const [abrirGrupos, setAbrirGrupos] = useState<null | 'clonar' | 'mudar_grupo'>(null)
  const [ocupado, setOcupado] = useState(false)
  const escolhidos = useMemo(() => itens.filter((i) => sel.has(i.chave)), [itens, sel])

  const alternar = (k: string) => setSel((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n })

  async function acao(nome: string, extra: Record<string, unknown> = {}) {
    if ((nome === 'postar_agora' || nome === 'excluir') && !confirm(nome === 'excluir' ? `Tirar ${escolhidos.length} item(ns) da fila?` : `Postar ${escolhidos.length} oferta(s) agora nos grupos?`)) return
    if (!['turbo', 'desacelerar', 'status_grupos'].includes(nome) && !escolhidos.length) {
      setMsg({ ok: false, texto: 'Selecione pelo menos uma oferta.' })
      return
    }
    setOcupado(true)
    try {
      await enviar('acao', {
        acao: nome,
        itens: escolhidos.map((i) => ({
          chave: i.chave, nome: i.nome, link: i.link, url: i.url, por: i.por, funil: i.funil, origem: modo,
          loja: i.loja, mlb: i.mlb, asin: i.asin, cupom: i.cupom, de: i.de, pix: i.pix,
          foto: i.foto?.startsWith('http') ? i.foto : undefined, // a foto do concorrente (/api/foto) não vai para o post
        })),
        ...extra,
      })
      if (nome === 'turbo') setTurbo(true)
      if (nome === 'desacelerar') setTurbo(false)
      setMsg({ ok: true, texto: `Pedido "${nome.replace('_', ' ')}" registrado. Veja em Ações.` })
    } catch (e) {
      setMsg({ ok: false, texto: e instanceof Error ? e.message : 'falhou' })
    } finally {
      setOcupado(false)
    }
  }

  async function favoritar(lista: ItemOferta[]) {
    for (const i of lista) {
      try {
        const r = await enviar('favorito', { chave: i.chave, nome: i.nome })
        setFav((f) => { const n = new Set(f); r.favorito ? n.add(i.chave) : n.delete(i.chave); return n })
      } catch (e) {
        setMsg({ ok: false, texto: e instanceof Error ? e.message : 'falhou' })
      }
    }
  }

  const B = ({ nome, icone, children, cls = 'botao-sec', onClick, semItem = false }: { nome?: string; icone: string; children: React.ReactNode; cls?: string; onClick?: () => void; semItem?: boolean }) => (
    <button disabled={ocupado || (!semItem && !sel.size)} onClick={onClick || (() => nome && acao(nome))} className={`${cls} h-11 w-full`}>
      <Icone nome={icone} className="h-4 w-4" />{children}
    </button>
  )

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_320px]">
      <div>
        <div className="mb-3 flex items-center justify-between text-xs text-apagado">
          <span>{itens.length} itens · {sel.size} {sel.size === 1 ? 'selecionado' : 'selecionados'}</span>
          <div className="flex gap-3">
            <button className="hover:text-tinta" onClick={() => setSel(new Set(itens.map((i) => i.chave)))}>Selecionar todos</button>
            <button className="hover:text-tinta" onClick={() => setSel(new Set())}>Limpar</button>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 2xl:grid-cols-3">
          {itens.map((i, idx) => {
            const marcado = sel.has(i.chave)
            return (
              <article key={`${idx}-${i.chave}`} className={`cartao relative flex gap-3 p-3 transition ${marcado ? 'ring-2 ring-esmeralda' : ''}`}>
                <button onClick={() => alternar(i.chave)} className="relative shrink-0" aria-label="selecionar">
                  {i.foto ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={i.foto} alt="" loading="lazy" className="h-[88px] w-[88px] rounded-xl border border-borda bg-white object-contain p-1" />
                  ) : (
                    <div className="grid h-[88px] w-[88px] place-items-center rounded-xl bg-fundo text-apagado"><Icone nome="oferta" className="h-6 w-6" /></div>
                  )}
                  <span className={`absolute left-1.5 top-1.5 grid h-5 w-5 place-items-center rounded-md border ${marcado ? 'border-esmeralda bg-esmeralda text-white' : 'border-borda bg-white/90'}`}>
                    {marcado && <Icone nome="ok" className="h-3 w-3" />}
                  </span>
                </button>
                <div className="min-w-0 flex-1">
                  <div className="flex items-start gap-2">
                    <h3 className="line-clamp-2 flex-1 text-[13px] font-semibold leading-snug">{i.nome}</h3>
                    <button onClick={() => favoritar([i])} aria-label="favoritar" className={fav.has(i.chave) ? 'text-amber-500' : 'text-slate-300 hover:text-amber-500'}>
                      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor"><path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1z" /></svg>
                    </button>
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-baseline gap-x-2">
                    {i.por ? <span className="num text-[15px] font-bold text-esmeralda-escuro">{brl(i.por)}</span> : null}
                    {i.de && i.por && i.de > i.por ? <span className="num text-xs text-apagado line-through">{brl(i.de)}</span> : null}
                    {i.desconto ? <span className="pilula bg-esmeralda-fundo text-esmeralda-escuro">-{Math.round(i.desconto)}%</span> : null}
                    {i.cupom ? <span className="pilula bg-amber-50 font-mono text-amber-800">{i.cupom}</span> : null}
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-apagado">
                    {i.funil && <span className="inline-flex items-center gap-1"><span className="h-1.5 w-1.5 rounded-full" style={{ background: COR[i.funil] || '#64748b' }} />{i.funil}</span>}
                    {i.loja && <span>{i.loja}</span>}
                    {i.data && <span>{i.data.slice(5)}</span>}
                  </div>
                  {i.origem && <div className="mt-0.5 truncate text-[11px] text-apagado">via {i.origem}</div>}
                  {i.extra && <div className="mt-1 text-[11px] leading-snug text-indigo-700">{i.extra}</div>}
                  {(i.link || i.url) && (
                    <a href={i.link || i.url} target="_blank" rel="noreferrer" className="mt-1 inline-flex max-w-full items-center gap-1 truncate text-[11px] font-medium text-esmeralda-escuro hover:underline">
                      <Icone nome="link" className="h-3 w-3 shrink-0" />{(i.link || i.url || '').replace(/^https?:\/\//, '').slice(0, 38)}
                    </a>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      </div>

      <aside className={`xl:sticky xl:top-6 xl:self-start ${sel.size ? 'max-xl:fixed max-xl:inset-x-2 max-xl:bottom-2 max-xl:z-40 max-xl:max-h-[70vh] max-xl:overflow-y-auto' : ''}`}>
        <div className="rounded-2xl bg-tinta p-4 text-white shadow-cartao">
          <div className="mb-1 flex items-center justify-between">
            <span className="text-sm font-semibold">Ações</span>
            <span className="text-xs text-slate-400">{sel.size} selecionadas</span>
          </div>
          <p className="mb-3 text-[11px] leading-relaxed text-slate-400">
            {modo === 'sugestao' ? 'Mande as sugestões para a fila do robô.' : 'O VPS executa em até 1 minuto, com o preço conferido. Resultado em Ações.'}
          </p>
          <div className="grid grid-cols-2 gap-2 [&_.botao-sec]:border-slate-700 [&_.botao-sec]:bg-slate-800/60 [&_.botao-sec]:text-slate-100 [&_.botao-sec:hover]:border-esmeralda [&_.botao-sec:hover]:text-white">
            <B nome="enviar_fila" icone="envio" cls="botao bg-indigo-500 text-white hover:bg-indigo-600">Enviar p/ fila</B>
            <B nome="postar_agora" icone="raio" cls="botao bg-esmeralda text-white hover:bg-esmeralda-escuro">Postar agora</B>
            <button disabled={ocupado} onClick={() => acao('turbo')} className={`botao h-auto min-h-11 w-full border text-amber-300 ${turbo ? 'border-amber-400 bg-amber-900/30' : 'border-slate-700 bg-slate-800/60'}`}>
              <Icone nome="raio" className="h-4 w-4" />{turbo ? 'Turbo ligado' : 'Turbo 30%'}
            </button>
            <B nome="desacelerar" icone="tartaruga" semItem>Desacelerar</B>
            <B nome="inicio_fila" icone="topo">Pro início</B>
            <B icone="estrela" onClick={() => favoritar(escolhidos)}>Favoritar</B>
            <B icone="alfinete" onClick={() => setAbrirGrupos(abrirGrupos === 'mudar_grupo' ? null : 'mudar_grupo')}>Mudar grupo</B>
            <B icone="clonar" onClick={() => setAbrirGrupos(abrirGrupos === 'clonar' ? null : 'clonar')}>Clonar p/ grupos</B>
            <B nome="status_grupos" icone="camera" semItem>Status grupos</B>
            <B nome="excluir" icone="lixo">Excluir</B>
          </div>
          {abrirGrupos && (
            <div className="mt-3 rounded-xl border border-slate-700 p-3">
              <div className="mb-2 text-xs text-slate-300">{abrirGrupos === 'clonar' ? 'Clonar para:' : 'Mover para:'}</div>
              <div className="max-h-48 space-y-1.5 overflow-y-auto">
                {grupos.map((g) => (
                  <label key={g.id} className="flex items-center gap-2 text-xs">
                    <input type="checkbox" className="accent-emerald-500" checked={destinos.has(g.id)}
                      onChange={() => setDestinos((d) => { const n = new Set(d); n.has(g.id) ? n.delete(g.id) : n.add(g.id); return n })} />
                    {g.nome}
                  </label>
                ))}
              </div>
              <button className="botao-pri mt-3 h-9 w-full" disabled={!destinos.size || ocupado}
                onClick={() => { acao(abrirGrupos, { grupos: [...destinos] }); setAbrirGrupos(null) }}>Confirmar</button>
            </div>
          )}
          {msg && <div className={`mt-3 rounded-xl px-3 py-2 text-xs ${msg.ok ? 'bg-emerald-900/40 text-emerald-200' : 'bg-rose-900/40 text-rose-200'}`}>{msg.texto}</div>}
        </div>
      </aside>
    </div>
  )
}

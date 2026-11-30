'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'

type Cfg = {
  ativo: boolean; horarios: string[]; espera_min: number; max_posts: number; desconto_min: number
  marcar_todos: boolean; funis: Record<string, boolean>; textos: Record<string, string>
}

const PADRAO: Record<string, string> = {
  casa: '📣 *Pessoal, o que vocês estão procurando pra casa?*\n\nResponde aqui embaixo com o produto que você quer comprar (ex.: air fryer, ventilador, jogo de panelas, lava e seca). Daqui a {espera} minutos eu garimpo as melhores ofertas do que vocês pedirem e posto aqui no grupo! 🛒',
  mercado: '📣 *Pessoal, o que vocês querem de mercado?*\n\nResponde aqui embaixo com o que você está precisando (ex.: café, fralda, sabão em pó, papel higiênico). Daqui a {espera} minutos eu garimpo as melhores ofertas do que vocês pedirem e posto aqui no grupo! 🛒',
}

export default function Interagir({ inicial }: { inicial: Cfg }) {
  const router = useRouter()
  const [c, setC] = useState<Cfg>(inicial)
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const set = (p: Partial<Cfg>) => setC((x) => ({ ...x, ...p }))

  async function salvar(extra?: Partial<Cfg>) {
    const corpo = { ...c, ...extra }
    if (extra) setC(corpo)
    setOcupado(true); setMsg(null)
    const r = await fetch('/api/painel/interagir', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })
    const j = await r.json().catch(() => ({}))
    setMsg(r.ok && j.ok ? { ok: true, t: corpo.ativo ? 'Salvo. A interação está ligada.' : 'Salvo. A interação está desligada.' } : { ok: false, t: j.erro || 'não salvou' })
    setOcupado(false)
    router.refresh()
  }

  return (
    <div className="grid gap-6 xl:grid-cols-[1.2fr_1fr]">
      <div className="cartao space-y-5 p-5 sm:p-6">
        <div className="flex items-center justify-between gap-4 rounded-2xl bg-painel p-4">
          <div>
            <div className="font-semibold">Interagir com os grupos</div>
            <div className="text-xs text-apagado">{c.ativo ? `Ligado: pergunta às ${c.horarios.join(' e ')}, lê depois de ${c.espera_min} min e posta o que pedirem.` : 'Desligado: nada é enviado.'}</div>
          </div>
          <button disabled={ocupado} onClick={() => salvar({ ativo: !c.ativo })}
            className={`relative h-8 w-14 shrink-0 rounded-full transition ${c.ativo ? 'bg-noite' : 'bg-slate-300'}`} aria-label="Ligar ou desligar">
            <span className={`absolute top-1 h-6 w-6 rounded-full transition ${c.ativo ? 'left-7 bg-lima' : 'left-1 bg-white'}`} />
          </button>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="rotulo">Horários da pergunta</label>
            <div className="mt-1 flex flex-wrap gap-2">
              {c.horarios.map((h, k) => (
                <span key={k} className="flex items-center gap-1">
                  <input type="time" value={h} onChange={(e) => set({ horarios: c.horarios.map((x, j) => (j === k ? e.target.value : x)) })} className="campo w-[110px]" />
                  {c.horarios.length > 1 && <button className="text-xs text-perigo" onClick={() => set({ horarios: c.horarios.filter((_, j) => j !== k) })}>×</button>}
                </span>
              ))}
              {c.horarios.length < 4 && <button className="botao-sec h-10 px-3 text-xs" onClick={() => set({ horarios: [...c.horarios, '15:00'] })}>+ horário</button>}
            </div>
          </div>
          <div>
            <label className="rotulo" htmlFor="espera">Esperar antes de ler</label>
            <select id="espera" value={c.espera_min} onChange={(e) => set({ espera_min: Number(e.target.value) })} className="campo mt-1 w-full">
              {[15, 20, 30, 45, 60].map((m) => <option key={m} value={m}>{m} minutos</option>)}
            </select>
          </div>
          <div>
            <label className="rotulo" htmlFor="maxp">Produtos postados por rodada</label>
            <select id="maxp" value={c.max_posts} onChange={(e) => set({ max_posts: Number(e.target.value) })} className="campo mt-1 w-full">
              {[3, 5, 7, 10].map((m) => <option key={m} value={m}>até {m} (os mais pedidos)</option>)}
            </select>
          </div>
          <div>
            <label className="rotulo" htmlFor="desc">Desconto mínimo: {c.desconto_min}%</label>
            <input id="desc" type="range" min={5} max={60} step={5} value={c.desconto_min} onChange={(e) => set({ desconto_min: Number(e.target.value) })} className="mt-3 w-full accent-emerald-600" />
          </div>
        </div>

        <div className="flex flex-wrap gap-4 text-sm">
          {[['casa', 'Grupos Casa'], ['mercado', 'Grupo Mercado']].map(([k, n]) => (
            <label key={k} className="flex cursor-pointer items-center gap-2">
              <input type="checkbox" checked={!!c.funis[k]} onChange={(e) => set({ funis: { ...c.funis, [k]: e.target.checked } })} className="h-4 w-4 accent-emerald-600" />{n}
            </label>
          ))}
          <label className="flex cursor-pointer items-center gap-2">
            <input type="checkbox" checked={c.marcar_todos} onChange={(e) => set({ marcar_todos: e.target.checked })} className="h-4 w-4 accent-emerald-600" />Marcar todo mundo (menção oculta)
          </label>
        </div>

        {(['casa', 'mercado'] as const).map((f) => (
          <div key={f}>
            <label className="rotulo" htmlFor={`t-${f}`}>Texto da pergunta · {f === 'casa' ? 'Casa' : 'Mercado'}</label>
            <textarea id={`t-${f}`} rows={4} value={c.textos[f] ?? PADRAO[f]} onChange={(e) => set({ textos: { ...c.textos, [f]: e.target.value } })}
              className="mt-1 w-full rounded-xl border border-borda bg-white p-3 text-[13px] outline-none focus:border-esmeralda" />
            <p className="text-[11px] text-apagado">{'{espera}'} vira o tempo de espera. *texto* fica em negrito no WhatsApp.</p>
          </div>
        ))}

        <div className="flex items-center gap-3">
          <button disabled={ocupado} onClick={() => salvar()} className="botao-pri">{ocupado ? 'Salvando…' : 'Salvar'}</button>
          {msg && <span className={`text-sm font-medium ${msg.ok ? 'text-esmeralda-escuro' : 'text-perigo'}`}>{msg.t}</span>}
        </div>
      </div>

      <div className="cartao p-5 text-[13px] leading-relaxed text-apagado sm:p-6">
        <div className="mb-2 text-sm font-semibold text-tinta">Como funciona</div>
        <ol className="list-decimal space-y-1.5 pl-4">
          <li>No horário, o servidor manda a pergunta em cada grupo do funil (só nos que já têm o mínimo de membros) e marca todo mundo sem mostrar os números.</li>
          <li>Depois do tempo de espera, lê as respostas. Cada pessoa conta uma vez por produto; “ok”, “bom dia”, links e figurinhas são ignorados.</li>
          <li>Garimpa no Mercado Livre os mais pedidos com o desconto mínimo e responde no grupo o que vai postar (e o que não achou com desconto bom).</li>
          <li>As ofertas entram na frente da fila do painel e saem uma por intervalo, com o nosso link.</li>
        </ol>
        <p className="mt-3">Só roda dentro do horário do robô e com o WhatsApp conectado. Desligue aqui a qualquer momento.</p>
      </div>
    </div>
  )
}

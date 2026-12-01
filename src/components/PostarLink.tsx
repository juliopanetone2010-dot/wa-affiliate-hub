'use client'
import { useState } from 'react'
import { Foto } from './ui'

type Info = {
  ok: boolean; erro?: string; aviso?: string; loja?: string; chave?: string; mlb?: string; asin?: string
  nome?: string; por?: number | null; de?: number | null; foto?: string; url?: string; desconto?: number; precisa_preco?: boolean; pix?: boolean
}

const post = async (rota: string, corpo: unknown) => {
  const r = await fetch(`/api/painel/${rota}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })
  return r.json().catch(() => ({ ok: false, erro: `erro ${r.status}` }))
}
const brl = (v: number) => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const num = (s: string) => Number(String(s).replace(/\./g, '').replace(',', '.')) || 0

// 30/11 Julio: "a galera manda links assim, coloca uma opção de eu colocar o link e você montar o texto e a imagem e
// mandar ... com nosso link de afiliado". O link de quem mandou nunca vai para o grupo: o robô troca pelo nosso meli.la
// (ML) ou pelo link da Amazon com a tag conferidosgrupo-20.
export default function PostarLink() {
  const [url, setUrl] = useState('')
  const [info, setInfo] = useState<Info | null>(null)
  const [nome, setNome] = useState('')
  const [por, setPor] = useState('')
  const [de, setDe] = useState('')
  const [foto, setFoto] = useState('')
  const [cupom, setCupom] = useState('')
  const [pix, setPix] = useState(false)
  const [funil, setFunil] = useState('casa')
  const [ocupado, setOcupado] = useState<'' | 'ler' | 'postar' | 'fila'>('')
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null)

  async function ler() {
    setOcupado('ler'); setMsg(null); setInfo(null)
    const d: Info = await post('link', { url })
    setInfo(d)
    if (d.ok) {
      setPix(!!d.pix); setCupom(''); setNome(d.nome || ''); setPor(d.por ? String(d.por).replace('.', ',') : ''); setDe(d.de ? String(d.de).replace('.', ',') : ''); setFoto(d.foto || '')
    }
    setOcupado('')
  }

  const pv = num(por), dv = num(de)
  const desconto = dv > pv && pv > 0 ? Math.round((100 * (dv - pv)) / dv) : 0
  const amazon = info?.loja === 'Amazon'
  const pronto = info?.ok && nome.trim() && pv > 0 && foto.trim()

  async function enviar(acao: 'postar_agora' | 'enviar_fila') {
    if (!info?.ok) return
    if (acao === 'postar_agora' && !confirm(`Postar agora nos grupos ${funil === 'casa' ? 'Casa' : 'Mercado'}?\n\n${nome}\n${brl(pv)}`)) return
    setOcupado(acao === 'postar_agora' ? 'postar' : 'fila'); setMsg(null)
    const item = { chave: info.chave, mlb: info.mlb || info.asin, asin: info.asin, nome: nome.trim(), url: info.url, por: pv,
      de: dv > pv ? dv : undefined, foto: foto.trim(), funil, origem: 'garimpo', loja: info.loja, via_link: true,
      pix, cupom: cupom.trim() || undefined }
    const d = await post('acao', { acao, itens: [item] })
    setMsg(d.ok ? { ok: true, t: acao === 'postar_agora' ? 'Pedido enviado: o servidor posta em até 1 minuto. Acompanhe em Ações.' : 'Foi para a fila do espelho. Acompanhe em Fila.' }
      : { ok: false, t: d.erro || 'não deu certo' })
    setOcupado('')
  }

  return (
    <div className="grid gap-6 xl:grid-cols-[1.1fr_1fr]">
      <div className="cartao p-5 sm:p-6">
        <label htmlFor="link" className="rotulo">Link da oferta</label>
        <div className="mt-1 flex gap-2">
          <input id="link" value={url} onChange={(e) => setUrl(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && url.trim() && ler()}
            placeholder="https://meli.la/... ou link do Mercado Livre / Amazon" className="campo min-w-0 flex-1" inputMode="url" autoComplete="off" />
          <button onClick={ler} disabled={!url.trim() || !!ocupado} className="botao-pri shrink-0">{ocupado === 'ler' ? 'Lendo…' : 'Ler link'}</button>
        </div>
        <p className="mt-2 text-xs text-apagado">Serve link de outra pessoa (meli.la de qualquer afiliado, perfil social do ML, página do produto) e link da Amazon. O que vai para o grupo é sempre o nosso link.</p>

        {info && !info.ok && <p className="mt-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800">{info.erro}</p>}
        {info?.ok && (
          <div className="mt-5 space-y-3">
            {info.aviso && <p className="rounded-xl bg-amber-50 p-3 text-xs text-amber-900">{info.aviso}</p>}
            <div>
              <label htmlFor="nome" className="rotulo">Nome no post</label>
              <input id="nome" value={nome} onChange={(e) => setNome(e.target.value)} className="campo mt-1 w-full" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="por" className="rotulo">Preço agora (R$)</label>
                <input id="por" value={por} onChange={(e) => setPor(e.target.value)} inputMode="decimal" className="campo numero mt-1 w-full" />
              </div>
              <div>
                <label htmlFor="de" className="rotulo">Preço antes (R$, opcional)</label>
                <input id="de" value={de} onChange={(e) => setDe(e.target.value)} inputMode="decimal" className="campo numero mt-1 w-full" />
              </div>
            </div>
            {/* 30/11 Julio: "sempre posta o menor valor, seja com cupom ou Pix, e coloca o cupom" */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="cupom" className="rotulo">Cupom (se tiver)</label>
                <input id="cupom" value={cupom} onChange={(e) => setCupom(e.target.value.toUpperCase())} placeholder="ex.: KEKMELI" className="campo mt-1 w-full font-mono" />
              </div>
              <label className="mt-6 flex cursor-pointer items-center gap-2 text-sm">
                <input type="checkbox" checked={pix} onChange={(e) => setPix(e.target.checked)} className="h-4 w-4 accent-emerald-600" />
                Preço é no Pix
              </label>
            </div>
            <p className="-mt-1 text-[11px] text-apagado">Use sempre o menor preço (Pix ou com cupom). Se o preço que o concorrente postou for com cupom, digite esse preço e o cupom: o post sai “Por R$ X” + “Use o cupom”.</p>
            <div>
              <label htmlFor="foto" className="rotulo">Foto (endereço da imagem)</label>
              <input id="foto" value={foto} onChange={(e) => setFoto(e.target.value)} placeholder="https://..." className="campo mt-1 w-full" />
              {amazon && <p className="mt-1 text-xs text-apagado">Na Amazon: clique com o direito na foto do produto › Copiar endereço da imagem.</p>}
            </div>
            <div>
              <label htmlFor="funil-link" className="rotulo">Postar em</label>
              <select id="funil-link" value={funil} onChange={(e) => setFunil(e.target.value)} className="campo mt-1 w-full">
                <option value="casa">Casa (#20 e #29)</option>
                <option value="mercado">Fitness (#23)</option>
              </select>
            </div>
            <div className="flex flex-wrap gap-2 pt-1">
              <button onClick={() => enviar('postar_agora')} disabled={!pronto || !!ocupado} className="botao-pri">{ocupado === 'postar' ? 'Enviando…' : 'Postar agora'}</button>
              {!amazon && <button onClick={() => enviar('enviar_fila')} disabled={!pronto || !!ocupado} className="botao-sec">{ocupado === 'fila' ? 'Enviando…' : 'Enviar para a fila'}</button>}
            </div>
            {!pronto && <p className="text-xs text-apagado">Falta {[!nome.trim() && 'nome', !(pv > 0) && 'preço', !foto.trim() && 'foto'].filter(Boolean).join(', ')}.</p>}
            {msg && <p className={`text-sm font-medium ${msg.ok ? 'text-esmeralda-escuro' : 'text-perigo'}`}>{msg.t}</p>}
          </div>
        )}
      </div>

      <div className="cartao p-5 sm:p-6">
        <p className="rotulo">Prévia do post</p>
        {info?.ok ? (
          <div className="mt-3 rounded-2xl bg-[#e7ffdb] p-3 text-[13.5px] leading-relaxed text-[#111]">
            <div className="mb-2 overflow-hidden rounded-xl bg-white">
              <Foto src={foto} alt={nome} className="h-56 w-full !rounded-none !border-0" />
            </div>
            <p className="font-semibold">{nome || 'nome do produto'}</p>
            {dv > pv && <p className="text-[#667]"><s>{brl(dv)}</s>{desconto ? ` · ${desconto}% off` : ''}</p>}
            <p className="font-bold">{pv > 0 ? brl(pv) : 'R$ —'}{pix ? ' no Pix' : ''}</p>
            {cupom.trim() && <p>🎟️ Use o cupom: <b>{cupom.trim()}</b></p>}
            <p className="mt-1 break-all text-[#027eb5]">{amazon ? 'amazon.com.br/dp/… ?tag=conferidosgrupo-20' : 'meli.la/… (nosso link)'}</p>
            <p className="mt-2 text-[11px] text-[#667]">O texto final segue o mesmo modelo dos posts do robô.</p>
          </div>
        ) : (
          <p className="mt-3 text-sm text-apagado">Cole um link e aperte “Ler link” para ver a oferta aqui.</p>
        )}
      </div>
    </div>
  )
}

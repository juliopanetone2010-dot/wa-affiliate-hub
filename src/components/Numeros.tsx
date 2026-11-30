'use client'
import { useEffect, useState } from 'react'

type Sessao = { nome: string; status: string; numero: string; pushname: string }

async function chamar(corpo: unknown) {
  const r = await fetch('/api/painel/whatsapp', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })
  const j = await r.json().catch(() => ({}))
  return { ok: r.ok && !j.erro, msg: j.msg || j.erro || '' }
}

export default function Numeros({ inicial, robo }: { inicial: Sessao[]; robo: string | null }) {
  const [sessoes, setSessoes] = useState(inicial)
  const [roboAtual, setRobo] = useState(robo)
  const [qr, setQr] = useState<{ sessao: string; img?: string; aviso?: string } | null>(null)
  const [novo, setNovo] = useState('')
  const [msg, setMsg] = useState('')

  async function atualizar() {
    const r = await fetch('/api/painel/whatsapp').then((x) => x.json()).catch(() => null)
    if (r?.sessoes) { setSessoes(r.sessoes); setRobo(r.robo) }
    return r
  }

  useEffect(() => {
    if (!qr) return
    const id = setInterval(async () => {
      const st = await atualizar()
      const s = st?.sessoes?.find((x: Sessao) => x.nome === qr.sessao)
      if (s?.status === 'WORKING') { setQr(null); setMsg(`${qr.sessao} conectado.`); return }
      const q = await fetch(`/api/painel/whatsapp-qr?sessao=${qr.sessao}`).then((x) => x.json()).catch(() => ({}))
      setQr((a) => (a ? { ...a, img: q.qr || a.img, aviso: q.erro } : a))
    }, 4000)
    return () => clearInterval(id)
  }, [qr?.sessao]) // eslint-disable-line react-hooks/exhaustive-deps

  async function conectar(nome: string) {
    setMsg('')
    const r = await chamar({ acao: 'conectar', sessao: nome })
    setMsg(r.msg)
    if (r.ok) setQr({ sessao: nome })
  }

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
      <div className="space-y-3">
        {sessoes.map((s) => {
          const ok = s.status === 'WORKING'
          return (
            <div key={s.nome} className="cartao flex flex-wrap items-center gap-4 p-5">
              <span className={`grid h-11 w-11 place-items-center rounded-xl ${ok ? 'bg-esmeralda-fundo text-esmeralda-escuro' : 'bg-rose-50 text-rose-600'}`}>
                <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={1.8}><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" /></svg>
              </span>
              <div className="min-w-[180px] flex-1">
                <div className="font-semibold">{s.pushname || s.nome} <span className="text-xs font-normal text-apagado">· sessão {s.nome}</span></div>
                <div className="text-xs text-apagado">{s.numero || 'sem número'} {roboAtual === s.nome && <span className="pilula ml-1 bg-indigo-50 text-indigo-700">posta nos grupos</span>}</div>
              </div>
              <span className={`pilula ${ok ? 'bg-esmeralda-fundo text-esmeralda-escuro' : 'bg-rose-50 text-rose-700'}`}>{s.status}</span>
              {ok ? (
                roboAtual !== s.nome && (
                  <button className="botao-sec" onClick={async () => {
                    if (!confirm(`Trocar o número que posta nos grupos para ${s.nome}?`)) return
                    const r = await chamar({ acao: 'usar_no_robo', sessao: s.nome }); setMsg(r.msg); atualizar()
                  }}>Usar no robô</button>
                )
              ) : (
                <button className="botao-pri" onClick={() => conectar(s.nome)}>Conectar (QR)</button>
              )}
            </div>
          )
        })}
        {msg && <p className="text-sm font-medium text-esmeralda-escuro">{msg}</p>}
      </div>
      <div className="space-y-6">
        <div className="cartao p-5">
          <h2 className="titulo-sec">Conectar número novo</h2>
          <p className="mt-1 text-xs text-apagado">Cria uma sessão no WAHA do servidor e mostra o QR. No celular: WhatsApp › Aparelhos conectados › Conectar aparelho.</p>
          <div className="mt-3 flex gap-2">
            <input value={novo} onChange={(e) => setNovo(e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, ''))} placeholder="ex.: conferidos3" className="campo flex-1" aria-label="Nome da sessão" />
            <button className="botao-pri" disabled={novo.length < 2} onClick={() => conectar(novo)}>Gerar QR</button>
          </div>
        </div>
        {qr && (
          <div className="cartao p-5 text-center">
            <div className="titulo-sec">QR da sessão {qr.sessao}</div>
            {qr.img ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={qr.img} alt={`QR code para conectar ${qr.sessao}`} className="mx-auto mt-3 h-64 w-64 rounded-xl border border-borda" />
            ) : <div className="mx-auto mt-3 grid h-64 w-64 place-items-center rounded-xl bg-fundo text-xs text-apagado">{qr.aviso || 'gerando QR…'}</div>}
            <p className="mt-2 text-xs text-apagado">O QR troca a cada ~20 s. Esta tela atualiza sozinha e fecha quando conectar.</p>
          </div>
        )}
      </div>
    </div>
  )
}

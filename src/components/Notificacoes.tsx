'use client'
import { useEffect, useState } from 'react'
import { ativarAvisos, diagnostico, linkChrome, nomeAparelho } from '@/lib/avisos'

type Aparelho = { id: string; nome: string; tipos: string[]; desde?: string; ultimo_envio?: string }
const TIPOS: [string, string, string][] = [
  ['vendas', 'Vendas novas', 'cada venda que entra no painel do ML, com produto e comissão'],
  ['numeros', 'Número do WhatsApp', 'quando um número cai ou volta'],
  ['conexoes', 'Conexões (ML e Amazon)', 'quando uma sessão cai, volta ou vai vencer'],
]

function b64(s: string) {
  const p = '='.repeat((4 - (s.length % 4)) % 4)
  const raw = atob((s + p).replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)))
}
const post = (corpo: unknown) => fetch('/api/painel/push', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })

export default function Notificacoes() {
  const [info, setInfo] = useState<{ chave: string; aparelhos: Aparelho[] } | null>(null)
  const [suporte, setSuporte] = useState<'ok' | 'ios-instalar' | 'nao'>('ok')
  const [msg, setMsg] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [nome, setNome] = useState('')

  const carregar = () => fetch('/api/painel/push').then((r) => r.json()).then(setInfo).catch(() => null)
  useEffect(() => {
    carregar()
    const ios = /iphone|ipad|ipod/i.test(navigator.userAgent)
    const instalado = window.matchMedia('(display-mode: standalone)').matches || (navigator as any).standalone
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) setSuporte(ios && !instalado ? 'ios-instalar' : 'nao')
    setNome(nomeAparelho())
  }, [])

  async function ativar() {
    if (!info?.chave) return
    setOcupado(true); setMsg('')
    try {
      const r = await ativarAvisos()  // um toque: permissão, cadastro do aparelho com os 3 tipos e teste
      if (r.ok && nome.trim() && nome.trim() !== nomeAparelho()) {
        const reg = await navigator.serviceWorker.getRegistration('/sw.js')
        const sub = await reg?.pushManager.getSubscription()
        if (sub) await post({ acao: 'assinar', assinatura: sub.toJSON(), tipos: ['vendas', 'numeros', 'conexoes'], nome: nome.trim() })
      }
      setMsg(r.msg)
      carregar()
    } catch (e) {
      setMsg(`Não deu: ${e instanceof Error ? e.message : e}`)
    } finally { setOcupado(false) }
  }

  async function trocar(a: Aparelho, t: string) {
    const tipos = a.tipos.includes(t) ? a.tipos.filter((x) => x !== t) : [...a.tipos, t]
    await post({ acao: 'tipos', id: a.id, tipos }); carregar()
  }

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
      <section className="cartao p-5">
        <h2 className="titulo-sec">Ativar neste aparelho</h2>
        {suporte === 'ios-instalar' ? (
          <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-sm">
            <li>No iPhone, abra esta página no <b>Safari</b>.</li>
            <li>Toque em <b>Compartilhar</b> (quadrado com seta) › <b>Adicionar à Tela de Início</b>.</li>
            <li>Abra a dash pelo ícone novo, volte nesta aba e toque em <b>Ativar notificações</b>.</li>
            <li className="text-apagado">O iPhone só deixa notificação de site instalado na tela de início (iOS 16.4 ou mais novo).</li>
          </ol>
        ) : suporte === 'nao' ? (
          <div className="mt-3 space-y-2 text-sm text-apagado">
            <p>Este navegador não aceita notificações. Acontece quando a dash é aberta por dentro do WhatsApp ou do Instagram.</p>
            <p className="font-mono text-[11px]">{diagnostico()}</p>
            {/android/i.test(typeof navigator !== 'undefined' ? navigator.userAgent : '') ? (
              <a href={linkChrome()} className="botao-pri inline-flex h-11 items-center px-5">Abrir no Chrome</a>
            ) : <p>No iPhone: abra <b>dash.conferidos.com</b> no <b>Safari</b>, adicione à Tela de Início e ative pelo ícone (iOS 16.4 ou mais novo).</p>}
          </div>
        ) : (
          <div className="mt-3 space-y-3">
            <p className="text-sm text-apagado">No Android, abra no Chrome e toque abaixo. No iPhone, antes adicione a dash à Tela de Início (Safari › Compartilhar › Adicionar à Tela de Início) e abra pelo ícone.</p>
            <div className="flex flex-wrap gap-2">
              <input value={nome} onChange={(e) => setNome(e.target.value)} className="campo w-48" aria-label="Nome do aparelho" placeholder="nome do aparelho" />
              <button className="botao-pri h-11" disabled={ocupado || !info?.chave} onClick={ativar}>{ocupado ? 'Ativando…' : 'Ativar e cadastrar este aparelho'}</button>
              <button className="botao-sec h-11" onClick={async () => { const r = await post({ acao: 'testar' }); const j = await r.json(); setMsg(`Teste enviado para ${j.enviados || 0} aparelho(s).`) }}>Mandar teste</button>
            </div>
          </div>
        )}
        {msg && <p className="mt-3 text-sm font-medium text-esmeralda-escuro">{msg}</p>}
        <div className="mt-6 rounded-xl bg-fundo p-4 text-xs leading-relaxed text-apagado">
          <b className="text-tinta">Quando chega:</b> vendas novas do Mercado Livre são conferidas a cada 3 minutos e as da Amazon a cada 30 (as duas lojas só publicam a venda de tempos em tempos, mais ou menos de 2 em 2 horas). Número do WhatsApp é conferido a cada minuto.
        </div>
      </section>
      <section className="cartao p-5">
        <h2 className="titulo-sec">Aparelhos ativados</h2>
        {info?.aparelhos?.length ? (
          <ul className="mt-3 space-y-3">
            {info.aparelhos.map((a) => (
              <li key={a.id} className="rounded-xl border border-borda p-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{a.nome || 'Aparelho'}</span>
                  <button className="text-xs text-perigo hover:underline" onClick={async () => { await post({ acao: 'remover', id: a.id }); carregar() }}>remover</button>
                </div>
                <div className="text-[11px] text-apagado">desde {a.desde}{a.ultimo_envio ? ` · último aviso ${a.ultimo_envio}` : ''}</div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {TIPOS.map(([t, n, d]) => (
                    <button key={t} title={d} onClick={() => trocar(a, t)} aria-pressed={a.tipos.includes(t)}
                      className={`rounded-full border px-2.5 py-1 text-xs font-medium ${a.tipos.includes(t) ? 'border-esmeralda bg-esmeralda-fundo text-esmeralda-escuro' : 'border-borda text-apagado'}`}>
                      {a.tipos.includes(t) ? '✓ ' : ''}{n}
                    </button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        ) : <p className="mt-3 text-sm text-apagado">Nenhum aparelho ainda.</p>}
      </section>
    </div>
  )
}

'use client'
// 30/11 Julio: "cria uma opção que eu clico e já habilita e configura as notificações no celular".
// Um toque: pede permissão, registra o service worker, assina o push com todos os tipos e manda um teste.

export const TODOS_TIPOS = ['vendas', 'numeros', 'conexoes']

function b64(s: string) {
  const p = '='.repeat((4 - (s.length % 4)) % 4)
  const raw = atob((s + p).replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)))
}

const post = (corpo: unknown) =>
  fetch('/api/painel/push', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })

export type Suporte = 'ok' | 'ios-instalar' | 'nao'

export function suporteAvisos(): Suporte {
  if (typeof window === 'undefined') return 'nao'
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent)
  const instalado = window.matchMedia('(display-mode: standalone)').matches || (navigator as any).standalone
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) return ios && !instalado ? 'ios-instalar' : 'nao'
  return 'ok'
}

export function nomeAparelho() {
  const ua = navigator.userAgent
  if (/iphone/i.test(ua)) return 'iPhone'
  if (/ipad/i.test(ua)) return 'iPad'
  const m = ua.match(/Android[^;]*;\s*([^;)]+?)(?:\sBuild|\))/i)
  if (m) return m[1].trim().slice(0, 30)
  return /android/i.test(ua) ? 'Android' : 'Computador'
}

/** Este aparelho já recebe? (tem assinatura no navegador e permissão dada) */
export async function jaAtivado() {
  try {
    if (suporteAvisos() !== 'ok' || Notification.permission !== 'granted') return false
    const reg = await navigator.serviceWorker.getRegistration('/sw.js')
    return !!(await reg?.pushManager.getSubscription())
  } catch {
    return false
  }
}

export async function ativarAvisos(): Promise<{ ok: boolean; msg: string }> {
  const s = suporteAvisos()
  if (s === 'ios-instalar') return { ok: false, msg: 'No iPhone, primeiro adicione a dash à Tela de Início (Safari › Compartilhar › Adicionar à Tela de Início) e abra pelo ícone.' }
  if (s === 'nao') return { ok: false, msg: 'Este navegador não aceita notificações. No Android use o Chrome.' }
  const perm = await Notification.requestPermission()
  if (perm !== 'granted') return { ok: false, msg: 'Você não liberou as notificações. Libere nas configurações do site (cadeado ao lado do endereço) e toque de novo.' }
  const info = await fetch('/api/painel/push').then((r) => r.json())
  if (!info?.chave) return { ok: false, msg: 'O servidor de avisos não respondeu. Tente de novo em 1 minuto.' }
  const reg = await navigator.serviceWorker.register('/sw.js')
  await navigator.serviceWorker.ready
  const sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64(info.chave) }))
  const r = await post({ acao: 'assinar', assinatura: sub.toJSON(), tipos: TODOS_TIPOS, nome: nomeAparelho() })
  if (!r.ok) return { ok: false, msg: 'O servidor não aceitou o aparelho. Tente de novo.' }
  await post({ acao: 'testar' })
  try { localStorage.setItem('avisos-ativados', '1') } catch { /* sem localStorage */ }
  return { ok: true, msg: 'Pronto: avisos ligados neste aparelho (vendas, número do WhatsApp e conexões). Mandei um teste agora.' }
}

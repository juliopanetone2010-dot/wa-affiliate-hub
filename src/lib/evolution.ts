/**
 * Cliente HTTP mínimo para Evolution API (self-hosted no Hetzner).
 * Endpoints usados:
 *  POST /instance/start      -> conecta/instancia (gera QR)
 *  GET  /instance/status/:instanceName
 *  POST /message/sendText/:instanceName
 *  POST /message/sendMedia/:instanceName
 *  GET  /group/find/:instanceName?remoteJid=...
 */

const BASE = process.env.EVOLUTION_URL!
const API_KEY = process.env.EVOLUTION_API_KEY!

async function evoRequest(
  path: string,
  opts: { method?: 'GET' | 'POST'; body?: any; instanceName?: string } = {}
) {
  const method = opts.method ?? 'GET'
  const url = `${BASE}${path}`
  const headers: Record<string, string> = {
    apikey: API_KEY,
    'Content-Type': 'application/json',
  }
  const init: RequestInit = { method, headers }
  if (opts.body && method === 'POST') init.body = JSON.stringify(opts.body)
  const res = await fetch(url, init)
  if (!res.ok) {
    const txt = await res.text().catch(() => '')
    throw new Error(`Evolution ${method} ${path} failed: ${res.status} ${txt}`)
  }
  return res.json().catch(() => ({}))
}

/** Conecta/inicializa a instância (cria QR code) */
export async function instanceStart(instanceName: string) {
  return evoRequest('/instance/start', {
    method: 'POST',
    body: { instanceName, qrcode: true, number: {} },
  })
}

/** Status da instância */
export async function instanceStatus(instanceName: string) {
  return evoRequest(`/instance/status/${instanceName}`)
}

/** Envia texto para um grupo (ou contato) */
export async function sendText(params: {
  instanceName: string
  remoteJid: string
  text: string
  linkPreview?: boolean
}) {
  return evoRequest(`/message/sendText/${params.instanceName}`, {
    method: 'POST',
    body: {
      number: params.remoteJid,
      text: params.text,
      linkPreview: params.linkPreview ?? true,
    },
  })
}

/** Busca metadados do grupo */
export async function groupFind(instanceName: string, remoteJid: string) {
  return evoRequest(`/group/find/${instanceName}?remoteJid=${encodeURIComponent(remoteJid)}`)
}

/** Lista participantes do grupo */
export async function groupParticipants(instanceName: string, remoteJid: string) {
  return evoRequest(`/group/participants/${instanceName}`, {
    method: 'POST',
    body: { groupJid: remoteJid },
  })
}

/** Valida webhook recebido (header x-signature ou custom) */
export async function validateWebhookSignature(signature: string | undefined, body: string) {
  // Simple HMAC-style check if configured; otherwise accept from trusted proxy
  if (!process.env.EVOLUTION_WEBHOOK_SECRET) return true
  const crypto = await import('node:crypto')
  const expected = crypto
    .createHmac('sha256', process.env.EVOLUTION_WEBHOOK_SECRET)
    .update(body)
    .digest('hex')
  return signature === expected || signature === `sha256=${expected}`
}

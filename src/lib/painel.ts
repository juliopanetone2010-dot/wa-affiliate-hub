import 'server-only'

const URL_API = process.env.PAINEL_API_URL || 'https://grupo.conferidos.com/painel-api/'
const TOKEN = process.env.PAINEL_API_TOKEN || ''

export class ErroPainel extends Error {}

/** Lê uma rota da API do VPS. `rota` sem barra inicial: 'resumo', 'posts?funil=casa'. */
export async function painel<T = any>(rota: string, init?: { method?: string; body?: unknown }): Promise<T> {
  const [caminho, qs] = rota.split('?')
  const url = `${URL_API}?p=/${caminho}${qs ? '&' + qs : ''}`
  const res = await fetch(url, {
    method: init?.method || 'GET',
    headers: { Authorization: `Bearer ${TOKEN}`, 'Content-Type': 'application/json' },
    body: init?.body ? JSON.stringify(init.body) : undefined,
    cache: 'no-store',
  })
  if (!res.ok) throw new ErroPainel(`API do VPS respondeu ${res.status} em /${caminho}`)
  return res.json()
}

export async function painelSeguro<T = any>(rota: string): Promise<{ dados: T | null; erro: string | null }> {
  try {
    return { dados: await painel<T>(rota), erro: null }
  } catch (e) {
    return { dados: null, erro: e instanceof Error ? e.message : String(e) }
  }
}

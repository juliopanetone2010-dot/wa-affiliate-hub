import 'server-only'

const URL_API = process.env.PAINEL_API_URL || 'https://grupo.conferidos.com/painel-api/'
const TOKEN = process.env.PAINEL_API_TOKEN || ''

export class ErroPainel extends Error {}

/** Lê uma rota da API do VPS. `rota` sem barra inicial: 'resumo', 'posts?funil=casa'. */
export async function painel<T = any>(rota: string, init?: { method?: string; body?: unknown }): Promise<T> {
  const [caminho, qs] = rota.split('?')
  const url = `${URL_API}?p=/${caminho}${qs ? '&' + qs : ''}`
  const metodo = init?.method || 'GET'
  // leitura tenta de novo quando o proxy do VPS falha de passagem (502/503/504 ou rede); pedido (POST) nunca repete
  for (let tentativa = 0; ; tentativa++) {
    let res: Response
    try {
      res = await fetch(url, {
        method: metodo,
        headers: { Authorization: `Bearer ${TOKEN}`, 'Content-Type': 'application/json' },
        body: init?.body ? JSON.stringify(init.body) : undefined,
        cache: 'no-store',
      })
    } catch (e) {
      if (metodo === 'GET' && tentativa < 2) { await new Promise((r) => setTimeout(r, 400)); continue }
      throw new ErroPainel(`não consegui falar com o VPS em /${caminho}`)
    }
    if (res.ok) return res.json()
    if (metodo === 'GET' && tentativa < 2 && res.status >= 502) { await new Promise((r) => setTimeout(r, 400)); continue }
    const j = await res.json().catch(() => null)
    throw new ErroPainel(j?.erro || `API do VPS respondeu ${res.status} em /${caminho}`)
  }
}

export async function painelSeguro<T = any>(rota: string): Promise<{ dados: T | null; erro: string | null }> {
  try {
    return { dados: await painel<T>(rota), erro: null }
  } catch (e) {
    return { dados: null, erro: e instanceof Error ? e.message : String(e) }
  }
}

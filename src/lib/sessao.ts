// Sessão simples: cookie com o SHA-256 da senha da dash (DASHBOARD_PASSWORD).
export const COOKIE = 'painel_sessao'

export async function hashSenha(senha: string) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('painel:' + senha))
  return Array.from(new Uint8Array(buf)).map((b) => b.toString(16).padStart(2, '0')).join('')
}

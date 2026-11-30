import { NextResponse } from 'next/server'
import { COOKIE, hashSenha } from '@/lib/sessao'

export async function POST(req: Request) {
  const form = await req.formData()
  const senha = String(form.get('senha') || '')
  const certa = process.env.DASHBOARD_PASSWORD
  const url = new URL(req.url)
  if (!certa || senha !== certa) return NextResponse.redirect(new URL('/login?erro=1', url), 303)
  const res = NextResponse.redirect(new URL('/', url), 303)
  res.cookies.set(COOKIE, await hashSenha(certa), { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: 60 * 60 * 24 * 30 })
  return res
}

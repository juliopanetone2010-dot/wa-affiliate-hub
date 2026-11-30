import { NextResponse, type NextRequest } from 'next/server'
import { COOKIE, hashSenha } from '@/lib/sessao'

export async function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl
  if (pathname.startsWith('/login') || pathname.startsWith('/api/login') || pathname.startsWith('/r/') ||
      pathname.startsWith('/api/cron') || pathname.startsWith('/api/webhooks')) return NextResponse.next()
  const senha = process.env.DASHBOARD_PASSWORD
  const ok = senha && req.cookies.get(COOKIE)?.value === (await hashSenha(senha))
  if (ok) return NextResponse.next()
  if (pathname.startsWith('/api/')) return NextResponse.json({ erro: 'login' }, { status: 401 })
  const url = req.nextUrl.clone()
  url.pathname = '/login'
  return NextResponse.redirect(url)
}

export const config = { matcher: ['/((?!_next/static|_next/image|favicon.ico|icon.svg|sw.js|manifest.webmanifest|icons/).*)'] }

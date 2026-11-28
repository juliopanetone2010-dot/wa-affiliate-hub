import { NextRequest } from 'next/server'
import { createHmac, timingSafeEqual } from 'node:crypto'

const PASSWORD = process.env.DASHBOARD_PASSWORD || ''
const SECRET = process.env.APP_SECRET || 'dev-secret'

function safeEqual(a: string, b: string) {
  const ab = Buffer.from(a)
  const bb = Buffer.from(b)
  if (ab.length !== bb.length) return false
  return timingSafeEqual(ab, bb)
}

export function signSession(value: string): string {
  return createHmac('sha256', SECRET).update(value).digest('hex')
}

/** Verifica login. Aceita: header Authorization: Bearer <DASHBOARD_PASSWORD> ou cookie. */
export function isAuthorized(req: NextRequest): boolean {
  const auth = req.headers.get('authorization') ?? ''
  if (auth.startsWith('Bearer ')) {
    return safeEqual(auth.slice(7), PASSWORD)
  }
  const cookie = req.cookies.get('auth')?.value
  if (cookie && PASSWORD) {
    return safeEqual(cookie, signSession(PASSWORD))
  }
  return false
}

/** Verifica cron secret (Vercel Cron envia Authorization: Bearer ${CRON_SECRET}) */
export function isCronAuthorized(req: NextRequest): boolean {
  const secret = process.env.CRON_SECRET
  if (!secret) return true
  const auth = req.headers.get('authorization') ?? ''
  return auth === `Bearer ${secret}`
}

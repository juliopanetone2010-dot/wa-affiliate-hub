import { NextRequest, NextResponse } from 'next/server'
import prisma from '@/lib/db'

export const runtime = 'nodejs'

/**
 * Redirecionador de links de afiliado com rastreamento de cliques.
 * Uso: /r/[slug]  -> 302 para o URL final (com tag de afiliado), registrando click.
 */
export async function GET(
  req: NextRequest,
  { params }: { params: Promise<{ slug: string }> }
) {
  const { slug } = await params
  const link = await prisma.affiliateLink.findUnique({ where: { slug } })
  if (!link) {
    return NextResponse.redirect(new URL('/', req.url))
  }

  await prisma.$transaction([
    prisma.linkClick.create({
      data: {
        linkId: link.id,
        ip: req.headers.get('x-forwarded-for')?.split(',')[0] ?? null,
        ua: req.headers.get('user-agent') ?? null,
        referrer: req.headers.get('referer') ?? null,
      },
    }),
    prisma.affiliateLink.update({
      where: { id: link.id },
      data: { clicks: { increment: 1 } },
    }),
  ])

  return NextResponse.redirect(link.targetUrl, { status: 302 })
}

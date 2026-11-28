import { NextRequest, NextResponse } from 'next/server'
import prisma from '@/lib/db'
import { validateWebhookSignature } from '@/lib/evolution'

export const runtime = 'nodejs'

/**
 * Webhook da Evolution API.
 * Configurar na Evolution: POST /webhook/set/:instanceName
 * events: ["GROUP_PARTICIPANTS_UPDATE","GROUPS_UPSERT","MESSAGES_UPSERT","CONNECTION_UPDATE"]
 *
 * Rota: POST /api/webhooks/evolution?secret=...
 */
export async function POST(req: NextRequest) {
  const raw = await req.text()
  const signature = req.headers.get('x-signature') ?? undefined
  const secret = req.nextUrl.searchParams.get('secret')

  if (process.env.EVOLUTION_WEBHOOK_SECRET && secret !== process.env.EVOLUTION_WEBHOOK_SECRET) {
    if (!(await validateWebhookSignature(signature, raw))) {
      return NextResponse.json({ error: 'invalid signature' }, { status: 401 })
    }
  }

  let payload: any
  try {
    payload = JSON.parse(raw)
  } catch {
    return NextResponse.json({ error: 'invalid json' }, { status: 400 })
  }

  const { event, instance, data } = payload

  // localiza o número/instância no banco
  const number = await prisma.whatsAppNumber.findUnique({
    where: { instanceName: instance },
    include: { groups: true },
  })
  if (!number) {
    return NextResponse.json({ ok: true, ignored: 'unknown instance' })
  }

  try {
    switch (event) {
      case 'GROUP_PARTICIPANTS_UPDATE':
      case 'group-participants.update':
        await handleParticipantsUpdate(number.id, data)
        break
      case 'GROUPS_UPSERT':
      case 'groups.upsert':
        await handleGroupsUpsert(number.id, number.accountId, data)
        break
      case 'MESSAGES_UPSERT':
      case 'messages.upsert':
        await handleMessageUpsert(number.id, number.accountId, data)
        break
    }
  } catch (e: any) {
    console.error('webhook handler error', e)
    return NextResponse.json({ ok: false, error: e.message }, { status: 500 })
  }

  return NextResponse.json({ ok: true })
}

async function resolveGroup(numberId: string, remoteJid: string, name?: string) {
  let group = await prisma.group.findUnique({
    where: { numberId_remoteJid: { numberId, remoteJid } },
  })
  if (!group) {
    group = await prisma.group.create({
      data: { numberId, accountId: (await prisma.whatsAppNumber.findUnique({ where: { id: numberId } }))!.accountId, remoteJid, name: name ?? remoteJid, kind: 'TARGET' },
    })
  }
  return group
}

async function handleParticipantsUpdate(numberId: string, data: any) {
  const remoteJid: string = data.id
  const action: string = data.action // add | remove | promote | demote
  const participants: string[] = data.participants ?? []

  const group = await resolveGroup(numberId, remoteJid)

  const typeMap: Record<string, string> = {
    add: 'JOIN',
    remove: 'LEAVE',
    promote: 'PROMOTE',
    demote: 'DEMOTE',
  }
  const type = typeMap[action] ?? 'OTHER'

  for (const jid of participants) {
    const phone = jid.split('@')[0].replace(/[^0-9]/g, '')

    await prisma.groupEvent.create({
      data: {
        groupId: group.id,
        type,
        jid,
        phone,
        source: 'evolution',
        raw: data,
      },
    })

    if (type === 'JOIN') {
      await prisma.groupMember.upsert({
        where: { groupId_jid: { groupId: group.id, jid } },
        create: { groupId: group.id, jid, phone, isActive: true },
        update: { isActive: true, leftAt: null },
      })
    } else if (type === 'LEAVE') {
      await prisma.groupMember.updateMany({
        where: { groupId: group.id, jid },
        data: { isActive: false, leftAt: new Date() },
      })
    }
  }
}

async function handleGroupsUpsert(numberId: string, accountId: string, data: any) {
  const list = Array.isArray(data) ? data : [data]
  for (const g of list) {
    const remoteJid = g.id
    if (!remoteJid) continue
    await prisma.group.upsert({
      where: { numberId_remoteJid: { numberId, remoteJid } },
      create: { numberId, accountId, remoteJid, name: g.subject ?? remoteJid },
      update: { name: g.subject ?? undefined },
    })
  }
}

async function handleMessageUpsert(numberId: string, accountId: string, data: any) {
  // data: { key: { remoteJid, fromMe, id }, message: {...}, pushName }
  const remoteJid = data?.key?.remoteJid
  const fromMe = data?.key?.fromMe
  if (!remoteJid || fromMe) return
  if (!remoteJid.endsWith('@g.us')) return

  const text =
    data.message?.conversation ||
    data.message?.extendedTextMessage?.text ||
    data.message?.imageMessage?.caption ||
    ''
  if (!text) return

  // verifica se esse grupo é SOURCE de alguma regra de espelhamento
  const group = await prisma.group.findUnique({
    where: { numberId_remoteJid: { numberId, remoteJid } },
    include: { mirrorRules: { where: { enabled: true } } },
  })
  if (!group || group.kind !== 'SOURCE') return

  await prisma.offer.upsert({
    where: { id: `msg_${data.key.id}` },
    create: {
      id: `msg_${data.key.id}`,
      accountId,
      title: text.slice(0, 120),
      description: text,
      sourceUrl: extractFirstUrl(text) ?? '',
      imageUrl: data.message?.imageMessage?.url,
      store: detectStore(text),
      niche: group.niche,
      rawPayload: data,
      status: 'READY',
    },
    update: {},
  }).catch(() => {})
}

function extractFirstUrl(text: string): string | null {
  const m = text.match(/https?:\/\/[^\s]+/i)
  return m?.[0] ?? null
}

function detectStore(text: string): string {
  if (/mercadolivre|mercadolivre\.com|ml\.com/i.test(text)) return 'mercado_livre'
  if (/amazon|amzn|a\.co/i.test(text)) return 'amazon'
  return 'outro'
}

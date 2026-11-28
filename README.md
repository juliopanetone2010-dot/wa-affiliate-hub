# WA Affiliate Hub

Sistema completo para monitorar grupos WhatsApp, espelhar ofertas com link de afiliado,
postar promoções agendadas e acompanhar ganhos/ROI (Mercado Livre + Amazon + Meta Ads).

Roda na **Vercel** (frontend + API + banco PostgreSQL + cron) e na **Hetzner** (Evolution API + WhatsApp).

## Arquitetura

```
Vercel (Next.js 15 + Prisma + PostgreSQL + Cron)
  ├── Dashboard: números, grupos, nichos, campanhas
  ├── Webhook: recebe eventos da Evolution API (join/leave, grupos, mensagens)
  ├── Link redirect /r/[slug]: rastreia cliques de afiliado
  ├── Cron mirror: espelha ofertas de grupos SOURCE para grupos TARGET
  └── Cron sync-meta: puxa gastos/leads do Meta Ads para cálculo de ROI

Hetzner (VPS — Docker Compose)
  └── Evolution API + Baileys (controla seu WhatsApp)
```

## Configurar (resumo)

1. **Hetzner**: suba o `docker-compose.yml` com `.env.hetzner`.
   - Anote a URL pública (ex: `https://wa.seudominio.com`) e a `EVOLUTION_API_KEY`.
2. **Vercel**: importe este repo, defina variáveis em `.env` (veja `.env.example`).
   - `EVOLUTION_URL` = URL da Evolution no Hetzner
   - `EVOLUTION_API_KEY` = mesma do Hetzner
   - `DATABASE_URL` = Vercel Postgres / Neon / Supabase
   - `ML_AFFILIATE_ID`, `AMAZON_TAG` = seus IDs de afiliado
   - `META_ACCESS_TOKEN`, `META_AD_ACCOUNT_ID` = para ROI no Face Ads
3. No **Mercado Livre** (já logado no seu Chrome): `mercadolivre.com.br/afiliados` — pegue o ID de afiliado.
4. Na **Amazon Associados** (já logado): `associados.amazon.com.br` — tag é `gta6dicas-20`.
5. Conecte cada número na Evolution API (leia o QR pelo WhatsApp do celular).
6. Na Evolution API, configure o webhook de cada instância apontando para:
   `https://seu-app.vercel.app/api/webhooks/evolution?secret=SEU_SECRET`
   Eventos: `GROUP_PARTICIPANTS_UPDATE`, `GROUPS_UPSERT`, `MESSAGES_UPSERT`.

## Nichos configurados no seu navegador (já confirmados)

- **Eletrodomésticos / coisas de casa**
- **Mercado / supermercado / casa**

## GitHub

Usuário conectado no Chrome: `juliopanetone2010-dot`
Crie o repo `wa-affiliate-hub` e faça push deste código.

## Acesso ao dashboard

Autenticação simples por senha (`DASHBOARD_PASSWORD`).
Outro Claude ou você mesmo consegue ler as rotas da API e entender tudo — a documentação está neste README e o código está comentado.

## Deploy

```bash
# local
npm install
cp .env.example .env   # preencha seus valores
npx prisma db push
npm run dev

# deploy
git push vercel main   # ou conectar o repo GitHub na Vercel
# depois: Vercel Dashboard → Settings → Crons (ativar os 2 cron jobs)
```

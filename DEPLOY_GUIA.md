# 🚀 Guia de Deploy — WA Affiliate Hub

Este arquivo é para **você ou outro Claude** continuar o trabalho sem precisar de mim.

---

## 1. O que está neste repositório

Sistema completo de monitoramento de grupos WhatsApp + espelhamento de ofertas + links de afiliado (Mercado Livre e Amazon) + ROI Meta Ads.

**Stack:** Next.js 15 + Prisma + PostgreSQL (Vercel) + Tailwind CSS.

**Arquivos principais:**

| Arquivo | O que faz |
|---------|-----------|
| `prisma/schema.prisma` | Banco de dados: contas, números WhatsApp, grupos, membros, eventos, espelhamento, ofertas, links, cliques, campanhas, receitas, gastos Meta Ads |
| `src/app/api/webhooks/evolution/route.ts` | Recebe eventos da Evolution API (JOIN/LEAVE de grupos, mensagens, grupos criados) |
| `src/app/api/cron/mirror/route.ts` | A cada 10 min, lê ofertas READY e posta nos grupos TARGET com link de afiliado |
| `src/app/api/cron/sync-meta/route.ts` | Diariamente puxa gastos/leads do Meta Ads para cálculo de ROI |
| `src/app/r/[slug]/route.ts` | Redirect de link afiliado com rastreamento de clique |
| `src/lib/evolution.ts` | Cliente HTTP para Evolution API |
| `src/lib/affiliate.ts` | Gera links de afiliado ML e Amazon |
| `src/lib/meta-ads.ts` | Insights da Meta Marketing API |
| `src/lib/mirror.ts` | Motor de espelhamento de ofertas |
| `docker-compose.yml` | Evolution API + MongoDB + Redis (rodar no Hetzner) |
| `.env.example` | Variáveis de ambiente da Vercel |
| `.env.hetzner` | Variáveis de ambiente do servidor Hetzner |
| `CONFIGURACAO_HETZNER.md` | Passo a passo para subir a Evolution API no Hetzner |
| `README.md` | Documentação geral do sistema |

---

## 2. Deploy na Vercel (Frontend + API + Banco)

### 2.1 Importar o repositório

1. Acesse `https://vercel.com/teste-00af`
2. Clique em **"Create New" → "Project"**
3. Importe: `juliopanetone2010-dot/wa-affiliate-hub`
4. Framework preset: **Next.js**
5. Build command: `npm run build`
6. Install command: `npm install`
7. Output directory: `.next`
8. Clique em **Deploy**

### 2.2 Criar banco de dados

No dashboard da Vercel:
1. Vá em **Storage → Create Database → PostgreSQL**
2. Conecte ao projeto `wa-affiliate-hub`
3. Copie a `DATABASE_URL`

### 2.3 Variáveis de ambiente

Vá em **Settings → Environment Variables** e preencha:

```
DATABASE_URL=<string do PostgreSQL da Vercel>
DIRECT_URL=<mesmo valor acima>
APP_URL=https://<seu-app>.vercel.app
DASHBOARD_PASSWORD=qualquer senha forte
ML_AFFILIATE_ID=<seu ID de afiliado do Mercado Livre>
AMAZON_TAG=gta6dicas-20
AMAZON_STORE_ID=<opcional>
EVOLUTION_URL=http://<IP_DO_HETZNER>:8080
EVOLUTION_API_KEY=sua_chave_forte
EVOLUTION_WEBHOOK_SECRET=sua_outra_chave_forte
META_ACCESS_TOKEN=<seu token do Meta Business>
META_AD_ACCOUNT_ID=act_1234567890
CRON_SECRET=sua_chave_forte
```

### 2.4 Ativar Cron jobs

Vá em **Settings → Crons** e ative:
- `*/10 * * * *` → `/api/cron/mirror`
- `0 9 * * *` → `/api/cron/sync-meta`

---

## 3. Evolution API no Hetzner (Servidor)

Rodar no servidor `178.105.175.210` (projeto Chat bot) ou em qualquer outro servidor Ubuntu.

```bash
# 1. Entrar no servidor (Console do navegador ou SSH)
ssh root@178.105.175.210

# 2. Instalar Docker
apt update && apt install -y curl git ca-certificates gnupg lsb-release
curl -fsSL https://get.docker.com | sh

# 3. Instalar Docker Compose
curl -L "https://github.com/docker/compose/releases/download/v2.24.5/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose

# 4. Clonar o projeto
cd /opt
git clone https://github.com/juliopanetone2010-dot/wa-affiliate-hub.git
cd wa-affiliate-hub

# 5. Configurar .env
cp .env.hetzner .env
nano .env
# Preencha:
# EVOLUTION_API_KEY=sua_chave_forte
# EVOLUTION_WEBHOOK_SECRET=sua_outra_chave_forte

# 6. Subir
docker-compose up -d
```

### 3.1 Conectar o WhatsApp

1. Acesse `http://178.105.175.210:8080` no navegador
2. Crie uma instância na Evolution API
3. Leia o QR Code com o WhatsApp do celular
4. Aguarde status `online`

### 3.2 Configurar Webhook

Na Evolution API, vá em **Webhooks** da instância:

```
URL: https://<SEU_APP>.vercel.app/api/webhooks/evolution?secret=<EVOLUTION_WEBHOOK_SECRET>
Events: GROUP_PARTICIPANTS_UPDATE, GROUPS_UPSERT, MESSAGES_UPSERT, CONNECTION_UPDATE
```

---

## 4. Para o outro Claude continuar

Este repositório foi feito para ser lido e continuado por outro Claude:

- **APIs expostas:** `/api/webhooks/evolution`, `/api/cron/mirror`, `/api/cron/sync-meta`, `/r/[slug]`
- **Banco:** Prisma com modelos documentados no `schema.prisma`
- **Variáveis:** `.env.example` e `.env.hetzner`
- **Deploy:** `vercel.json` com crons configurados
- **Hetzner:** `docker-compose.yml` e `CONFIGURACAO_HETZNER.md`

Não é necessário conhecer o projeto anterior. Tudo está comentado no código.

---

## 5. Nichos já configurados

- Eletrodomésticos / coisas de casa
- Mercado / supermercado / casa

Você pode adicionar mais nichos no dashboard ou diretamente no banco (`Offer` com `store` = `mercado_livre` ou `amazon`).

---

**Pronto.** Quando precisar mexer, é só entrar neste repositório, ler o `README.md` e o `DEPLOY_GUIA.md`, e continuar.

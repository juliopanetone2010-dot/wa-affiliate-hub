# Configuração da Evolution API no Hetzner (Projeto Chat bot)

## Projeto selecionado
- **Nome no Hetzner Console:** Chat bot
- **Project ID:** 14579634
- **Servidor:** 1 servidor, 2 IPs primários
- **URL de acesso:** https://console.hetzner.com/projects/14579634

## Passo a passo para rodar a Evolution API

### 1. SSH no servidor (Hetzner)
```bash
ssh root@<IP_PRIMARIO_DO_SERVIDOR>
```
(Ip fornecido no painel do Hetzner Console para o projeto Chat bot)

### 2. Clonar e subir a Evolution API
```bash
# Entrar no servidor
cd /opt
git clone https://github.com/juliopanetone2010-dot/wa-affiliate-hub.git
cd wa-affiliate-hub

# Copiar .env e ajustar
cp .env.hetzner .env
# Editar .env com:
# EVOLUTION_API_KEY=sua_senha_forte
# EVOLUTION_WEBHOOK_SECRET=sua_outra_senha_forte
# EVOLUTION_URL=https://SEU_APP.vercel.app (URL pública da Vercel deployada)

# Subir com Docker Compose
docker-compose up -d
```

### 3. Acessar a Evolution API
- URL pública: `http://<IP_PRIMARIO>:8080` (ou HTTPS com Cloudflare/Túnel)
- Docs: `http://<IP>:8080/docs`
- Health check: `http://<IP>:8080/health`

### 4. Configurar Webhook na Evolution API
No painel da Evolution API, vá em **Webhooks** e configure:
- **URL:** `https://SEU_APP.vercel.app/api/webhooks/evolution?secret=SEU_SECRET`
- **Events:** `GROUP_PARTICIPANTS_UPDATE`, `GROUPS_UPSERT`, `MESSAGES_UPSERT`, `CONNECTION_UPDATE`
- **Secret:** mesma string definida em `EVOLUTION_WEBHOOK_SECRET` no `.env`

### 5. Conectar o número WhatsApp
- Na Evolution API, vá em **Instances**
- Clique em **Start** no número que deseja conectar
- O QR Code aparecerá — leia pelo WhatsApp do celular
- Aguardar status `online` (pode levar alguns minutos na primeira vez)

### 6. Testar
```bash
# Enviar mensagem de teste
curl -X POST "http://<IP>:8080/message/sendText/<INSTANCE_NAME>" \
  -H "apikey: <EVOLUTION_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{"number": "<55WhatsApp>@c.us", "text": "Teste do sistema WA Affiliate Hub"}'
```

## Arquivos incluídos neste projeto

| Arquivo | Descrição |
|---------|-----------|
| `docker-compose.yml` | Serviço Evolution API + MongoDB + Redis |
| `.env.hetzner` | Modelo de variáveis (API key, webhook secret) |
| `src/lib/evolution.ts` | Cliente TypeScript para chamar a Evolution API |
| `src/app/api/webhooks/evolution/route.ts` | Webhook receiver na Vercel (recebe GROUP_PARTICIPANTS_UPDATE, GROUPS_UPSERT, MESSAGES_UPSERT) |
| `README.md` | Documentação completa do sistema |

## Para o outro Claude ler / mexer

Este repositório foi criado para que **outro Claude (ou você) possa entrar, ler o código, entender as APIs e continuar o trabalho** sem depender do PC. As rotas principais são:

1. **`/api/webhooks/evolution`** — recebe eventos da Evolution e dispara para o banco
2. **`/api/cron/mirror`** — a cada 10 min, lê ofertas READY e posta nos grupos TARGET
3. **`/api/cron/sync-meta`** — diariamente puxa gastos/leads do Meta Ads
4. **`/r/[slug]`** — redirect de link afiliado com rastreamento de clique
5. **Dashboard** — login via `Authorization: Bearer ${DASHBOARD_PASSWORD}`, vê grupos, números, eventos, ofertas, ROI

## Próximos passos (após subir a Evolution)

1. Entre no dashboard (`vercel.com/teste-00af`), autentique com `DASHBOARD_PASSWORD`
2. Crie números WhatsApp no sistema (cadastre o nome da instância, associe ao projeto Chat bot)
3. Configure as regras de **espelhamento**: qual grupo de SOURCE ler → qual grupo de TARGET postar
4. Cadastre seus IDs: `ML_AFFILIATE_ID` (Mercado Livre) e `AMAZON_TAG` (Amazon)
5. Conecte `META_ACCESS_TOKEN` para ROI dos anúncios

Pronto. Quando precisar mexer de outro Claude, basta entrar neste repositório, ler os arquivos e o código estará comentado o suficiente para continuar.

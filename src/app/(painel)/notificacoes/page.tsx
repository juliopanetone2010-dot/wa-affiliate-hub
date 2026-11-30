import { Cabecalho } from '@/components/ui'
import Notificacoes from '@/components/Notificacoes'

export default function PaginaNotificacoes() {
  return (
    <>
      <Cabecalho titulo="Notificações" sub="Avisos no celular quando entra venda ou um número cai"
        ajuda="A dash vira um app no celular e o servidor manda o aviso (Web Push), mesmo com a dash fechada. Ative em cada aparelho. Em cada um dá para escolher o que receber: vendas novas do Mercado Livre e queda de número do WhatsApp." />
      <Notificacoes />
    </>
  )
}

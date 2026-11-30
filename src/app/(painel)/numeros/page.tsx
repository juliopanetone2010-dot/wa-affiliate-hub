import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho } from '@/components/ui'
import Numeros from '@/components/Numeros'

export default async function PaginaNumeros() {
  const { dados, erro } = await painelSeguro('whatsapp')
  return (
    <>
      <Cabecalho titulo="Números WhatsApp" sub="Os números conectados no servidor (WAHA). Tudo roda no VPS: o PC pode ficar desligado."
        ajuda="Cada cartão é um número conectado no servidor. O selo “posta nos grupos” mostra qual número o robô usa para mandar as ofertas. Caiu um número? Clique em Conectar (QR) e leia o código no celular em Aparelhos conectados. Para trocar o número que posta, clique em Usar no robô num número conectado. Número novo: dê um nome à sessão e gere o QR." />
      <Aviso erro={erro} />
      {dados && <Numeros inicial={dados.sessoes} robo={dados.robo} />}
    </>
  )
}

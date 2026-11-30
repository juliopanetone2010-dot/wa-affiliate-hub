import { Cabecalho } from '@/components/ui'
import PostarLink from '@/components/PostarLink'

export default function PaginaLink() {
  return (
    <>
      <Cabecalho titulo="Postar link" sub="Cole o link que mandaram e o servidor monta o post com o nosso link de afiliado"
        ajuda="O servidor abre o link (meli.la de qualquer pessoa, página do Mercado Livre ou da Amazon), pega nome, preço, preço antigo e foto, e você confere antes de mandar. No grupo vai sempre o nosso link: meli.la gerado com a nossa conta no ML e, na Amazon, o link completo com a tag conferidosgrupo-20. A Amazon bloqueia o servidor, então nela você preenche preço e foto." />
      <PostarLink />
    </>
  )
}

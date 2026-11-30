import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao } from '@/components/ui'
import { ChaveSoCurto, FormCurl, FormMeta } from '@/components/Conexoes'

function Estado({ x }: { x: any }) {
  if (!x?.conectado) return <span className="pilula bg-slate-100 text-slate-600">não conectado</span>
  if (x.ok === false || x.erro) return <span className="pilula bg-rose-50 text-rose-700" title={x.detalhe || x.erro}>conectado, com erro</span>
  return <span className="pilula bg-esmeralda-fundo text-esmeralda-escuro">conectado</span>
}

export default async function Conexoes() {
  const { dados: d, erro } = await painelSeguro('conexoes')
  const pct = d?.posts_hoje ? Math.round((100 * d.curtos_hoje) / d.posts_hoje) : 0
  return (
    <>
      <Cabecalho titulo="Conexões" sub="Liga o servidor às suas contas para gerar link curto e puxar gasto e comissão sozinho."
        ajuda="Mercado Livre e Amazon não têm API oficial de link curto: o servidor usa a mesma chamada do painel de vocês, com a sessão que você cola aqui (fica só no VPS, protegida, e nunca volta para a dash). Meta Ads tem API oficial: o token de usuário do sistema faz o ROI mostrar o gasto real todo dia." />
      <Aviso erro={erro} />
      {d && (
        <>
          <div className="mb-6 grid gap-4 md:grid-cols-3">
            <div className="cartao p-5">
              <div className="rotulo">Links curtos hoje</div>
              <div className="mt-2 text-3xl font-bold">{pct}%</div>
              <div className="mt-1 text-xs text-apagado">{d.curtos_hoje} de {d.posts_hoje} posts saíram com meli.la ou amzn.to</div>
            </div>
            <div className="cartao p-5 md:col-span-2"><ChaveSoCurto ligado={d.so_curto} /></div>
          </div>
          <div className="grid gap-6 xl:grid-cols-2">
            <Secao titulo="Mercado Livre · meli.la" sub={d.ml.ultimo_ok ? `último link gerado ${d.ml.ultimo_ok} · ${d.ml.gerados || 0} no total` : 'gera o meli.la de cada oferta no servidor'} acao={<Estado x={d.ml} />}>
              {d.ml.detalhe && d.ml.ok === false && <p className="mb-3 rounded-xl bg-rose-50 p-3 text-xs text-rose-800">{d.ml.detalhe}</p>}
              <ol className="mb-4 list-decimal space-y-1 pl-4 text-xs text-apagado">
                <li>No Chrome logado, abra <a className="font-semibold" href="https://www.mercadolivre.com.br/afiliados/linkbuilder" target="_blank" rel="noreferrer">Gerador de links</a> e aperte F12 › aba Rede (Network).</li>
                <li>Gere o link de qualquer produto.</li>
                <li>Clique com o direito na linha <code>createLink</code> › Copiar › Copiar como cURL (bash).</li>
                <li>Cole abaixo. Quando a sessão vencer, a dash avisa e é só repetir.</li>
              </ol>
              <FormCurl tipo="ml" />
            </Secao>
            <Secao titulo="Amazon · amzn.to" sub={d.amazon.ultimo_ok ? `último link gerado ${d.amazon.ultimo_ok}` : 'tag conferidosgrupo-20'} acao={<Estado x={d.amazon} />}>
              {d.amazon.detalhe && d.amazon.ok === false && <p className="mb-3 rounded-xl bg-rose-50 p-3 text-xs text-rose-800">{d.amazon.detalhe}</p>}
              <p className="mb-3 rounded-xl bg-amber-50 p-3 text-xs leading-relaxed text-amber-900">
                Testado em 30/11: a Amazon bloqueia o servidor (responde “Algo deu errado” para o IP do datacenter), então o amzn.to não sai pelo VPS. Os posts da Amazon seguem com o link completo e a tag conferidosgrupo-20, que é o link oficial e conta comissão normalmente. Pode tentar de novo abaixo: se a Amazon liberar, passa a funcionar.
              </p>
              <ol className="mb-4 list-decimal space-y-1 pl-4 text-xs text-apagado">
                <li>Logado no Associados, abra um produto na amazon.com.br com a barra SiteStripe no topo e aperte F12 › Rede.</li>
                <li>Na SiteStripe: Obter link › Texto › Link curto.</li>
                <li>Copie como cURL (bash) a chamada que trouxe o amzn.to e cole abaixo.</li>
              </ol>
              <FormCurl tipo="amazon" />
            </Secao>
            <Secao titulo="Amazon · comissão para o ROI" sub={d.amazon_ganhos?.importado ? `${d.amazon_ganhos.importado.linhas} vendas de ${d.amazon_ganhos.importado.de} a ${d.amazon_ganhos.importado.ate} · lido ${d.amazon_ganhos.importado.quando}` : 'puxa os ganhos da tag conferidosgrupo-20 a cada 30 min'} acao={<Estado x={d.amazon_ganhos} />}>
              {d.amazon_ganhos?.detalhe && d.amazon_ganhos.ok === false && <p className="mb-3 rounded-xl bg-rose-50 p-3 text-xs text-rose-800">{d.amazon_ganhos.detalhe}</p>}
              <p className="mb-3 text-xs leading-relaxed text-apagado">A Amazon não tem API de ganhos para Associados no Brasil. O servidor lê o mesmo relatório que você vê na Central de Associados, com a sessão que você cola aqui, e só conta a tag dos grupos (o site, conferidos-20, fica fora do ROI).</p>
              <ol className="mb-4 list-decimal space-y-1 pl-4 text-xs text-apagado">
                <li>No Chrome logado, abra <a className="font-semibold" href="https://associados.amazon.com.br/home/reports" target="_blank" rel="noreferrer">Central de Associados › Relatórios</a> e aperte F12 › aba Rede (Network).</li>
                <li>Clique na aba <b>Ganhos</b> do relatório e escolha “Últimos 30 dias”.</li>
                <li>Na Rede, digite <code>table</code> no filtro. Clique com o direito na chamada que aparecer (termina em <code>.json</code>) › Copiar › Copiar como cURL (bash).</li>
                <li>Cole abaixo. Quando a sessão vencer, a dash avisa e é só repetir.</li>
              </ol>
              <FormCurl tipo="amazon_ganhos" />
            </Secao>
            <Secao titulo="Meta Ads · gasto diário" sub={d.meta.conectado ? `conta ${d.meta.conta} desde ${d.meta.desde}` : 'deixa o ROI com o gasto real'} acao={<Estado x={d.meta} />}>
              <ol className="mb-4 list-decimal space-y-1 pl-4 text-xs text-apagado">
                <li>Business Manager › Configurações › Usuários do sistema › Adicionar (Admin).</li>
                <li>Atribuir ativos: a conta de anúncio “Conta 03 CONFERIDOS BR”.</li>
                <li>Gerar token › escolha um app › marque <b>ads_read</b> › validade <b>Nunca</b>.</li>
                <li>Cole o token abaixo.</li>
              </ol>
              <FormMeta />
            </Secao>
          </div>
        </>
      )}
    </>
  )
}

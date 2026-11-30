import Link from 'next/link'
import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Funil, Secao, Stat, Vazio } from '@/components/ui'
import { Barras } from '@/components/graficos'
import Icone from '@/components/Icone'
import { brl, num, pct } from '@/lib/formato'

function delta(hoje: number, ontem: number | undefined, maiorMelhor = true) {
  if (!ontem) return undefined
  const d = Math.round(((hoje - ontem) / ontem) * 100)
  return { texto: `${d > 0 ? '+' : ''}${d}% vs ontem a esta hora`, bom: d === 0 ? null : (d > 0) === maiorMelhor }
}

export default async function VisaoGeral() {
  const [r, s, rk] = await Promise.all([painelSeguro('resumo'), painelSeguro('saude'), painelSeguro('ranking?dias=7&horas=6')])
  const d = r.dados
  const sugestoes = (rk.dados?.sugestoes || []).slice(0, 5)
  const evasaoHoje = d && d.entradas_hoje ? Math.round((100 * d.saidas_hoje) / d.entradas_hoje) : null

  return (
    <>
      <Cabecalho titulo="Visão geral" sub={d ? `Atualizado ${d.agora} (Brasília) direto do VPS` : 'Grupos, posts e entradas'}>
        <Link href="/inteligencia" className="botao-pri"><Icone nome="ia" />O que postar agora</Link>
      </Cabecalho>
      <Aviso erro={r.erro} />
      {d && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat rotulo="Membros nos grupos" valor={num(d.membros_total)} icone="pessoas"
              detalhe={<span>{d.grupos.length} grupos ativos</span>} />
            <Stat rotulo="Ofertas postadas hoje" valor={num(d.posts_hoje)} icone="envio" tom="indigo"
              delta={delta(d.posts_hoje, d.ontem_ate_agora?.posts)} detalhe={<span>{d.posts_ultima_hora} na última hora</span>} />
            <Stat rotulo="Entradas hoje" valor={num(d.entradas_hoje)} icone="entrada"
              delta={delta(d.entradas_hoje, d.ontem_ate_agora?.entradas)} detalhe={<span>{d.entradas_anuncio_hoje} vieram de anúncio</span>} />
            <Stat rotulo="Saídas hoje" valor={num(d.saidas_hoje)} icone="saida" tom="rosa"
              delta={delta(d.saidas_hoje, d.ontem_ate_agora?.saidas, false)}
              detalhe={<span>evasão {evasaoHoje == null ? '—' : `${evasaoHoje}%`} das entradas</span>} />
          </div>

          <div className="mt-6 grid gap-6 xl:grid-cols-[1.6fr_1fr]">
            <Secao titulo="Posts por hora" sub="Últimas 24 horas, por funil">
              <Barras dados={d.posts_por_hora} x="hora" series={[
                { chave: 'casa', nome: 'Casa', cor: '#0f9f73' },
                { chave: 'mercado', nome: 'Mercado', cor: '#4f5bd5' },
                { chave: 'perfume', nome: 'Perfume', cor: '#d4891c' },
              ]} />
            </Secao>
            <Secao titulo="Postar agora" sub="Em alta nos concorrentes e fora dos nossos grupos há 48 h"
              acao={<Link href="/inteligencia" className="text-xs font-semibold text-esmeralda-escuro hover:underline">ver tudo</Link>}>
              {sugestoes.length ? (
                <ul className="space-y-3">
                  {sugestoes.map((x: any) => (
                    <li key={x.chave} className="flex items-start gap-3">
                      <span className="num grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-esmeralda-fundo text-xs font-bold text-esmeralda-escuro">{x.n_grupos}</span>
                      <div className="min-w-0">
                        <div className="truncate text-[13px] font-semibold">{x.nome}</div>
                        <div className="text-[11px] text-apagado">{brl(x.menor)} · {x.nicho} · {x.loja || 'loja?'}</div>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : <Vazio texto={rk.erro || 'Nada em alta agora.'} />}
            </Secao>
          </div>

          <Secao className="mt-6" titulo="Grupos" sub="Entradas e saídas vêm da contagem de membros (membros.jsonl)">
            <div className="-mx-5 overflow-x-auto">
              <table className="tabela">
                <thead>
                  <tr><th>Grupo</th><th>Funil</th><th className="text-right">Membros</th><th className="text-right">Posts hoje</th><th className="text-right">Entradas hoje</th><th className="text-right">Saídas hoje</th><th className="text-right">Entradas 7d</th><th className="text-right">Saídas 7d</th><th className="text-right">Evasão 7d</th></tr>
                </thead>
                <tbody>
                  {d.grupos.map((g: any) => {
                    const ev = g.evasao_7d_pct
                    return (
                      <tr key={g.id}>
                        <td className="font-medium">{g.nome}</td>
                        <td><Funil f={g.funil} /></td>
                        <td className="num text-right font-semibold">{num(g.membros)}</td>
                        <td className="num text-right">{g.posts_hoje}</td>
                        <td className="num text-right text-esmeralda-escuro">+{g.entradas_hoje}</td>
                        <td className="num text-right text-rose-600">−{g.saidas_hoje}</td>
                        <td className="num text-right">{g.entradas_7d}</td>
                        <td className="num text-right">{g.saidas_7d}</td>
                        <td className="text-right">
                          {ev == null ? <span className="text-apagado">—</span> : (
                            <span className={`pilula ${ev >= 80 ? 'bg-rose-50 text-rose-700' : ev >= 50 ? 'bg-amber-50 text-amber-800' : 'bg-esmeralda-fundo text-esmeralda-escuro'}`}>
                              {ev >= 80 && <Icone nome="alerta" className="h-3 w-3" />}{pct(ev)}
                            </span>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </Secao>

          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <Secao titulo="Ofertas por dia" sub="Últimos 14 dias, todos os grupos" className="lg:col-span-2">
              <Barras dados={d.posts_por_dia} x="dia" series={[{ chave: 'posts', nome: 'Posts', cor: '#0f9f73' }]} altura={160} />
            </Secao>
            <Secao titulo="Números e robôs" sub="Sessões do WAHA e pausas ativas">
              {s.dados ? (
                <ul className="space-y-2.5 text-sm">
                  {s.dados.sessoes.map((x: any) => (
                    <li key={x.nome} className="flex items-center justify-between">
                      <span>{x.nome}{x.numero ? <span className="text-apagado"> · final {x.numero}</span> : null}</span>
                      <span className={`pilula ${x.status === 'WORKING' ? 'bg-esmeralda-fundo text-esmeralda-escuro' : 'bg-rose-50 text-rose-700'}`}>
                        {x.status === 'WORKING' ? <Icone nome="ok" className="h-3 w-3" /> : <Icone nome="alerta" className="h-3 w-3" />}{x.status}
                      </span>
                    </li>
                  ))}
                  {Object.entries(s.dados.pausas).filter(([, v]) => v).map(([k]) => (
                    <li key={k} className="flex items-center justify-between text-xs">
                      <span className="text-apagado">{{ '.amazon-recusou': 'Amazon recusou (pausa)', '.ml-429': 'API do ML limitando (casa)', '.ml-429-acai': 'API do ML limitando (mercado)', '.ml-busca-pausa': 'Busca do ML em pausa' }[k] || k}</span>
                      <span className="pilula bg-amber-50 text-amber-800">pausa</span>
                    </li>
                  ))}
                  <li className="pt-1 text-xs text-apagado">Último post: {Object.entries(d.ultimo_post).map(([f, t]) => `${f} ${String(t).slice(11)}`).join(' · ')}</li>
                </ul>
              ) : <Vazio texto={s.erro || 'Sem dados'} />}
            </Secao>
          </div>
        </>
      )}
    </>
  )
}

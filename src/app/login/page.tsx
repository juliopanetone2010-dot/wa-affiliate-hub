export default async function Login({ searchParams }: { searchParams: Promise<{ erro?: string }> }) {
  const { erro } = await searchParams
  return (
    <main className="grid min-h-screen place-items-center px-4">
      <form action="/api/login" method="post" className="cartao w-full max-w-sm p-8">
        <div className="mb-6 flex items-center gap-2.5">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-esmeralda text-white">
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth={2.4}><path d="M20 6 9 17l-5-5" /></svg>
          </div>
          <div>
            <div className="font-bold">Conferidos</div>
            <div className="text-xs text-apagado">central dos grupos</div>
          </div>
        </div>
        <label className="rotulo" htmlFor="senha">Senha</label>
        <input id="senha" name="senha" type="password" autoFocus required className="campo mt-2 w-full" />
        {erro && <p className="mt-2 text-xs text-perigo">Senha errada.</p>}
        <button className="botao-pri mt-5 w-full">Entrar</button>
      </form>
    </main>
  )
}

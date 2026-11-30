import Sidebar from '@/components/Sidebar'

export const dynamic = 'force-dynamic'

export default function LayoutPainel({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen">
      <Sidebar />
      <main className="overflow-x-clip">
        <div className="mx-auto max-w-[1500px] px-4 pb-10 pt-4 sm:px-8 sm:pt-6">{children}</div>
      </main>
    </div>
  )
}

import Sidebar from '@/components/Sidebar'

export const dynamic = 'force-dynamic'

export default function LayoutPainel({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen">
      <Sidebar />
      <main className="overflow-x-clip lg:pl-[248px]">
        <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-8 sm:py-8">{children}</div>
      </main>
    </div>
  )
}

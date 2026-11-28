import { Page, Loading } from '@nyawit/common/components'
import { InboundHostsTable } from '@nyawit/modules/hosts'
import { SudoRoute } from '@nyawit/libs/sudo-routes'
import { createLazyFileRoute, Outlet } from '@tanstack/react-router'
import { useTranslation } from 'react-i18next'
import { Suspense } from 'react'

export const HostsPage = () => {
  const { t } = useTranslation()
  return (
    <Page
      title={t('hosts')}
      description={t('page.hosts.description', 'Map public addresses and ports to node inbounds.')}
    >
      <InboundHostsTable />
      <Suspense fallback={<Loading />}>
        <Outlet />
      </Suspense>
    </Page>
  )
}

export const Route = createLazyFileRoute('/_dashboard/hosts')({
  component: () => (
    <SudoRoute>
      <HostsPage />
    </SudoRoute>
  ),
})

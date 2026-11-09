import { Page } from '@marzneshin/common/components'
import { CertificateWidget } from '@marzneshin/modules/settings'
import { SubscriptionSettingsWidget } from '@marzneshin/modules/settings/subscription'
import { createLazyFileRoute } from '@tanstack/react-router'
import { useTranslation } from 'react-i18next'
import { SudoRoute } from '@marzneshin/libs/sudo-routes'

export const Settings = () => {
  const { t } = useTranslation()

  return (
    <Page
      title={t('settings')}
      description={t(
        'page.settings.description',
        'Manage subscription delivery and certificates for client connections.',
      )}
    >
      <div className="grid w-full grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="min-w-0 lg:col-span-8">
          <SubscriptionSettingsWidget />
        </div>
        <div className="min-w-0 lg:col-span-4">
          <CertificateWidget />
        </div>
      </div>
    </Page>
  )
}

export const Route = createLazyFileRoute('/_dashboard/settings')({
  component: () => (
    <SudoRoute>
      <Settings />
    </SudoRoute>
  ),
})

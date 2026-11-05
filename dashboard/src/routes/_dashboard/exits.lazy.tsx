import { Page } from '@marzneshin/common/components'
import { ExitsPage as ExitsDashboard } from '@marzneshin/modules/exits'
import { SudoRoute } from '@marzneshin/libs/sudo-routes'
import { createLazyFileRoute } from '@tanstack/react-router'
import { type FC } from 'react'
import { useTranslation } from 'react-i18next'

export const ExitsPage: FC = () => {
    const { t } = useTranslation()
    return (
        <Page title={t('exits')} className="sm:w-screen md:w-full">
            <ExitsDashboard />
        </Page>
    )
}

export const Route = createLazyFileRoute('/_dashboard/exits')({
    component: () => (
        <SudoRoute>
            <ExitsPage />
        </SudoRoute>
    ),
})

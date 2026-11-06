import { Page } from '@marzneshin/common/components'
import { SplitPage as SplitDashboard } from '@marzneshin/modules/split'
import { SudoRoute } from '@marzneshin/libs/sudo-routes'
import { createLazyFileRoute } from '@tanstack/react-router'
import { type FC } from 'react'
import { useTranslation } from 'react-i18next'

export const SplitPage: FC = () => {
    const { t } = useTranslation()
    return (
        <Page title={t('split')} className="sm:w-screen md:w-full">
            <SplitDashboard />
        </Page>
    )
}

export const Route = createLazyFileRoute('/_dashboard/split')({
    component: () => (
        <SudoRoute>
            <SplitPage />
        </SudoRoute>
    ),
})

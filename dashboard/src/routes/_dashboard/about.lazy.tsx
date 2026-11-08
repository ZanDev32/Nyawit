import { Page } from '@marzneshin/common/components'
import { AboutPage as AboutDashboard } from '@marzneshin/modules/about'
import { createLazyFileRoute } from '@tanstack/react-router'
import { type FC } from 'react'
import { useTranslation } from 'react-i18next'

export const AboutPage: FC = () => {
    const { t } = useTranslation()
    return (
        <Page title={t('about')} className="sm:w-screen md:w-full">
            <AboutDashboard />
        </Page>
    )
}

export const Route = createLazyFileRoute('/_dashboard/about')({
    component: () => <AboutPage />,
})

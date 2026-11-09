import { Page, Loading } from '@marzneshin/common/components'
import { UsersNoServiceAlert, UsersTable } from '@marzneshin/modules/users'
import { createLazyFileRoute, Outlet } from '@tanstack/react-router'
import { type FC, Suspense } from 'react'
import { useTranslation } from 'react-i18next'

export const UsersPage: FC = () => {
  const { t } = useTranslation()

  return (
    <Page
      title={t('users')}
      description={t('page.users.description', 'Manage access, traffic, expiration, and subscription links.')}
      className="flex flex-col gap-4"
    >
      <UsersNoServiceAlert />
      <UsersTable />
      <Suspense fallback={<Loading />}>
        <Outlet />
      </Suspense>
    </Page>
  )
}

export const Route = createLazyFileRoute('/_dashboard/users')({
  component: () => <UsersPage />,
})

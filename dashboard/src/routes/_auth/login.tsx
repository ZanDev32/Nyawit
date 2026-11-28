import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  HeaderLogo,
} from '@nyawit/common/components'
import { LoginForm, useAuth } from '@nyawit/modules/auth'
import { createFileRoute } from '@tanstack/react-router'
import { FC } from 'react'
import { useTranslation } from 'react-i18next'

const LoginPage: FC = () => {
  const { t } = useTranslation()
  const { removeAuthToken } = useAuth()
  removeAuthToken()

  return (
    <Card className="w-full max-w-[400px]">
      <CardHeader className="items-center text-center">
        <HeaderLogo />
        <div className="space-y-1">
          <CardTitle className="font-header text-2xl">Nyawit</CardTitle>
          <CardDescription>
            {t('page.login.subtitle', 'Network operations console')}
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent>
        <LoginForm />
      </CardContent>
    </Card>
  )
}

export const Route = createFileRoute('/_auth/login')({
  component: () => <LoginPage />,
})

import { Outlet, createFileRoute } from '@tanstack/react-router'
import {
  Button,
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from '@marzneshin/common/components'
import { LanguageSwitchMenu } from '@marzneshin/features/language-switch'
import { ThemeToggle } from '@marzneshin/features/theme-switch'
import { Settings2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'

const AuthLayout = () => {
  const { t } = useTranslation()

  return (
    <div className="grid min-h-dvh grid-rows-[auto_1fr] bg-background">
      <div className="flex items-center justify-end p-4">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline" size="icon" className="size-9">
              <Settings2 className="size-4" />
              <span className="sr-only">
                {t('page.login.preferences', 'Preferences')}
              </span>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-52">
            <LanguageSwitchMenu />
            <ThemeToggle />
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      <main className="flex items-center justify-center p-4 pt-0">
        <Outlet />
      </main>
    </div>
  )
}

export const Route = createFileRoute('/_auth')({
  component: () => <AuthLayout />,
})

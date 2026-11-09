import type { FC } from 'react'
import { Trans, useTranslation } from 'react-i18next'
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  HeaderLogo,
} from '@marzneshin/common/components'
import { VersionIndicator } from '@marzneshin/features/version-indicator'

const externalLinkClass =
  'rounded-sm font-medium text-foreground underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2'

export const AboutPage: FC = () => {
  const { t } = useTranslation()

  return (
    <div className="flex w-full max-w-3xl flex-col gap-4">
      <Card>
        <CardHeader>
          <div className="flex items-start gap-3">
            <HeaderLogo />
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="text-xl">NyawitVPN</CardTitle>
                <span className="sr-only">
                  {t('page.about.version', 'Version')}
                </span>
                <VersionIndicator />
              </div>
              <CardDescription>
                {t(
                  'page.about.product-description',
                  'Proxy management panel with exit routing, benchmarked failover and client split presets.',
                )}
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            <Badge variant="secondary">AGPL-3.0</Badge>
            <Badge variant="secondary">Xray</Badge>
            <Badge variant="secondary">sing-box 1.14</Badge>
            <Badge variant="secondary">NyawitNode</Badge>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t('page.about.credits.title', 'Credits')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-muted-foreground">
          <p>
            <Trans
              i18nKey="page.about.credits.attribution"
              defaults="NyawitVPN runs on <nyawitNode>NyawitNode</nyawitNode> (a fork of marznode) and is built on <marzneshin>Marzneshin</marzneshin> and marznode by Mardin and Dawsh. Upstream design, documentation and licensing credit belongs to them."
              components={{
                nyawitNode: (
                  <a
                    className={externalLinkClass}
                    href="https://github.com/ZanDev32/nyawitnode"
                    target="_blank"
                    rel="noreferrer"
                  />
                ),
                marzneshin: (
                  <a
                    className={externalLinkClass}
                    href="https://github.com/marzneshin/marzneshin"
                    target="_blank"
                    rel="noreferrer"
                  />
                ),
              }}
            />
          </p>
          <p>
            <Trans
              i18nKey="page.about.credits.repository"
              defaults="Repository: <repository>ZanDev32/NyawitVPN</repository>"
              components={{
                repository: (
                  <a
                    className={externalLinkClass}
                    href="https://github.com/ZanDev32/NyawitVPN"
                    target="_blank"
                    rel="noreferrer"
                  />
                ),
              }}
            />
          </p>
        </CardContent>
      </Card>
    </div>
  )
}

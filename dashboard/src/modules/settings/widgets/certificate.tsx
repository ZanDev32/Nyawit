import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@marzneshin/common/components'
import { CertificateButton } from '@marzneshin/modules/settings'
import { useTranslation } from 'react-i18next'

export const CertificateWidget = () => {
  const { t } = useTranslation()

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t('certificate')}</CardTitle>
        <CardDescription>
          {t(
            'page.settings.certificate.description',
            'Copy the certificate for use in your client configuration.',
          )}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <CertificateButton />
      </CardContent>
    </Card>
  )
}

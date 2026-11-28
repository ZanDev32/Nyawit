import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@nyawit/common/components'
import { CertificateButton } from '@nyawit/modules/settings'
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

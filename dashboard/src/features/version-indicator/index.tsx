import { Badge } from '@marzneshin/common/components'

export const VersionIndicator = () => {
  return (
    <Badge variant="outline" className="font-code text-xs">
      {import.meta.env.VITE_LATEST_APP_VERSION}
    </Badge>
  )
}

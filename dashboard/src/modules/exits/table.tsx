import { FC } from 'react'
import { useTranslation } from 'react-i18next'
import { Badge, Loading } from '@marzneshin/common/components'
import { useExitBenchQuery, type ExitBenchResult } from './api'

const CellCode: FC<{ code: number | null }> = ({ code }) => (
    <span className={code === 200 || code === 401 ? 'text-emerald-500' : 'text-red-500'}>
        {code ?? '-'}
    </span>
)

export const ExitBenchTable: FC = () => {
    const { t } = useTranslation()
    const { data, isLoading } = useExitBenchQuery()

    if (isLoading) return <Loading />

    if (!data?.results?.length) {
        return <p className="text-muted-foreground">{t('no_exit_data')}</p>
    }

    return (
        <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
                {t('generated')}: {data.generated ?? '-'}
            </p>
            <div className="overflow-x-auto rounded-md border">
                <table className="w-full text-sm">
                    <thead className="bg-muted/50 text-left">
                        <tr>
                            <th className="px-3 py-2 font-medium">{t('exit')}</th>
                            <th className="px-3 py-2 font-medium">{t('source')}</th>
                            <th className="px-3 py-2 font-medium">{t('country')}</th>
                            <th className="px-3 py-2 font-medium">ChatGPT</th>
                            <th className="px-3 py-2 font-medium">API</th>
                            <th className="px-3 py-2 font-medium">Gemini</th>
                            <th className="px-3 py-2 font-medium">{t('latency')}</th>
                            <th className="px-3 py-2 font-medium">{t('verdict')}</th>
                        </tr>
                    </thead>
                    <tbody>
                        {data.results.map((result: ExitBenchResult) => (
                            <tr key={`${result.label}-${result.server}`} className="border-t">
                                <td className="px-3 py-2">
                                    <div className="font-medium">{result.label}</div>
                                    <div className="text-xs text-muted-foreground">{result.server}</div>
                                </td>
                                <td className="px-3 py-2">{result.source}</td>
                                <td className="px-3 py-2">{result.country ?? '-'}</td>
                                <td className="px-3 py-2"><CellCode code={result.chatgpt} /></td>
                                <td className="px-3 py-2"><CellCode code={result.api} /></td>
                                <td className="px-3 py-2"><CellCode code={result.gemini} /></td>
                                <td className="px-3 py-2">{result.latency_s ?? '-'}s</td>
                                <td className="px-3 py-2">
                                    <Badge variant={result.verdict === 'PASS' ? 'positive' : 'destructive'}>
                                        {result.verdict}
                                    </Badge>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    )
}

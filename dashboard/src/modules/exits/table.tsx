import { FC, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { RefreshCw, Settings2 } from 'lucide-react'
import {
    Badge,
    Button,
    Label,
    Loading,
    MiniWidget,
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
    SettingsDialog,
    Switch,
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from '@marzneshin/common/components'
import { cn } from '@marzneshin/common/utils'
import { useExitBenchQuery, type ExitBenchResult } from './api'

const CellCode: FC<{ code: number | null }> = ({ code }) => (
    <span className={code === 200 || code === 401 ? 'text-emerald-500' : 'text-red-500'}>
        {code ?? '-'}
    </span>
)

export const ExitBenchTable: FC = () => {
    const { t } = useTranslation()
    const [interval, setInterval] = useState(() =>
        Number(localStorage.getItem('exit-bench-interval') ?? 60_000),
    )
    const [onlyFailing, setOnlyFailing] = useState(
        () => localStorage.getItem('exit-bench-only-failing') === '1',
    )
    const [settingsOpen, setSettingsOpen] = useState(false)
    const { data, isLoading, isFetching, refetch } = useExitBenchQuery(interval)

    useEffect(() => {
        localStorage.setItem('exit-bench-interval', String(interval))
    }, [interval])
    useEffect(() => {
        localStorage.setItem('exit-bench-only-failing', onlyFailing ? '1' : '0')
    }, [onlyFailing])

    const results: ExitBenchResult[] = (data?.results ?? []).filter(
        (result) => !onlyFailing || result.verdict !== 'PASS',
    )
    const current = data?.results.find((result) => result.label.startsWith('current'))
    const passing = (data?.results ?? []).filter((result) => result.verdict === 'PASS').length

    return (
        <div className="flex w-full flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm text-muted-foreground">
                    {t('generated')}: {data?.generated ?? '-'}
                </p>
                <div className="flex items-center gap-2">
                    <Button
                        variant="outline"
                        size="sm"
                        onClick={() => refetch()}
                        disabled={isFetching}
                    >
                        <RefreshCw className={cn('mr-2 h-4 w-4', isFetching && 'animate-spin')} />
                        {t('refresh')}
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => setSettingsOpen(true)}>
                        <Settings2 className="mr-2 h-4 w-4" />
                        {t('settings')}
                    </Button>
                </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
                <MiniWidget title={t('current_exit')}>
                    {current ? (
                        <div className="flex flex-col gap-1">
                            <div className="flex items-center gap-2">
                                <Badge variant={current.verdict === 'PASS' ? 'positive' : 'destructive'}>
                                    {current.verdict}
                                </Badge>
                                <span className="text-sm text-muted-foreground">
                                    {current.country ?? '-'}
                                </span>
                            </div>
                            <span className="break-all text-sm">{current.server}</span>
                        </div>
                    ) : (
                        <span className="text-sm text-muted-foreground">-</span>
                    )}
                </MiniWidget>
                <MiniWidget title={t('passing')}>
                    <span className="text-2xl font-semibold">
                        {passing} / {data?.results.length ?? 0}
                    </span>
                </MiniWidget>
                <MiniWidget title={t('generated')}>
                    <span className="text-sm text-muted-foreground">{data?.generated ?? '-'}</span>
                </MiniWidget>
            </div>

            <div className="rounded-md border">
                {isLoading ? (
                    <div className="flex h-40 items-center justify-center">
                        <Loading />
                    </div>
                ) : (
                    <Table>
                        <TableHeader>
                            <TableRow>
                                <TableHead>{t('exit')}</TableHead>
                                <TableHead>{t('source')}</TableHead>
                                <TableHead>{t('country')}</TableHead>
                                <TableHead>ChatGPT</TableHead>
                                <TableHead>API</TableHead>
                                <TableHead>Gemini</TableHead>
                                <TableHead>{t('latency')}</TableHead>
                                <TableHead>{t('verdict')}</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {results.length ? (
                                results.map((result) => (
                                    <TableRow key={`${result.label}-${result.server}`}>
                                        <TableCell>
                                            <div className="font-medium">{result.label}</div>
                                            <div className="text-xs text-muted-foreground">
                                                {result.server}
                                            </div>
                                        </TableCell>
                                        <TableCell>{result.source}</TableCell>
                                        <TableCell>{result.country ?? '-'}</TableCell>
                                        <TableCell><CellCode code={result.chatgpt} /></TableCell>
                                        <TableCell><CellCode code={result.api} /></TableCell>
                                        <TableCell><CellCode code={result.gemini} /></TableCell>
                                        <TableCell>{result.latency_s ?? '-'}s</TableCell>
                                        <TableCell>
                                            <Badge
                                                variant={result.verdict === 'PASS' ? 'positive' : 'destructive'}
                                            >
                                                {result.verdict}
                                            </Badge>
                                        </TableCell>
                                    </TableRow>
                                ))
                            ) : (
                                <TableRow>
                                    <TableCell
                                        colSpan={8}
                                        className="h-24 text-center text-muted-foreground"
                                    >
                                        {t('no_exit_data')}
                                    </TableCell>
                                </TableRow>
                            )}
                        </TableBody>
                    </Table>
                )}
            </div>

            <SettingsDialog open={settingsOpen} onOpenChange={setSettingsOpen}>
                <div className="flex flex-col gap-6">
                    <div className="flex items-center justify-between gap-4">
                        <Label>{t('auto_refresh')}</Label>
                        <Select
                            value={String(interval)}
                            onValueChange={(value) => setInterval(Number(value))}
                        >
                            <SelectTrigger className="w-32">
                                <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                                <SelectItem value="0">{t('off')}</SelectItem>
                                <SelectItem value="30000">30s</SelectItem>
                                <SelectItem value="60000">60s</SelectItem>
                                <SelectItem value="300000">5m</SelectItem>
                            </SelectContent>
                        </Select>
                    </div>
                    <div className="flex items-center justify-between gap-4">
                        <Label htmlFor="only-failing">{t('only_failing')}</Label>
                        <Switch
                            id="only-failing"
                            checked={onlyFailing}
                            onCheckedChange={setOnlyFailing}
                        />
                    </div>
                    <div className="space-y-1">
                        <Label>{t('report_path')}</Label>
                        <p className="break-all text-sm text-muted-foreground">
                            {data?.report_path ?? '-'}
                        </p>
                    </div>
                </div>
            </SettingsDialog>
        </div>
    )
}

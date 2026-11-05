import { FC, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Download, Play, RefreshCw, Settings2 } from 'lucide-react'
import {
    Badge,
    Button,
    Input,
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
    Textarea,
} from '@marzneshin/common/components'
import { cn } from '@marzneshin/common/utils'
import {
    downloadExitReport,
    fetchExitSettings,
    runExitBench,
    saveExitSettings,
    testExitSite,
    useExitBenchQuery,
    type ExitBenchResult,
    type ExitBenchSettings,
    type ExitTestResult,
} from './api'

const CellCode: FC<{ code: number | null }> = ({ code }) => (
    <span className={code === 200 || code === 401 ? 'text-emerald-500' : 'text-red-500'}>
        {code ?? '-'}
    </span>
)

export const ExitBenchTable: FC = () => {
    const { t } = useTranslation()
    const [settingsOpen, setSettingsOpen] = useState(false)
    const [settings, setSettings] = useState<ExitBenchSettings>({
        enabled: false,
        interval_hours: 6,
        last_run: null,
        sources: [],
        max_proposed: 5,
    })
    const [saving, setSaving] = useState(false)
    const [running, setRunning] = useState(false)
    const [downloading, setDownloading] = useState(false)
    const [testUrl, setTestUrl] = useState('')
    const [testResult, setTestResult] = useState<ExitTestResult | null>(null)
    const [testing, setTesting] = useState(false)
    const { data, isLoading, isFetching, refetch } = useExitBenchQuery()

    useEffect(() => {
        fetchExitSettings().then(setSettings).catch(() => undefined)
    }, [])

    const targets = data?.targets?.length
        ? data.targets
        : Object.keys(data?.results?.[0]?.checks ?? {})
    const current = data?.results.find((result) => result.label.startsWith('current'))
    const passing = (data?.results ?? []).filter((result) => result.verdict === 'PASS').length

    const runNow = async () => {
        setRunning(true)
        await runExitBench().catch(() => undefined)
        window.setTimeout(() => refetch(), 8_000)
        window.setTimeout(() => {
            refetch()
            setRunning(false)
        }, 25_000)
    }

    const download = async () => {
        setDownloading(true)
        await downloadExitReport().catch(() => undefined)
        setDownloading(false)
    }

    const save = async () => {
        setSaving(true)
        await saveExitSettings(settings).catch(() => undefined)
        setSaving(false)
        setSettingsOpen(false)
    }

    const runTest = async () => {
        if (!testUrl) return
        setTesting(true)
        setTestResult(await testExitSite(testUrl).catch((error) => ({ error: String(error) })))
        setTesting(false)
    }

    return (
        <div className="flex w-full flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm text-muted-foreground">
                    {t('generated')}: {data?.generated ?? '-'}
                </p>
                <div className="flex flex-wrap items-center gap-2">
                    <Button variant="outline" size="sm" onClick={() => refetch()} disabled={isFetching}>
                        <RefreshCw className={cn('mr-2 h-4 w-4', isFetching && 'animate-spin')} />
                        {t('refresh')}
                    </Button>
                    <Button variant="outline" size="sm" onClick={runNow} disabled={running}>
                        <Play className={cn('mr-2 h-4 w-4', running && 'animate-pulse')} />
                        {running ? t('running') : t('run_now')}
                    </Button>
                    <Button variant="outline" size="sm" onClick={download} disabled={downloading}>
                        <Download className="mr-2 h-4 w-4" />
                        {t('download')}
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
                <MiniWidget title={t('last_run')}>
                    <span className="break-all text-sm text-muted-foreground">
                        {settings.last_run ?? '-'}
                    </span>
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
                                {targets.map((target) => (
                                    <TableHead key={target}>{target}</TableHead>
                                ))}
                                <TableHead>{t('latency')}</TableHead>
                                <TableHead>{t('verdict')}</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {data?.results.length ? (
                                data.results.map((result: ExitBenchResult) => (
                                    <TableRow
                                        key={`${result.label}-${result.server}`}
                                        className={result.verdict !== 'PASS' ? 'bg-destructive/5' : undefined}
                                    >
                                        <TableCell>
                                            <div className="font-medium">{result.label}</div>
                                            <div className="text-xs text-muted-foreground">
                                                {result.server}
                                            </div>
                                        </TableCell>
                                        <TableCell>{result.source}</TableCell>
                                        <TableCell>{result.country ?? '-'}</TableCell>
                                        {targets.map((target) => (
                                            <TableCell key={target}>
                                                <CellCode code={result.checks?.[target] ?? null} />
                                            </TableCell>
                                        ))}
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
                                        colSpan={targets.length + 5}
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
                        <Label htmlFor="exit-enabled">{t('enabled')}</Label>
                        <Switch
                            id="exit-enabled"
                            checked={settings.enabled}
                            onCheckedChange={(enabled) => setSettings({ ...settings, enabled })}
                        />
                    </div>
                    <div className="flex items-center justify-between gap-4">
                        <Label>{t('interval')}</Label>
                        <Select
                            value={String(settings.interval_hours)}
                            onValueChange={(value) =>
                                setSettings({ ...settings, interval_hours: Number(value) })
                            }
                        >
                            <SelectTrigger className="w-32">
                                <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                                {[1, 3, 6, 12, 24].map((hours) => (
                                    <SelectItem key={hours} value={String(hours)}>
                                        {hours}h
                                    </SelectItem>
                                ))}
                            </SelectContent>
                        </Select>
                    </div>
                    <Button onClick={save} disabled={saving}>
                        {t('save')}
                    </Button>

                    <div className="flex flex-col gap-2 border-t pt-4">
                        <Label htmlFor="exit-sources">{t('sources')}</Label>
                        <Textarea
                            id="exit-sources"
                            rows={4}
                            value={settings.sources.join('\n')}
                            placeholder="https://example.com/subscription"
                            onChange={(event) =>
                                setSettings({
                                    ...settings,
                                    sources: event.target.value
                                        .split('\n')
                                        .map((line) => line.trim())
                                        .filter(Boolean),
                                })
                            }
                        />
                        <p className="text-xs text-muted-foreground">{t('sources_hint')}</p>
                    </div>
                    <div className="flex items-center justify-between gap-4">
                        <Label htmlFor="exit-max-proposed">{t('max_proposed')}</Label>
                        <Input
                            id="exit-max-proposed"
                            type="number"
                            min={0}
                            max={20}
                            className="w-24"
                            value={settings.max_proposed}
                            onChange={(event) =>
                                setSettings({
                                    ...settings,
                                    max_proposed: Number(event.target.value),
                                })
                            }
                        />
                    </div>

                    <div className="flex flex-col gap-2 border-t pt-4">
                        <Label htmlFor="exit-test-url">{t('custom_tester')}</Label>
                        <div className="flex gap-2">
                            <Input
                                id="exit-test-url"
                                value={testUrl}
                                placeholder="https://example.com"
                                onChange={(event) => setTestUrl(event.target.value)}
                            />
                            <Button variant="outline" onClick={runTest} disabled={testing || !testUrl}>
                                {testing ? t('running') : t('test')}
                            </Button>
                        </div>
                        {testResult && (
                            <p className="break-all text-sm text-muted-foreground">
                                {testResult.error
                                    ? testResult.error
                                    : `${testResult.server} · ${testResult.status} · ${testResult.latency_s}s`}
                            </p>
                        )}
                    </div>

                    <div className="flex flex-col gap-1 border-t pt-4">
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

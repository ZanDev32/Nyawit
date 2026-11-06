import { useMemo, useState, type FC, type ReactNode } from 'react'
import {
    Activity,
    Check,
    ClipboardCopy,
    Play,
    RefreshCw,
    ScrollText,
    Settings2,
    ShieldCheck,
    Square,
    Terminal,
} from 'lucide-react'
import {
    Badge,
    Button,
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    Collapsible,
    CollapsibleContent,
    CollapsibleTrigger,
    CopyToClipboardButton,
    Input,
    Label,
    Loading,
    Switch,
} from '@marzneshin/common/components'
import { cn } from '@marzneshin/common/utils'
import { useExitRoutingQuery } from '@marzneshin/modules/exits/api/routing.query'
import {
    useSplitLogsQuery,
    useSplitQuery,
    useStartSplitMutation,
    useStopSplitMutation,
    useUpdateSplitMutation,
    useVerifySplitMutation,
} from './api/split.query'

const InfoRow: FC<{ label: string; children: ReactNode }> = ({ label, children }) => (
    <div className="flex flex-col gap-1">
        <span className="text-xs uppercase tracking-wide text-muted-foreground">
            {label}
        </span>
        <div className="text-sm font-medium">{children}</div>
    </div>
)

export const SplitPage: FC = () => {
    const { data: status, isLoading, isError, isFetching, refetch } = useSplitQuery()
    const { data: routing, isLoading: routingLoading, isError: routingError } =
        useExitRoutingQuery()
    const update = useUpdateSplitMutation()
    const start = useStartSplitMutation()
    const stop = useStopSplitMutation()
    const verify = useVerifySplitMutation()

    const [enabledOverride, setEnabledOverride] = useState<boolean | null>(null)
    const [portOverride, setPortOverride] = useState<number | null>(null)
    const [logsOpen, setLogsOpen] = useState(false)

    const logs = useSplitLogsQuery(100, logsOpen)

    const nodes = useMemo(
        () =>
            [...(routing?.nodes ?? [])].sort((a, b) => {
                const speed =
                    (a.speed ?? Number.POSITIVE_INFINITY) -
                    (b.speed ?? Number.POSITIVE_INFINITY)
                return speed !== 0 ? speed : b.coverage - a.coverage
            }),
        [routing?.nodes],
    )
    const selectedLabel = status?.node?.label
    const currentNode = nodes.find((node) => node.label === selectedLabel)
    const enabled = enabledOverride ?? status?.enabled ?? false
    const port = portOverride ?? status?.port ?? 1081
    const portValid = Number.isInteger(port) && port >= 1024 && port <= 65535
    const proxyLine = `HTTPS_PROXY=socks5h://127.0.0.1:${port}`
    const logLines = logs.data?.lines.slice(-50) ?? []

    if (isLoading && !status) return <Loading />

    if (!status) {
        return (
            <p className="text-sm text-destructive">
                Failed to load split tunnel status.
            </p>
        )
    }

    const selectNode = (label: string) =>
        update.mutate({
            enabled: status.enabled,
            port: status.port,
            node_label: label,
        })

    const applySettings = () =>
        update.mutate(
            { enabled, port, node_label: status.node?.label ?? null },
            {
                onSuccess: () => {
                    setEnabledOverride(null)
                    setPortOverride(null)
                },
            },
        )

    return (
        <div className="flex w-full flex-col gap-4">
            <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 space-y-0">
                    <CardTitle className="flex items-center gap-2 text-base">
                        <ShieldCheck className="size-4" /> Split status
                    </CardTitle>
                    <div className="flex flex-wrap items-center gap-2">
                        <Badge variant={status.running ? 'positive' : 'secondary'}>
                            {status.running ? 'Running' : 'Stopped'}
                        </Badge>
                        <Badge variant="outline" className="font-mono">
                            :{status.port}
                        </Badge>
                        {!status.enabled && (
                            <Badge variant="warning">disabled</Badge>
                        )}
                    </div>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                        <InfoRow label="Exit node">
                            {status.node ? (
                                <div className="flex flex-col">
                                    <span>
                                        {status.node.name || status.node.label}
                                    </span>
                                    <span className="truncate text-xs font-normal text-muted-foreground">
                                        {status.node.label}
                                        {currentNode?.server
                                            ? ` · ${currentNode.server}`
                                            : ''}
                                    </span>
                                </div>
                            ) : (
                                'None selected'
                            )}
                        </InfoRow>
                        <InfoRow label="Location">
                            {status.node
                                ? [status.node.country, status.node.city]
                                      .filter(Boolean)
                                      .join(' · ') || '—'
                                : '—'}
                        </InfoRow>
                        <InfoRow label="Speed">
                            {status.node && typeof status.node.speed === 'number'
                                ? `${status.node.speed.toFixed(2)}s`
                                : '—'}
                        </InfoRow>
                        <InfoRow label="Exit IP">
                            {status.exit_ip ?? '—'}
                        </InfoRow>
                        <InfoRow label="Verified">
                            {status.verified_at
                                ? new Date(status.verified_at).toLocaleString()
                                : 'Never'}
                        </InfoRow>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                        {status.running ? (
                            <Button
                                variant="outline"
                                size="sm"
                                disabled={stop.isPending}
                                onClick={() => stop.mutate()}
                            >
                                <Square className="mr-2 size-4" /> Stop
                            </Button>
                        ) : (
                            <Button
                                size="sm"
                                disabled={start.isPending}
                                onClick={() => start.mutate()}
                            >
                                <Play className="mr-2 size-4" /> Start
                            </Button>
                        )}
                        <Button
                            variant="outline"
                            size="sm"
                            disabled={verify.isPending}
                            onClick={() => verify.mutate()}
                        >
                            <ShieldCheck className="mr-2 size-4" />
                            {verify.isPending ? 'Verifying…' : 'Verify'}
                        </Button>
                        <Button
                            variant="outline"
                            size="sm"
                            disabled={isFetching}
                            onClick={() => refetch()}
                        >
                            <RefreshCw
                                className={cn(
                                    'mr-2 size-4',
                                    isFetching && 'animate-spin',
                                )}
                            />
                            Refresh
                        </Button>
                    </div>

                    {verify.data && (
                        <div className="flex flex-col gap-2 rounded-md border p-3">
                            <div className="flex flex-wrap items-center gap-3">
                                <Badge
                                    variant={
                                        verify.data.ok ? 'positive' : 'destructive'
                                    }
                                >
                                    {verify.data.ok ? 'OK' : 'Failed'}
                                </Badge>
                                <span className="text-sm">
                                    Exit IP: {verify.data.exit_ip ?? '—'}
                                </span>
                                <span className="text-sm">
                                    Country: {verify.data.country ?? '—'}
                                </span>
                                <span className="text-sm">
                                    Latency:{' '}
                                    {verify.data.latency_s != null
                                        ? `${verify.data.latency_s.toFixed(2)}s`
                                        : '—'}
                                </span>
                            </div>
                            {verify.data.error && (
                                <p className="text-sm text-destructive">
                                    {verify.data.error}
                                </p>
                            )}
                        </div>
                    )}

                    {verify.isError && (
                        <p className="text-sm text-destructive">
                            Verification request failed.
                        </p>
                    )}
                    {isError && (
                        <p className="text-sm text-destructive">
                            Failed to refresh split tunnel status.
                        </p>
                    )}
                </CardContent>
            </Card>

            <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 space-y-0">
                    <CardTitle className="flex items-center gap-2 text-base">
                        <Activity className="size-4" /> Exit node
                    </CardTitle>
                    {status.node && (
                        <Badge variant="outline" className="font-mono">
                            {status.node.label}
                        </Badge>
                    )}
                </CardHeader>
                <CardContent>
                    {routingLoading && !routing ? (
                        <Loading />
                    ) : routingError ? (
                        <p className="text-sm text-destructive">
                            Failed to load exit nodes.
                        </p>
                    ) : nodes.length === 0 ? (
                        <p className="text-sm text-muted-foreground">
                            No exit nodes available.
                        </p>
                    ) : (
                        <div className="flex max-h-96 flex-col gap-2 overflow-auto pr-1">
                            {nodes.map((node) => {
                                const active = status.node?.label === node.label
                                return (
                                    <button
                                        type="button"
                                        key={node.label}
                                        disabled={update.isPending}
                                        onClick={() => selectNode(node.label)}
                                        className={cn(
                                            'flex items-center gap-3 rounded-md border p-2 text-left transition-colors hover:bg-accent/60 disabled:opacity-60',
                                            active && 'border-primary bg-accent/40',
                                        )}
                                    >
                                        <span
                                            className={cn(
                                                'size-2 shrink-0 rounded-full',
                                                node.online
                                                    ? 'bg-emerald-500'
                                                    : 'bg-destructive',
                                            )}
                                        />
                                        <div className="min-w-0 flex-1">
                                            <div className="flex items-center gap-1.5">
                                                <span className="truncate text-sm font-medium">
                                                    {node.name || node.label}
                                                </span>
                                                {active && (
                                                    <Badge
                                                        variant="outline"
                                                        className="px-1.5 py-0 text-[10px]"
                                                    >
                                                        selected
                                                    </Badge>
                                                )}
                                            </div>
                                            <p className="truncate text-xs text-muted-foreground">
                                                {node.server} · {node.country}
                                                {node.city ? ` · ${node.city}` : ''}
                                            </p>
                                        </div>
                                        <div className="flex shrink-0 items-center gap-2">
                                            <span className="hidden text-xs text-muted-foreground sm:inline">
                                                {typeof node.speed === 'number'
                                                    ? `${node.speed.toFixed(2)}s`
                                                    : '—'}
                                            </span>
                                            <Badge
                                                variant="secondary"
                                                className="text-[10px]"
                                            >
                                                {node.coverage}
                                            </Badge>
                                            <span
                                                className={cn(
                                                    'flex size-4 items-center justify-center rounded-full border',
                                                    active && 'border-primary',
                                                )}
                                            >
                                                {active && (
                                                    <span className="size-2 rounded-full bg-primary" />
                                                )}
                                            </span>
                                        </div>
                                    </button>
                                )
                            })}
                        </div>
                    )}
                </CardContent>
            </Card>

            <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                    <CardHeader>
                        <CardTitle className="flex items-center gap-2 text-base">
                            <Settings2 className="size-4" /> Settings
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="flex flex-col gap-4">
                        <div className="flex items-center justify-between gap-4">
                            <div className="flex flex-col gap-1">
                                <Label htmlFor="split-enabled">Enabled</Label>
                                <p className="text-xs text-muted-foreground">
                                    Route geosite:google through the selected exit.
                                </p>
                            </div>
                            <Switch
                                id="split-enabled"
                                checked={enabled}
                                onCheckedChange={(checked) =>
                                    setEnabledOverride(checked)
                                }
                            />
                        </div>
                        <div className="flex flex-col gap-1.5">
                            <Label htmlFor="split-port">SOCKS port</Label>
                            <Input
                                id="split-port"
                                type="number"
                                min={1024}
                                max={65535}
                                value={port}
                                onChange={(event) =>
                                    setPortOverride(Number(event.target.value))
                                }
                            />
                            {!portValid && (
                                <p className="text-xs text-destructive">
                                    Port must be between 1024 and 65535.
                                </p>
                            )}
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                            <Button
                                size="sm"
                                disabled={!portValid || update.isPending}
                                onClick={applySettings}
                            >
                                <Check className="mr-2 size-4" /> Apply
                            </Button>
                            {update.isError && (
                                <p className="text-sm text-destructive">
                                    Failed to apply settings.
                                </p>
                            )}
                        </div>
                        <p className="text-xs text-muted-foreground">
                            Changing any setting restarts the proxy.
                        </p>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader>
                        <CardTitle className="flex items-center gap-2 text-base">
                            <Terminal className="size-4" /> Usage
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="flex flex-col gap-2">
                        <div className="flex items-center gap-2 rounded-md bg-muted p-2">
                            <code className="flex-1 break-all font-mono text-xs">
                                {proxyLine}
                            </code>
                            <CopyToClipboardButton
                                text={proxyLine}
                                successMessage="Copied"
                                copyIcon={ClipboardCopy}
                                tooltipMsg="Copy proxy command"
                                className="shrink-0"
                            />
                        </div>
                        <p className="text-xs text-muted-foreground">
                            Only Google domains use the exit; all other traffic
                            stays direct.
                        </p>
                    </CardContent>
                </Card>
            </div>

            <Card>
                <Collapsible open={logsOpen} onOpenChange={setLogsOpen}>
                    <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 space-y-0">
                        <CardTitle className="flex items-center gap-2 text-base">
                            <ScrollText className="size-4" /> Logs
                        </CardTitle>
                        <CollapsibleTrigger asChild>
                            <Button variant="ghost" size="sm">
                                {logsOpen ? 'Hide' : 'Show'}
                            </Button>
                        </CollapsibleTrigger>
                    </CardHeader>
                    <CollapsibleContent>
                        <CardContent>
                            {logs.isLoading ? (
                                <Loading />
                            ) : logs.isError ? (
                                <p className="text-sm text-destructive">
                                    Failed to load logs.
                                </p>
                            ) : logLines.length === 0 ? (
                                <p className="text-sm text-muted-foreground">
                                    No log lines yet.
                                </p>
                            ) : (
                                <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-md bg-muted p-3 font-mono text-xs">
                                    {logLines.join('\n')}
                                </pre>
                            )}
                        </CardContent>
                    </CollapsibleContent>
                </Collapsible>
            </Card>
        </div>
    )
}

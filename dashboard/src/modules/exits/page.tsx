import { Download, Globe, Play, Plus, RefreshCw, Settings2 } from 'lucide-react'
import chatgptIcon from './icons/chatgpt.svg?raw'
import claudeIcon from './icons/claude.svg?raw'
import geminiIcon from './icons/gemini.svg?raw'
import grokIcon from './icons/grok.svg?raw'
import perplexityIcon from './icons/perplexity.svg?raw'
import copilotIcon from './icons/copilot.svg?raw'
import deepseekIcon from './icons/deepseek.svg?raw'
import mistralIcon from './icons/mistral.svg?raw'
import metaIcon from './icons/meta.svg?raw'
import poeIcon from './icons/poe.svg?raw'
import { useMemo, useState, type FC } from 'react'
import {
    Badge,
    Button,
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    Dialog,
    DialogContent,
    DialogFooter,
    DialogHeader,
    DialogTitle,
    Input,
    Label,
    Loading,
    Switch,
    Textarea,
} from '@marzneshin/common/components'
import { cn } from '@marzneshin/common/utils'
import { downloadExitReport } from './api'
import {
    useExitRoutingQuery,
    useExitSettingsQuery,
    useAddExitServiceMutation,
    useRefreshExitNodeMutation,
    useSetServiceActiveMutation,
    useRunExitRoutingMutation,
    useUpdateExitSettingsMutation,
    type ExitNode,
    type ExitSettings,
} from './api/routing.query'
import { ExitWorldMap } from './world-map'

const SERVICE_ICONS: Record<string, string> = {
    chatgpt: chatgptIcon,
    claude: claudeIcon,
    gemini: geminiIcon,
    grok: grokIcon,
    perplexity: perplexityIcon,
    copilot: copilotIcon,
    deepseek: deepseekIcon,
    mistral: mistralIcon,
    meta: metaIcon,
    poe: poeIcon,
}

const ProviderIcon: FC<{ id: string }> = ({ id }) => {
    const svg = SERVICE_ICONS[id]
    if (!svg) return <Globe className="size-8" />
    return (
        <span
            className="flex size-8 items-center justify-center text-foreground [&_svg]:size-8"
            dangerouslySetInnerHTML={{ __html: svg }}
        />
    )
}

const EMPTY_SETTINGS: ExitSettings = {
    enabled: false,
    interval_hours: 3,
    health_minutes: 5,
    last_run: null,
    sources: [],
    max_proposed: 24,
    backups_per_service: 8,
    mode: 'oversee',
}

const toNumber = (value: string, fallback: number) => {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : fallback
}

type NodeRowProps = {
    node: ExitNode
    active?: boolean
    refreshing: boolean
    onRefresh: (label: string) => void
    onSelect?: (label: string) => void
}

const NodeRow: FC<NodeRowProps> = ({
    node,
    active,
    refreshing,
    onRefresh,
    onSelect,
}) => (
    <div
        role={onSelect ? 'button' : undefined}
        tabIndex={onSelect ? 0 : undefined}
        onClick={onSelect ? () => onSelect(node.label) : undefined}
        onKeyDown={
            onSelect
                ? (event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                          event.preventDefault()
                          onSelect(node.label)
                      }
                  }
                : undefined
        }
        title={onSelect ? 'Click to route this service through this node' : undefined}
        className={cn(
            'flex items-center gap-2 rounded-md border p-2 transition-colors',
            active && 'border-primary/50 bg-accent/40',
            onSelect && 'cursor-pointer hover:bg-accent/60',
        )}
    >
        <span
            className={cn(
                'size-2 shrink-0 rounded-full',
                node.online ? 'bg-emerald-500' : 'bg-destructive',
            )}
        />
        <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5">
                <span className="truncate text-sm font-medium">{node.label}</span>
                {active && (
                    <Badge variant="outline" className="px-1.5 py-0 text-[10px]">
                        active
                    </Badge>
                )}
            </div>
            <p className="truncate text-xs text-muted-foreground">{node.server}</p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
            <span className="hidden text-xs text-muted-foreground sm:inline">
                {node.country}
                {node.city ? ` · ${node.city}` : ''}
            </span>
            <Badge variant="secondary" className="text-[10px]">
                {node.coverage}
            </Badge>
            <Button
                variant="ghost"
                size="icon"
                className="size-7"
                aria-label={`Refresh ${node.label}`}
                disabled={refreshing}
                onClick={(event) => {
                    event.stopPropagation()
                    onRefresh(node.label)
                }}
            >
                <RefreshCw className={cn('size-3.5', refreshing && 'animate-spin')} />
            </Button>
        </div>
    </div>
)

export const ExitsPage: FC = () => {
    const { data, isLoading, isError } = useExitRoutingQuery()
    const { data: settings } = useExitSettingsQuery()
    const updateSettings = useUpdateExitSettingsMutation()
    const runRouting = useRunExitRoutingMutation()
    const refreshNode = useRefreshExitNodeMutation()
    const setActive = useSetServiceActiveMutation()
    const addService = useAddExitServiceMutation()

    const [selectedId, setSelectedId] = useState<string | null>(null)
    const [settingsOpen, setSettingsOpen] = useState(false)
    const [addOpen, setAddOpen] = useState(false)
    const [newService, setNewService] = useState({ name: '', url: '', domains: '' })
    const [draft, setDraft] = useState<ExitSettings>(EMPTY_SETTINGS)
    const [sourcesText, setSourcesText] = useState('')
    const [downloading, setDownloading] = useState(false)

    const selected = useMemo(() => {
        if (selectedId === 'all') {
            return {
                id: 'all',
                name: 'All services',
                domains: [],
                active: null,
                backups: [],
            }
        }
        return (
            data?.services.find((service) => service.id === selectedId) ??
            data?.services[0] ??
            null
        )
    }, [data, selectedId])

    const allActive = useMemo(() => {
        const seen = new Map<string, ExitNode>()
        for (const service of data?.services ?? []) {
            if (service.active) seen.set(service.active.label, service.active)
        }
        return Array.from(seen.values())
    }, [data])

    const allBackups = useMemo(() => {
        const active = new Set(allActive.map((node) => node.label))
        const seen = new Map<string, ExitNode>()
        for (const service of data?.services ?? []) {
            for (const node of service.backups) {
                if (!active.has(node.label)) seen.set(node.label, node)
            }
        }
        return Array.from(seen.values())
    }, [data, allActive])

    const rowsActive = selected?.id === 'all' ? allActive : selected?.active ? [selected.active] : []
    const rowsBackups = selected?.id === 'all' ? allBackups : selected?.backups ?? []

    const openSettings = () => {
        const current = settings ?? EMPTY_SETTINGS
        setDraft(current)
        setSourcesText(current.sources.join('\n'))
        setSettingsOpen(true)
    }

    const saveSettings = () => {
        updateSettings.mutate(
            {
                ...draft,
                sources: sourcesText
                    .split('\n')
                    .map((line) => line.trim())
                    .filter(Boolean),
            },
            { onSuccess: () => setSettingsOpen(false) },
        )
    }

    const download = async () => {
        setDownloading(true)
        await downloadExitReport().catch(() => undefined)
        setDownloading(false)
    }

    const refresh = (label: string) => refreshNode.mutate(label)
    const selectNode = (label: string) => {
        if (selected && mode === 'oversee') {
            setActive.mutate({ serviceId: selected.id, label })
        }
    }

    const mode = settings?.mode === 'current' ? 'current' : 'oversee'
    const setMode = (oversee: boolean) => {
        if (!settings) return
        updateSettings.mutate({ ...settings, mode: oversee ? 'oversee' : 'current' })
    }

    const submitService = () => {
        if (!newService.name.trim()) return
        addService.mutate(
            {
                name: newService.name.trim(),
                url: newService.url.trim(),
                domains: newService.domains
                    .split(/[\n,]+/)
                    .map((domain) => domain.trim())
                    .filter(Boolean),
            },
            {
                onSuccess: () => {
                    setAddOpen(false)
                    setNewService({ name: '', url: '', domains: '' })
                },
            },
        )
    }

    if (isLoading && !data) return <Loading />

    return (
        <div className="flex w-full flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm text-muted-foreground">
                    {data?.updated
                        ? `Updated: ${new Date(data.updated).toLocaleString()}`
                        : 'Never updated'}
                    {data?.last_full
                        ? ` · Last full run: ${new Date(data.last_full).toLocaleString()}`
                        : ''}
                </p>
                <div className="flex flex-wrap items-center gap-2">
                    <label className="flex items-center gap-2 text-xs text-muted-foreground">
                        <Switch
                            checked={mode === 'oversee'}
                            onCheckedChange={setMode}
                        />
                        {mode === 'oversee' ? 'Oversee exit' : 'Current machine exit'}
                    </label>
                    <Button
                        variant="outline"
                        size="sm"
                        disabled={runRouting.isPending}
                        onClick={() => runRouting.mutate()}
                    >
                        <Play className="mr-2 size-4" />
                        Run now
                    </Button>
                    <Button
                        variant="outline"
                        size="sm"
                        disabled={downloading}
                        onClick={download}
                    >
                        <Download className="mr-2 size-4" />
                        Download
                    </Button>
                    <Button variant="outline" size="sm" onClick={openSettings}>
                        <Settings2 className="mr-2 size-4" />
                        Settings
                    </Button>
                </div>
            </div>

            {isError && (
                <p className="text-sm text-destructive">
                    Failed to load exit routing data.
                </p>
            )}

            {data && (
                <>
                    <Card>
                        <CardContent className="overflow-hidden rounded-lg p-1">
                            <ExitWorldMap report={data} />
                        </CardContent>
                    </Card>

                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
                        <div className="grid content-start grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-5">
                            <button
                                type="button"
                                onClick={() => setSelectedId('all')}
                                aria-pressed={selected?.id === 'all'}
                                style={{ aspectRatio: '1 / 1' }}
                                className={cn(
                                    'relative flex w-full self-start aspect-square flex-col items-center justify-center gap-2 rounded-lg border bg-card p-2 text-center transition-colors hover:bg-accent',
                                    selected?.id === 'all' &&
                                        'border-primary ring-1 ring-primary',
                                )}
                            >
                                <span
                                    className={cn(
                                        'absolute right-2 top-2 size-2 rounded-full',
                                        allActive.length
                                            ? 'bg-emerald-500'
                                            : 'bg-destructive',
                                    )}
                                />
                                <Globe className="size-8" />
                                <span className="text-xs font-medium">All services</span>
                            </button>
                            {data.services.map((service) => {
                                const isSelected = selected?.id === service.id
                                return (
                                    <button
                                        key={service.id}
                                        type="button"
                                        onClick={() => setSelectedId(service.id)}
                                        aria-pressed={isSelected}
                                        style={{ aspectRatio: '1 / 1' }}
                                        className={cn(
                                            'relative flex w-full self-start aspect-square flex-col items-center justify-center gap-2 rounded-lg border bg-card p-2 text-center transition-colors hover:bg-accent',
                                            isSelected &&
                                                'border-primary ring-1 ring-primary',
                                        )}
                                    >
                                        <span
                                            className={cn(
                                                'absolute right-2 top-2 size-2 rounded-full',
                                                service.active
                                                    ? 'bg-emerald-500'
                                                    : 'bg-destructive',
                                            )}
                                        />
                                        <ProviderIcon id={service.id} />
                                        <span className="text-xs font-medium">
                                            {service.name}
                                        </span>
                                    </button>
                                )
                            })}
                            <button
                                type="button"
                                onClick={() => setAddOpen(true)}
                                style={{ aspectRatio: '1 / 1' }}
                                className="relative flex w-full self-start aspect-square flex-col items-center justify-center gap-2 rounded-lg border border-dashed bg-card p-2 text-center text-muted-foreground transition-colors hover:bg-accent"
                            >
                                <Plus className="size-8" />
                                <span className="text-xs font-medium">Add service</span>
                            </button>
                        </div>

                        <Card className="h-fit">
                            <CardHeader className="pb-2">
                                <CardTitle className="text-lg">
                                    {selected?.name ?? 'No service selected'}
                                </CardTitle>
                                {selected?.domains.length ? (
                                    <p className="text-xs text-muted-foreground">
                                        {selected.domains.join(', ')}
                                    </p>
                                ) : null}
                            </CardHeader>
                            <CardContent className="flex max-h-[30rem] flex-col gap-2 overflow-y-auto pr-1">
                                <p className="text-xs text-muted-foreground">
                                    {mode === 'oversee'
                                        ? `Click a node to route ${selected?.id === 'all' ? 'every service' : 'this service'} through it.`
                                        : 'Routing through the current machine exit.'}
                                </p>
                                {rowsActive.length === 0 ? (
                                    <p className="text-sm text-muted-foreground">
                                        No active node
                                    </p>
                                ) : (
                                    rowsActive.map((node) => (
                                        <NodeRow
                                            key={node.label}
                                            node={node}
                                            active
                                            refreshing={
                                                refreshNode.isPending &&
                                                refreshNode.variables === node.label
                                            }
                                            onRefresh={refresh}
                                            onSelect={mode === 'oversee' ? selectNode : undefined}
                                        />
                                    ))
                                )}
                                {rowsBackups.length > 0 && (
                                    <p className="mt-2 text-xs font-medium uppercase text-muted-foreground">
                                        Backups
                                    </p>
                                )}
                                {rowsBackups.map((node) => (
                                    <NodeRow
                                        key={node.label}
                                        node={node}
                                        refreshing={
                                            refreshNode.isPending &&
                                            refreshNode.variables === node.label
                                        }
                                        onRefresh={refresh}
                                        onSelect={selectNode}
                                    />
                                ))}
                            </CardContent>
                        </Card>
                    </div>
                </>
            )}

            <Dialog open={addOpen} onOpenChange={setAddOpen}>
                <DialogContent className="sm:max-w-[28rem]">
                    <DialogHeader>
                        <DialogTitle>Add AI service</DialogTitle>
                    </DialogHeader>
                    <div className="grid gap-3 py-2">
                        <div className="grid gap-1.5">
                            <Label htmlFor="svc-name">Name</Label>
                            <Input
                                id="svc-name"
                                value={newService.name}
                                placeholder="e.g. Kimi"
                                onChange={(event) =>
                                    setNewService({
                                        ...newService,
                                        name: event.target.value,
                                    })
                                }
                            />
                        </div>
                        <div className="grid gap-1.5">
                            <Label htmlFor="svc-url">Probe URL</Label>
                            <Input
                                id="svc-url"
                                value={newService.url}
                                placeholder="https://kimi.moonshot.cn/"
                                onChange={(event) =>
                                    setNewService({ ...newService, url: event.target.value })
                                }
                            />
                        </div>
                        <div className="grid gap-1.5">
                            <Label htmlFor="svc-domains">
                                Domains (one per line, optional)
                            </Label>
                            <Textarea
                                id="svc-domains"
                                value={newService.domains}
                                placeholder="kimi.moonshot.cn"
                                rows={3}
                                onChange={(event) =>
                                    setNewService({
                                        ...newService,
                                        domains: event.target.value,
                                    })
                                }
                            />
                        </div>
                    </div>
                    <DialogFooter>
                        <Button
                            onClick={submitService}
                            disabled={!newService.name.trim() || addService.isPending}
                        >
                            Add service
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>

            <Dialog open={settingsOpen} onOpenChange={setSettingsOpen}>
                <DialogContent className="sm:max-w-[32rem]">
                    <DialogHeader>
                        <DialogTitle>Exit routing settings</DialogTitle>
                    </DialogHeader>
                    <div className="grid gap-4 py-2">
                        <div className="flex items-center justify-between gap-2">
                            <Label htmlFor="exit-enabled">Enabled</Label>
                            <Switch
                                id="exit-enabled"
                                checked={draft.enabled}
                                onCheckedChange={(checked) =>
                                    setDraft({ ...draft, enabled: checked })
                                }
                            />
                        </div>
                        <div className="grid grid-cols-2 gap-3">
                            <div className="grid gap-1.5">
                                <Label htmlFor="exit-interval">Interval (hours)</Label>
                                <Input
                                    id="exit-interval"
                                    type="number"
                                    min={1}
                                    max={168}
                                    value={draft.interval_hours}
                                    onChange={(event) =>
                                        setDraft({
                                            ...draft,
                                            interval_hours: toNumber(
                                                event.target.value,
                                                draft.interval_hours,
                                            ),
                                        })
                                    }
                                />
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="exit-health">Health (minutes)</Label>
                                <Input
                                    id="exit-health"
                                    type="number"
                                    min={1}
                                    max={120}
                                    value={draft.health_minutes}
                                    onChange={(event) =>
                                        setDraft({
                                            ...draft,
                                            health_minutes: toNumber(
                                                event.target.value,
                                                draft.health_minutes,
                                            ),
                                        })
                                    }
                                />
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="exit-backups">Backups per service</Label>
                                <Input
                                    id="exit-backups"
                                    type="number"
                                    min={1}
                                    max={16}
                                    value={draft.backups_per_service}
                                    onChange={(event) =>
                                        setDraft({
                                            ...draft,
                                            backups_per_service: toNumber(
                                                event.target.value,
                                                draft.backups_per_service,
                                            ),
                                        })
                                    }
                                />
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="exit-max">Max proposed</Label>
                                <Input
                                    id="exit-max"
                                    type="number"
                                    min={0}
                                    max={60}
                                    value={draft.max_proposed}
                                    onChange={(event) =>
                                        setDraft({
                                            ...draft,
                                            max_proposed: toNumber(
                                                event.target.value,
                                                draft.max_proposed,
                                            ),
                                        })
                                    }
                                />
                            </div>
                        </div>
                        <div className="grid gap-1.5">
                            <Label htmlFor="exit-sources">Sources (one per line)</Label>
                            <Textarea
                                id="exit-sources"
                                rows={5}
                                value={sourcesText}
                                onChange={(event) => setSourcesText(event.target.value)}
                            />
                        </div>
                    </div>
                    <DialogFooter>
                        <Button variant="outline" onClick={() => setSettingsOpen(false)}>
                            Cancel
                        </Button>
                        <Button onClick={saveSettings} disabled={updateSettings.isPending}>
                            Save
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>
        </div>
    )
}

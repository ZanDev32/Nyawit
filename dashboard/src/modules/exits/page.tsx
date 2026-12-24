import { Download, Globe, Loader2, Play, Plus, RefreshCw, Settings2 } from 'lucide-react'
import { useEffect, useMemo, useState, type FC } from 'react'
import { useTranslation } from 'react-i18next'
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
import playIcon from './icons/play.svg?raw'
import {
    Alert,
    AlertDescription,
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
    Page,
    Sheet,
    SheetContent,
    SheetFooter,
    SheetHeader,
    SheetTitle,
    Switch,
    Textarea,
} from '@nyawit/common/components'
import { cn, fetch, queryClient } from '@nyawit/common/utils'
import { toast } from 'sonner'
import { downloadExitReport } from './api'
import {
    ExitRoutingQueryKey,
    useExitRoutingQuery,
    useExitSettingsQuery,
    useAddExitServiceMutation,
    useRefreshExitNodeMutation,
    useSetServiceActiveMutation,
    useSetServiceCountryMutation,
    useSetServiceModeMutation,
    useRunExitRoutingMutation,
    useUpdateExitSettingsMutation,
    type ExitNode,
    type ExitRoutingReport,
    type ExitSettings,
} from './api/routing.query'
import { ExitWorldMap } from './world-map'

// Restarting the node backend drops the admin's own VPN connection, so the
// switch response may never arrive. Poll until the panel is reachable again
// and report what the server actually persisted.
const confirmActiveSwitch = async (serviceId: string, label: string) => {
    const deadline = Date.now() + 60_000
    let staleSince: number | null = null
    while (Date.now() < deadline) {
        try {
            const report = await fetch<ExitRoutingReport>('/exits/routing', {
                signal: AbortSignal.timeout(5_000),
            })
            queryClient.setQueryData([ExitRoutingQueryKey], report)
            const service = report.services.find((item) => item.id === serviceId)
            if (service?.active?.label === label) return true
            staleSince ??= Date.now()
            if (Date.now() - staleSince > 10_000) return false
        } catch {
            // Still disconnected while the backend restarts; keep waiting.
        }
        await new Promise((resolve) => setTimeout(resolve, 2_000))
    }
    return false
}

const SERVICE_ICONS: Record<string, string> = {
    chatgpt: chatgptIcon,
    claude: claudeIcon,
    'google-ai': geminiIcon,
    grok: grokIcon,
    perplexity: perplexityIcon,
    copilot: copilotIcon,
    deepseek: deepseekIcon,
    mistral: mistralIcon,
    meta: metaIcon,
    poe: poeIcon,
    play: playIcon,
}

const ProviderIcon: FC<{ id: string; icon?: string }> = ({ id, icon }) => {
    if (icon) {
        return <img src={icon} alt="" className="size-8 rounded object-contain" />
    }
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
}

const toNumber = (value: string, fallback: number) => {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : fallback
}

type NodeRowProps = {
    node: ExitNode
    active?: boolean
    pending?: boolean
    disabled?: boolean
    refreshing: boolean
    onRefresh: (label: string) => void
    onSelect?: (label: string) => void
}

const NodeRow: FC<NodeRowProps> = ({
    node,
    active,
    pending,
    disabled,
    refreshing,
    onRefresh,
    onSelect,
}) => {
    const { t } = useTranslation()
    const interactive = Boolean(onSelect) && !disabled && !pending

    return (
        <div
            role={interactive ? 'button' : undefined}
            tabIndex={interactive ? 0 : undefined}
            onClick={interactive ? () => onSelect?.(node.label) : undefined}
            onKeyDown={
                interactive
                    ? (event) => {
                          if (event.key === 'Enter' || event.key === ' ') {
                              event.preventDefault()
                              onSelect?.(node.label)
                          }
                      }
                    : undefined
            }
            aria-busy={pending || undefined}
            aria-disabled={disabled || pending || undefined}
            title={
                interactive
                    ? t(
                          'exit-routing.nodes.select',
                          'Click to route this service through this node',
                      )
                    : undefined
            }
            className={cn(
                'flex min-h-16 items-center gap-2 rounded-lg border p-3 transition-colors',
                active && 'border-primary bg-accent',
                pending && 'border-primary/60 bg-accent',
                disabled && 'opacity-60',
                interactive &&
                    'cursor-pointer hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            )}
        >
            <span className="inline-flex shrink-0 items-center gap-1.5 text-xs text-muted-foreground">
                <span
                    aria-hidden="true"
                    className={cn(
                        'size-2 rounded-full',
                        node.online ? 'bg-primary' : 'bg-destructive',
                    )}
                />
                {node.online
                    ? t('exit-routing.nodes.online', 'Online')
                    : t('exit-routing.nodes.offline', 'Offline')}
            </span>
            <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-1.5">
                    <span className="truncate text-sm font-semibold">
                        {node.name || node.label}
                    </span>
                    {active && (
                        <Badge variant="outline" className="px-1.5 py-0 text-xs">
                            {t('exit-routing.nodes.active', 'Active')}
                        </Badge>
                    )}
                    {pending && (
                        <span
                            role="status"
                            className="inline-flex items-center gap-1 text-xs text-muted-foreground"
                        >
                            <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
                            {t('exit-routing.nodes.switching', 'Switching...')}
                        </span>
                    )}
                </div>
                <p dir="ltr" className="truncate font-mono text-xs text-muted-foreground">
                    {node.server}
                </p>
            </div>
            <div className="flex shrink-0 items-center gap-2">
                <span className="hidden text-xs text-muted-foreground xl:inline">
                    {node.country}
                    {node.google_country && node.google_country !== node.country
                        ? ` · Google ${node.google_country}`
                        : ''}
                    {node.city ? ` · ${node.city}` : ''}
                    {typeof node.speed === 'number' ? ` · ${node.speed.toFixed(2)}s` : ''}
                </span>
                <Badge variant="secondary" className="text-xs tabular-nums">
                    {node.coverage}
                </Badge>
                <Button
                    variant="ghost"
                    size="icon"
                    className="size-11"
                    aria-label={t('exit-routing.nodes.refresh', 'Refresh {{node}}', {
                        node: node.label,
                    })}
                    disabled={refreshing || pending || disabled}
                    onClick={(event) => {
                        event.stopPropagation()
                        onRefresh(node.label)
                    }}
                >
                    <RefreshCw
                        className={cn('size-4', refreshing && 'animate-spin')}
                    />
                </Button>
            </div>
        </div>
    )
}

export const ExitsPage: FC = () => {
    const { t, i18n } = useTranslation()
    const { data, isLoading, isError } = useExitRoutingQuery()
    const { data: settings } = useExitSettingsQuery()
    const updateSettings = useUpdateExitSettingsMutation()
    const runRouting = useRunExitRoutingMutation()
    const refreshNode = useRefreshExitNodeMutation()
    const setActive = useSetServiceActiveMutation()
    const addService = useAddExitServiceMutation()
    const setMode = useSetServiceModeMutation()
    const setCountry = useSetServiceCountryMutation()

    const [selectedId, setSelectedId] = useState<string | null>(null)
    const [switching, setSwitching] = useState<{
        serviceId: string
        label: string
    } | null>(null)
    const [settingsOpen, setSettingsOpen] = useState(false)
    const [addOpen, setAddOpen] = useState(false)
    const [newService, setNewService] = useState({ name: '', url: '', domains: '', icon: '' })
    const [draft, setDraft] = useState<ExitSettings>(EMPTY_SETTINGS)
    const [sourcesText, setSourcesText] = useState('')
    const [countryDraft, setCountryDraft] = useState('')
    const [downloading, setDownloading] = useState(false)

    const selected = useMemo(
        () =>
            data?.services.find((service) => service.id === selectedId) ??
            data?.services[0] ??
            null,
        [data, selectedId],
    )

    useEffect(() => {
        setCountryDraft(selected?.country ?? '')
    }, [selected?.id, selected?.country])

    const saveCountry = () => {
        if (!selected) return
        const value = countryDraft.trim().toUpperCase()
        if (value === (selected.country ?? '')) return
        setCountry.mutate(
            { serviceId: selected.id, country: value || null },
            {
                onSuccess: () =>
                    toast.success(
                        t('exit-routing.success.country', 'Country updated'),
                    ),
                onError: () =>
                    toast.error(
                        t(
                            'exit-routing.error.country',
                            'Could not update country',
                        ),
                    ),
            },
        )
    }

    const pendingSwitch = switching ?? undefined
    const switchBusy = Boolean(switching) || setActive.isPending
    const pendingForSelected =
        pendingSwitch && selected?.id === pendingSwitch.serviceId
            ? pendingSwitch
            : undefined
    const pendingNode = pendingForSelected
        ? selected?.active?.label === pendingForSelected.label
            ? selected.active
            : (selected?.backups.find(
                  (node) => node.label === pendingForSelected.label,
              ) ?? null)
        : null

    const openSettings = () => {
        const current = settings ?? EMPTY_SETTINGS
        setDraft(current)
        setSourcesText(current.sources.join('\n'))
        setSettingsOpen(true)
    }

    const saveSettings = () => {
        const sources = Array.from(
            new Set(
                sourcesText
                    .split('\n')
                    .map((line) => line.trim())
                    .filter(Boolean),
            ),
        )
        const invalid = sources.find(
            (url) =>
                !url.startsWith('http://') && !url.startsWith('https://'),
        )
        if (invalid) {
            toast.error(
                t(
                    'exit-routing.error.sources',
                    'Sources must start with http:// or https://',
                ),
            )
            return
        }
        updateSettings.mutate(
            { ...draft, sources },
            {
                onSuccess: () => setSettingsOpen(false),
                onError: () =>
                    toast.error(
                        t(
                            'exit-routing.error.settings',
                            'Could not save settings',
                        ),
                    ),
            },
        )
    }

    const download = async () => {
        setDownloading(true)
        await downloadExitReport().catch(() => undefined)
        setDownloading(false)
    }

    const refresh = (label: string) => refreshNode.mutate(label)
    const selectNode = (label: string) => {
        if (!selected || selected.mode === 'current' || switchBusy) return
        if (selected.active?.label === label) return
        const { id: serviceId } = selected
        setSwitching({ serviceId, label })
        setActive.mutate(
            { serviceId, label },
            {
                onSuccess: () => setSwitching(null),
                onError: async (error: Error) => {
                    // HTTP errors answered; a missing response means the node
                    // restart tore down this admin's own connection.
                    if ((error as Error & { response?: unknown }).response) {
                        setSwitching(null)
                        toast.error(
                            t(
                                'exit-routing.error.switch',
                                'Could not switch the exit node',
                            ),
                            { description: error.message },
                        )
                        return
                    }
                    const applied = await confirmActiveSwitch(serviceId, label)
                    setSwitching(null)
                    if (applied) {
                        toast.success(
                            t('exit-routing.success.switch', 'Exit switched'),
                            {
                                description: t(
                                    'exit-routing.success.switchDescription',
                                    'The connection dropped while the backend restarted, and the route is live again.',
                                ),
                            },
                        )
                    } else {
                        toast.error(
                            t(
                                'exit-routing.error.unconfirmed',
                                'Could not confirm the exit switch',
                            ),
                            {
                                description: t(
                                    'exit-routing.error.unconfirmedDescription',
                                    'Reload the page to check the current exit.',
                                ),
                            },
                        )
                    }
                },
            },
        )
    }

    const setServiceMode = (overseas: boolean) => {
        if (!selected) return
        setMode.mutate({
            serviceId: selected.id,
            mode: overseas ? 'oversee' : 'current',
        })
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
                icon: newService.icon.trim(),
            },
            {
                onSuccess: () => {
                    setAddOpen(false)
                    setNewService({ name: '', url: '', domains: '', icon: '' })
                },
            },
        )
    }

    if (isLoading && !data) return <Loading />

    return (
        <Page
            title={t('exits')}
            description={t(
                'exit-routing.description',
                'Test service reachability and assign healthy exits to each service.',
            )}
            actions={
                <>
                    <Button
                        size="sm"
                        disabled={runRouting.isPending}
                        onClick={() => runRouting.mutate()}
                    >
                        <Play className="me-2 size-4" />
                        {t('exit-routing.actions.run', 'Run exit tests')}
                    </Button>
                    <Button
                        variant="outline"
                        size="sm"
                        disabled={downloading}
                        onClick={download}
                    >
                        <Download className="me-2 size-4" />
                        {t('exit-routing.actions.download', 'Download report')}
                    </Button>
                    <Button variant="outline" size="sm" onClick={openSettings}>
                        <Settings2 className="me-2 size-4" />
                        {t('exit-routing.actions.settings', 'Settings')}
                    </Button>
                </>
            }
        >
            <div className="flex w-full min-w-0 flex-col gap-4">
                <p className="text-sm text-muted-foreground">
                    {data?.updated
                        ? t('exit-routing.metadata.updated', 'Updated: {{date}}', {
                              date: new Date(data.updated).toLocaleString(i18n.language),
                          })
                        : t('exit-routing.metadata.neverUpdated', 'Never updated')}
                    {data?.last_full
                        ? ` · ${t('exit-routing.metadata.lastFull', 'Last full run: {{date}}', {
                              date: new Date(data.last_full).toLocaleString(i18n.language),
                          })}`
                        : ''}
                </p>

                {isError && (
                    <Alert variant="destructive">
                        <AlertDescription>
                            {t(
                                'exit-routing.error.load',
                                'Failed to load exit routing data.',
                            )}
                        </AlertDescription>
                    </Alert>
                )}

                {data && (
                    <>
                        <Card>
                            <CardContent className="overflow-hidden p-0">
                                <ExitWorldMap report={data} />
                            </CardContent>
                        </Card>

                        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                            <Card className="min-w-0 lg:col-span-7">
                                <CardHeader className="flex flex-row items-center justify-between gap-3 space-y-0">
                                    <CardTitle className="text-base">
                                        {t('exit-routing.services.title', 'Services')}
                                    </CardTitle>
                                    <Button
                                        variant="outline"
                                        size="sm"
                                        onClick={() => setAddOpen(true)}
                                    >
                                        <Plus className="me-2 size-4" />
                                        {t('exit-routing.actions.addService', 'Add service')}
                                    </Button>
                                </CardHeader>
                                <CardContent>
                                    <div className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 xl:grid-cols-3">
                                        {data.services.map((service) => {
                                            const isSelected = selected?.id === service.id
                                            return (
                                                <button
                                                    key={service.id}
                                                    type="button"
                                                    onClick={() => setSelectedId(service.id)}
                                                    aria-pressed={isSelected}
                                                    className={cn(
                                                        'relative flex min-h-28 w-full flex-col gap-3 rounded-lg border bg-card p-3 text-start transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                                                        isSelected &&
                                                            'border-primary bg-accent ring-1 ring-primary',
                                                    )}
                                                >
                                                    <span className="flex items-center gap-3 pe-2">
                                                        <ProviderIcon
                                                            id={service.id}
                                                            icon={service.icon}
                                                        />
                                                        <span className="min-w-0 truncate text-sm font-semibold">
                                                            {service.name}
                                                        </span>
                                                    </span>
                                                    <span className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                                                        <span>
                                                            {service.mode === 'current'
                                                                ? t(
                                                                      'exit-routing.mode.current',
                                                                      'Machine exit',
                                                                  )
                                                                : t(
                                                                      'exit-routing.mode.overseas',
                                                                      'Overseas exit',
                                                                  )}
                                                        </span>
                                                        {pendingSwitch?.serviceId === service.id ? (
                                                            <span
                                                                role="status"
                                                                className="inline-flex items-center gap-1.5 text-primary"
                                                            >
                                                                <Loader2
                                                                    className="size-3 animate-spin"
                                                                    aria-hidden="true"
                                                                />
                                                                {t(
                                                                    'exit-routing.services.applying',
                                                                    'Applying...',
                                                                )}
                                                            </span>
                                                        ) : (
                                                            <span className="inline-flex items-center gap-1.5">
                                                                <span
                                                                    aria-hidden="true"
                                                                    className={cn(
                                                                        'size-2 rounded-full',
                                                                        service.active
                                                                            ? 'bg-primary'
                                                                            : 'bg-destructive',
                                                                    )}
                                                                />
                                                                {service.active
                                                                    ? t(
                                                                          'exit-routing.services.connected',
                                                                          'Exit assigned',
                                                                      )
                                                                    : service.unsatisfiable
                                                                      ? t(
                                                                            'exit-routing.services.unsatisfiable',
                                                                            'No exit Google geolocates as {{country}} — direct',
                                                                            {
                                                                                country:
                                                                                    service.required_google_country ??
                                                                                    '?',
                                                                            },
                                                                        )
                                                                      : t(
                                                                            'exit-routing.services.disconnected',
                                                                            'No active exit',
                                                                        )}
                                                            </span>
                                                        )}
                                                    </span>
                                                </button>
                                            )
                                        })}
                                        {data.services.length === 0 && (
                                            <div className="col-span-full flex flex-col items-center gap-2 p-8 text-center">
                                                <Globe className="size-6 text-muted-foreground" />
                                                <p className="text-base font-semibold">
                                                    {t(
                                                        'exit-routing.services.emptyTitle',
                                                        'No services yet',
                                                    )}
                                                </p>
                                                <p className="text-sm text-muted-foreground">
                                                    {t(
                                                        'exit-routing.services.emptyDescription',
                                                        'Add a service to start testing its exits.',
                                                    )}
                                                </p>
                                                <Button
                                                    className="mt-2"
                                                    variant="outline"
                                                    onClick={() => setAddOpen(true)}
                                                >
                                                    <Plus className="me-2 size-4" />
                                                    {t(
                                                        'exit-routing.actions.addService',
                                                        'Add service',
                                                    )}
                                                </Button>
                                            </div>
                                        )}
                                    </div>
                                </CardContent>
                            </Card>

                            <Card className="h-fit min-w-0 lg:col-span-5">
                                <CardHeader className="space-y-3">
                                    <div className="flex flex-wrap items-center justify-between gap-3">
                                        <CardTitle className="text-base">
                                            {selected?.name ??
                                                t(
                                                    'exit-routing.routing.noSelection',
                                                    'No service selected',
                                                )}
                                        </CardTitle>
                                        {selected ? (
                                            <div className="flex flex-wrap items-center gap-3">
                                                <div className="flex items-center gap-2">
                                                    <Label
                                                        htmlFor="service-mode"
                                                        className="text-xs text-muted-foreground"
                                                    >
                                                        {selected.mode === 'current'
                                                            ? t(
                                                                  'exit-routing.mode.current',
                                                                  'Machine exit',
                                                              )
                                                            : t(
                                                                  'exit-routing.mode.overseas',
                                                                  'Overseas exit',
                                                              )}
                                                    </Label>
                                                    <Switch
                                                        id="service-mode"
                                                        checked={selected.mode !== 'current'}
                                                        disabled={
                                                            switchBusy ||
                                                            setMode.isPending
                                                        }
                                                        onCheckedChange={setServiceMode}
                                                    />
                                                </div>
                                                <div className="flex items-center gap-1.5">
                                                    <Label
                                                        htmlFor="service-country"
                                                        className="text-xs text-muted-foreground"
                                                    >
                                                        {t(
                                                            'exit-routing.routing.country',
                                                            'Country',
                                                        )}
                                                    </Label>
                                                    <Input
                                                        id="service-country"
                                                        dir="ltr"
                                                        className="h-8 w-16 font-mono uppercase"
                                                        maxLength={2}
                                                        placeholder={t(
                                                            'exit-routing.routing.countryPlaceholder',
                                                            'Any',
                                                        )}
                                                        value={countryDraft}
                                                        disabled={setCountry.isPending}
                                                        onChange={(event) =>
                                                            setCountryDraft(
                                                                event.target.value,
                                                            )
                                                        }
                                                        onKeyDown={(event) => {
                                                            if (event.key === 'Enter') {
                                                                event.preventDefault()
                                                                saveCountry()
                                                            }
                                                        }}
                                                    />
                                                    <Button
                                                        size="sm"
                                                        variant="outline"
                                                        disabled={setCountry.isPending}
                                                        onClick={saveCountry}
                                                    >
                                                        {t(
                                                            'exit-routing.actions.applyCountry',
                                                            'Set',
                                                        )}
                                                    </Button>
                                                </div>
                                            </div>
                                        ) : null}
                                    </div>
                                    {selected?.domains.length ? (
                                        <p
                                            dir="ltr"
                                            className="break-words font-mono text-xs text-muted-foreground"
                                        >
                                            {selected.domains.join(', ')}
                                        </p>
                                    ) : null}
                                </CardHeader>
                                <CardContent className="flex max-h-[30rem] flex-col gap-2 overflow-y-auto pe-1">
                                    <p className="text-xs text-muted-foreground">
                                        {!selected
                                            ? t(
                                                  'exit-routing.routing.selectService',
                                                  'Select a service to manage its routing.',
                                              )
                                            : selected.mode === 'current'
                                              ? t(
                                                    'exit-routing.routing.currentDescription',
                                                    'Routing through the current machine exit.',
                                                )
                                              : t(
                                                    'exit-routing.routing.overseasDescription',
                                                    'Click a node to route this service through it.',
                                                )}
                                    </p>
                                    {pendingNode ? (
                                        <p
                                            role="status"
                                            aria-live="polite"
                                            className="flex items-start gap-2 rounded-md border border-primary/40 bg-primary/5 p-2 text-xs text-muted-foreground"
                                        >
                                            <Loader2
                                                className="mt-0.5 size-3.5 shrink-0 animate-spin text-primary"
                                                aria-hidden="true"
                                            />
                                            <span>
                                                {t(
                                                    'exit-routing.routing.applying',
                                                    'Applying the route through {{node}}. The backend restarts, so this can take a few seconds.',
                                                    {
                                                        node:
                                                            pendingNode.name ||
                                                            pendingNode.label,
                                                    },
                                                )}
                                            </span>
                                        </p>
                                    ) : null}
                                    {selected?.active ? (
                                        <NodeRow
                                            node={selected.active}
                                            active
                                            pending={
                                                pendingForSelected?.label ===
                                                selected.active.label
                                            }
                                            disabled={switchBusy}
                                            refreshing={
                                                refreshNode.isPending &&
                                                refreshNode.variables === selected.active.label
                                            }
                                            onRefresh={refresh}
                                            onSelect={
                                                selected.mode === 'current'
                                                    ? undefined
                                                    : selectNode
                                            }
                                        />
                                    ) : selected ? (
                                        <p className="text-sm text-muted-foreground">
                                            {t(
                                                'exit-routing.routing.noActive',
                                                'No exit currently passes this service.',
                                            )}
                                        </p>
                                    ) : null}
                                    {(selected?.backups.length ?? 0) > 0 && (
                                        <p className="mt-2 text-xs font-semibold uppercase text-muted-foreground">
                                            {t('exit-routing.routing.backups', 'Backups')}
                                        </p>
                                    )}
                                    {selected?.backups.map((node) => (
                                        <NodeRow
                                            key={node.label}
                                            node={node}
                                            pending={
                                                pendingForSelected?.label === node.label
                                            }
                                            disabled={switchBusy}
                                            refreshing={
                                                refreshNode.isPending &&
                                                refreshNode.variables === node.label
                                            }
                                            onRefresh={refresh}
                                            onSelect={
                                                selected.mode === 'current'
                                                    ? undefined
                                                    : selectNode
                                            }
                                        />
                                    ))}
                                </CardContent>
                            </Card>
                        </div>
                    </>
                )}

                <Dialog open={addOpen} onOpenChange={setAddOpen}>
                    <DialogContent className="sm:max-w-[560px]">
                        <DialogHeader>
                            <DialogTitle>
                                {t('exit-routing.addService.title', 'Add AI service')}
                            </DialogTitle>
                        </DialogHeader>
                        <div className="grid gap-4 py-2">
                            <div className="grid gap-1.5">
                                <Label htmlFor="svc-name">
                                    {t('exit-routing.addService.name', 'Name')}
                                </Label>
                                <Input
                                    id="svc-name"
                                    value={newService.name}
                                    placeholder={t(
                                        'exit-routing.addService.namePlaceholder',
                                        'e.g. Kimi',
                                    )}
                                    onChange={(event) =>
                                        setNewService({
                                            ...newService,
                                            name: event.target.value,
                                        })
                                    }
                                />
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="svc-url">
                                    {t('exit-routing.addService.url', 'Probe URL')}
                                </Label>
                                <Input
                                    id="svc-url"
                                    dir="ltr"
                                    value={newService.url}
                                    placeholder="https://kimi.moonshot.cn/"
                                    onChange={(event) =>
                                        setNewService({
                                            ...newService,
                                            url: event.target.value,
                                        })
                                    }
                                />
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="svc-icon">
                                    {t(
                                        'exit-routing.addService.icon',
                                        'Icon URL or upload (optional)',
                                    )}
                                </Label>
                                <Input
                                    id="svc-icon"
                                    dir="ltr"
                                    value={newService.icon}
                                    placeholder="https://…/icon.svg"
                                    onChange={(event) =>
                                        setNewService({
                                            ...newService,
                                            icon: event.target.value,
                                        })
                                    }
                                />
                                <Input
                                    type="file"
                                    accept="image/*"
                                    aria-label={t(
                                        'exit-routing.addService.uploadIcon',
                                        'Upload service icon',
                                    )}
                                    onChange={(event) => {
                                        const file = event.target.files?.[0]
                                        if (!file) return
                                        if (file.size > 300_000) {
                                            window.alert(
                                                t(
                                                    'exit-routing.addService.iconTooLarge',
                                                    'Icon must be under 300 KB',
                                                ),
                                            )
                                            return
                                        }
                                        const reader = new FileReader()
                                        reader.onload = () =>
                                            setNewService((current) => ({
                                                ...current,
                                                icon: String(reader.result ?? ''),
                                            }))
                                        reader.readAsDataURL(file)
                                    }}
                                />
                                {newService.icon ? (
                                    <img
                                        src={newService.icon}
                                        alt=""
                                        className="size-10 rounded object-contain"
                                    />
                                ) : null}
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="svc-domains">
                                    {t(
                                        'exit-routing.addService.domains',
                                        'Domains (one per line, optional)',
                                    )}
                                </Label>
                                <Textarea
                                    id="svc-domains"
                                    dir="ltr"
                                    className="font-mono"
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
                                {t('exit-routing.actions.addService', 'Add service')}
                            </Button>
                        </DialogFooter>
                    </DialogContent>
                </Dialog>

                <Sheet open={settingsOpen} onOpenChange={setSettingsOpen}>
                    <SheetContent className="flex w-full flex-col overflow-y-auto sm:max-w-[560px]">
                        <SheetHeader>
                            <SheetTitle>
                                {t('exit-routing.settings.title', 'Exit routing settings')}
                            </SheetTitle>
                        </SheetHeader>
                        <div className="grid flex-1 gap-4 py-4">
                            <div className="flex min-h-11 items-center justify-between gap-2">
                                <Label htmlFor="exit-enabled">
                                    {t('exit-routing.settings.enabled', 'Enabled')}
                                </Label>
                                <Switch
                                    id="exit-enabled"
                                    checked={draft.enabled}
                                    onCheckedChange={(checked) =>
                                        setDraft({ ...draft, enabled: checked })
                                    }
                                />
                            </div>
                            <div className="grid grid-cols-1 gap-4 min-[420px]:grid-cols-2">
                                <div className="grid gap-1.5">
                                    <Label htmlFor="exit-interval">
                                        {t('exit-routing.settings.interval', 'Interval (hours)')}
                                    </Label>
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
                                    <Label htmlFor="exit-health">
                                        {t('exit-routing.settings.health', 'Health (minutes)')}
                                    </Label>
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
                                    <Label htmlFor="exit-backups">
                                        {t(
                                            'exit-routing.settings.backups',
                                            'Backups per service',
                                        )}
                                    </Label>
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
                                    <Label htmlFor="exit-max">
                                        {t('exit-routing.settings.maxProposed', 'Max proposed')}
                                    </Label>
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
                                <Label htmlFor="exit-sources">
                                    {t(
                                        'exit-routing.settings.sources',
                                        'Sources (one per line)',
                                    )}
                                </Label>
                                <Textarea
                                    id="exit-sources"
                                    dir="ltr"
                                    className="font-mono"
                                    rows={5}
                                    value={sourcesText}
                                    onChange={(event) => setSourcesText(event.target.value)}
                                />
                            </div>
                        </div>
                        <SheetFooter className="gap-2 sm:space-x-0">
                            <Button
                                variant="outline"
                                onClick={() => setSettingsOpen(false)}
                            >
                                {t('exit-routing.actions.cancel', 'Cancel')}
                            </Button>
                            <Button
                                onClick={saveSettings}
                                disabled={updateSettings.isPending}
                            >
                                {t('exit-routing.actions.save', 'Save')}
                            </Button>
                        </SheetFooter>
                    </SheetContent>
                </Sheet>
            </div>
        </Page>
    )
}

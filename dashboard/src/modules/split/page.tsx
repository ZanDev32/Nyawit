import { Download, Eye, Plus, Save, X } from 'lucide-react'
import { useEffect, useMemo, useState, type FC } from 'react'
import {
    Badge,
    Button,
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
    Input,
    Label,
    Loading,
    Switch,
} from '@marzneshin/common/components'
import {
    fetchSplitPreview,
    useSplitConfigQuery,
    useSplitOptionsQuery,
    useUpdateSplitConfigMutation,
    type SplitSettings,
} from './api/split.query'

const EMPTY: SplitSettings = {
    enabled: true,
    presets: {},
    dns_cn: 'https://223.5.5.5/dns-query',
    dns_remote: 'https://1.1.1.2/dns-query',
    dns_local: 'local',
    dns_strategy: 'prefer_ipv4',
    final: 'proxy',
}

const STRATEGIES = ['prefer_ipv4', 'ipv4_only', 'prefer_ipv6', 'ipv6_only']
const OUTBOUNDS = ['proxy', 'direct']

export const SplitPage: FC = () => {
    const { data, isLoading } = useSplitConfigQuery()
    const { data: options } = useSplitOptionsQuery()
    const update = useUpdateSplitConfigMutation()

    const [draft, setDraft] = useState<SplitSettings>(EMPTY)
    const [region, setRegion] = useState('cn')
    const [newDomain, setNewDomain] = useState('')
    const [bulk, setBulk] = useState(false)
    const [bulkText, setBulkText] = useState('')
    const [preview, setPreview] = useState<string | null>(null)
    const [previewOpen, setPreviewOpen] = useState(false)
    const [previewing, setPreviewing] = useState(false)

    useEffect(() => {
        if (!data) return
        setDraft(data)
    }, [data])

    const preset = draft.presets[region]
    useEffect(() => {
        setBulkText((preset?.domains ?? []).join('\n'))
    }, [preset?.domains, region])

    const ruleSets = useMemo(
        () => (options?.rule_sets ?? []).filter((item) => item.region === region),
        [options, region],
    )

    if (isLoading && !data) return <Loading />
    if (!preset) return <Loading />

    const patchPreset = (changes: Partial<typeof preset>) =>
        setDraft({
            ...draft,
            presets: {
                ...draft.presets,
                [region]: { ...preset, ...changes },
            },
        })

    const addDomain = () => {
        const value = newDomain.trim()
        if (!value || preset.domains.includes(value)) return
        patchPreset({ domains: [...preset.domains, value] })
        setNewDomain('')
    }

    const removeDomain = (value: string) =>
        patchPreset({ domains: preset.domains.filter((d) => d !== value) })

    const toggleRuleSet = (tag: string) =>
        patchPreset({
            rule_sets: preset.rule_sets.includes(tag)
                ? preset.rule_sets.filter((item) => item !== tag)
                : [...preset.rule_sets, tag],
        })

    const save = () =>
        update.mutate({
            ...draft,
            presets: {
                ...draft.presets,
                [region]: {
                    ...preset,
                    domains: bulk
                        ? bulkText
                              .split('\n')
                              .map((d) => d.trim())
                              .filter(Boolean)
                        : preset.domains,
                },
            },
        })

    const showPreview = async () => {
        setPreviewing(true)
        try {
            const result = await fetchSplitPreview()
            setPreview(JSON.stringify(result, null, 2))
            setPreviewOpen(true)
        } finally {
            setPreviewing(false)
        }
    }

    const download = () => {
        if (!preview) return
        const blob = new Blob([preview], { type: 'application/json' })
        const url = URL.createObjectURL(blob)
        const anchor = document.createElement('a')
        anchor.href = url
        anchor.download = 'sing-box.json'
        anchor.click()
        URL.revokeObjectURL(url)
    }

    const enabledRegions = Object.entries(draft.presets)
        .filter(([, value]) => value.enabled)
        .map(([key]) => options?.regions.find((r) => r.id === key)?.name ?? key)

    return (
        <div className="flex w-full flex-col gap-4 pb-16">
            <p className="max-w-2xl text-sm text-muted-foreground">
                Pick regions whose sites should bypass the VPN. Everything else
                always goes through your subscription.
            </p>

            <div className="grid gap-3 sm:grid-cols-3">
                {(options?.regions ?? []).map((item) => {
                    const value = draft.presets[item.id]
                    const selected = region === item.id
                    return (
                        <button
                            key={item.id}
                            type="button"
                            onClick={() => setRegion(item.id)}
                            className={`rounded-lg border p-3 text-left transition-colors ${
                                selected
                                    ? 'border-primary ring-1 ring-primary'
                                    : 'hover:bg-accent/40'
                            }`}
                        >
                            <div className="flex items-center justify-between gap-2">
                                <span className="flex items-center gap-2 text-sm font-medium">
                                    <span className="text-lg">{item.flag}</span>
                                    {item.name}
                                </span>
                                <span
                                    onClick={(event) => event.stopPropagation()}
                                    onKeyDown={(event) => event.stopPropagation()}
                                    role="presentation"
                                >
                                    <Switch
                                        checked={value?.enabled ?? false}
                                        onCheckedChange={(enabled) =>
                                            setDraft({
                                                ...draft,
                                                presets: {
                                                    ...draft.presets,
                                                    [item.id]: {
                                                        ...value,
                                                        enabled,
                                                    },
                                                },
                                            })
                                        }
                                    />
                                </span>
                            </div>
                            <p className="mt-1 text-xs text-muted-foreground">
                                {value?.enabled
                                    ? `Direct · ${value.domains.length} domains, ${value.rule_sets.length} lists`
                                    : 'Through the VPN'}
                            </p>
                        </button>
                    )
                })}
            </div>

            <Card>
                <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                        <CardTitle className="text-base">
                            {options?.regions.find((r) => r.id === region)?.flag}{' '}
                            {options?.regions.find((r) => r.id === region)?.name}{' '}
                            preset
                        </CardTitle>
                        <div className="flex items-center gap-2">
                            <Badge variant={preset?.enabled ? 'default' : 'secondary'}>
                                {preset?.enabled ? 'Direct' : 'Via VPN'}
                            </Badge>
                            <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => setBulk(!bulk)}
                            >
                                {bulk ? 'Chip editor' : 'Bulk edit'}
                            </Button>
                        </div>
                    </div>
                </CardHeader>
                <CardContent className="grid gap-4 lg:grid-cols-2">
                    <div className="flex flex-col gap-2">
                        <p className="text-sm font-medium">Site lists</p>
                        {ruleSets.map((item) => (
                            <label
                                key={item.tag}
                                className="flex cursor-pointer items-center justify-between gap-3 rounded-md border p-2 text-sm hover:bg-accent/40"
                            >
                                <span>{item.label}</span>
                                <input
                                    type="checkbox"
                                    className="size-4 accent-primary"
                                    checked={preset?.rule_sets.includes(item.tag) ?? false}
                                    onChange={() => toggleRuleSet(item.tag)}
                                />
                            </label>
                        ))}
                        {ruleSets.length === 0 && (
                            <p className="text-sm text-muted-foreground">
                                No rule-sets for this region.
                            </p>
                        )}
                    </div>

                    <div className="flex flex-col gap-3">
                        <div className="flex items-center justify-between">
                            <p className="text-sm font-medium">Extra domains</p>
                            <Badge variant="secondary">
                                {preset?.domains.length ?? 0}
                            </Badge>
                        </div>
                        {bulk ? (
                            <textarea
                                className="min-h-[14rem] w-full rounded-md border bg-background p-2 font-mono text-xs"
                                value={bulkText}
                                onChange={(event) => setBulkText(event.target.value)}
                                placeholder={'example.ir\nschool.ru'}
                            />
                        ) : (
                            <>
                                <div className="flex max-h-56 flex-wrap gap-1.5 overflow-y-auto">
                                    {preset?.domains.map((domain) => (
                                        <span
                                            key={domain}
                                            className="inline-flex items-center gap-1 rounded-full border bg-muted px-2 py-0.5 font-mono text-xs"
                                        >
                                            {domain}
                                            <button
                                                type="button"
                                                aria-label={`Remove ${domain}`}
                                                onClick={() => removeDomain(domain)}
                                                className="text-muted-foreground hover:text-destructive"
                                            >
                                                <X className="size-3" />
                                            </button>
                                        </span>
                                    ))}
                                </div>
                                <div className="flex gap-2">
                                    <Input
                                        value={newDomain}
                                        placeholder={`add a ${options?.regions.find((r) => r.id === region)?.name ?? ''} domain`}
                                        onChange={(event) =>
                                            setNewDomain(event.target.value)
                                        }
                                        onKeyDown={(event) => {
                                            if (event.key === 'Enter') {
                                                event.preventDefault()
                                                addDomain()
                                            }
                                        }}
                                    />
                                    <Button variant="outline" onClick={addDomain}>
                                        <Plus className="mr-1 size-4" />
                                        Add
                                    </Button>
                                </div>
                            </>
                        )}
                    </div>
                </CardContent>
            </Card>

            <details className="rounded-lg border p-3">
                <summary className="cursor-pointer text-sm font-medium">
                    DNS & advanced
                </summary>
                <div className="mt-3 grid gap-3 md:grid-cols-3">
                    <div className="grid gap-1.5">
                        <Label htmlFor="dns-cn">Direct resolver</Label>
                        <Input
                            id="dns-cn"
                            value={draft.dns_cn}
                            onChange={(event) =>
                                setDraft({ ...draft, dns_cn: event.target.value })
                            }
                        />
                    </div>
                    <div className="grid gap-1.5">
                        <Label htmlFor="dns-remote">Remote resolver</Label>
                        <Input
                            id="dns-remote"
                            value={draft.dns_remote}
                            onChange={(event) =>
                                setDraft({ ...draft, dns_remote: event.target.value })
                            }
                        />
                    </div>
                    <div className="grid gap-1.5">
                        <Label htmlFor="dns-local">Local resolver</Label>
                        <Input
                            id="dns-local"
                            value={draft.dns_local}
                            onChange={(event) =>
                                setDraft({ ...draft, dns_local: event.target.value })
                            }
                        />
                    </div>
                    <div className="grid gap-1.5">
                        <Label htmlFor="strategy">Address strategy</Label>
                        <select
                            id="strategy"
                            className="h-9 rounded-md border bg-background px-2 text-sm"
                            value={draft.dns_strategy}
                            onChange={(event) =>
                                setDraft({ ...draft, dns_strategy: event.target.value })
                            }
                        >
                            {STRATEGIES.map((value) => (
                                <option key={value}>{value}</option>
                            ))}
                        </select>
                    </div>
                    <div className="grid gap-1.5">
                        <Label htmlFor="final">Default outbound</Label>
                        <select
                            id="final"
                            className="h-9 rounded-md border bg-background px-2 text-sm"
                            value={draft.final}
                            onChange={(event) =>
                                setDraft({ ...draft, final: event.target.value })
                            }
                        >
                            {OUTBOUNDS.map((value) => (
                                <option key={value}>{value}</option>
                            ))}
                        </select>
                    </div>
                </div>
            </details>

            <div className="sticky bottom-0 z-20 flex items-center justify-between gap-3 rounded-lg border bg-background/95 px-3 py-2 backdrop-blur">
                <p className="text-xs text-muted-foreground">
                    {enabledRegions.length
                        ? `Direct: ${enabledRegions.join(', ')}`
                        : 'All traffic goes through the VPN.'}
                </p>
                <div className="flex items-center gap-2">
                    <Button variant="outline" size="sm" onClick={showPreview} disabled={previewing}>
                        <Eye className="mr-2 size-4" />
                        Preview
                    </Button>
                    <Button size="sm" onClick={save} disabled={update.isPending}>
                        <Save className="mr-2 size-4" />
                        Save changes
                    </Button>
                </div>
            </div>

            <Dialog open={previewOpen} onOpenChange={setPreviewOpen}>
                <DialogContent className="max-h-[85vh] sm:max-w-[52rem]">
                    <DialogHeader>
                        <div className="flex items-center justify-between gap-2 pr-6">
                            <DialogTitle>Generated sing-box template</DialogTitle>
                            <Button variant="outline" size="sm" onClick={download}>
                                <Download className="mr-2 size-4" />
                                Download
                            </Button>
                        </div>
                    </DialogHeader>
                    <pre className="max-h-[60vh] overflow-auto rounded-md bg-muted p-3 text-xs">
                        {preview}
                    </pre>
                </DialogContent>
            </Dialog>
        </div>
    )
}

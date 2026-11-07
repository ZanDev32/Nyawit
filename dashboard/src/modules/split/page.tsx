import { Download, Eye, Plus, Save, X } from 'lucide-react'
import { useEffect, useState, type FC } from 'react'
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
    preset_enabled: false,
    cn_domains: [],
    cn_rule_sets: [],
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
    const [tab, setTab] = useState<'sites' | 'dns'>('sites')
    const [newDomain, setNewDomain] = useState('')
    const [bulk, setBulk] = useState(false)
    const [bulkText, setBulkText] = useState('')
    const [preview, setPreview] = useState<string | null>(null)
    const [previewOpen, setPreviewOpen] = useState(false)
    const [previewing, setPreviewing] = useState(false)

    useEffect(() => {
        if (!data) return
        setDraft(data)
        setBulkText(data.cn_domains.join('\n'))
    }, [data])

    if (isLoading && !data) return <Loading />

    const domains = draft.cn_domains
    const on = draft.preset_enabled

    const addDomain = () => {
        const value = newDomain.trim()
        if (!value || domains.includes(value)) return
        setDraft({ ...draft, cn_domains: [...domains, value] })
        setNewDomain('')
    }

    const removeDomain = (value: string) =>
        setDraft({ ...draft, cn_domains: domains.filter((item) => item !== value) })

    const toggleRuleSet = (tag: string) =>
        setDraft({
            ...draft,
            cn_rule_sets: draft.cn_rule_sets.includes(tag)
                ? draft.cn_rule_sets.filter((item) => item !== tag)
                : [...draft.cn_rule_sets, tag],
        })

    const save = () =>
        update.mutate({
            ...draft,
            enabled: true,
            cn_domains: bulk
                ? bulkText
                      .split('\n')
                      .map((d) => d.trim())
                      .filter(Boolean)
                : draft.cn_domains,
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

    return (
        <div className="flex w-full flex-col gap-4 pb-20">
            <div>
                <p className="max-w-2xl text-sm text-muted-foreground">
                    Choose what your device sends through the VPN. Chinese sites can
                    bypass it; everything else always goes through your subscription.
                </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex items-center gap-3 rounded-lg border p-3">
                    <span className="text-2xl">🇨🇳</span>
                    <div>
                        <p className="text-sm font-medium">Chinese sites</p>
                        <p className="text-xs text-muted-foreground">
                            {on ? 'Direct to the internet' : 'Through the VPN'}
                        </p>
                    </div>
                </div>
                <div className="flex items-center gap-3 rounded-lg border p-3">
                    <span className="text-2xl">🌐</span>
                    <div>
                        <p className="text-sm font-medium">Everything else</p>
                        <p className="text-xs text-muted-foreground">
                            Always through the VPN proxy
                        </p>
                    </div>
                </div>
            </div>

            <Card className={on ? 'border-primary/40' : ''}>
                <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4">
                    <div className="flex items-center gap-3">
                        <Badge variant={on ? 'default' : 'secondary'}>
                            {on ? 'On' : 'Off'}
                        </Badge>
                        <div>
                            <p className="font-medium">CN Direct preset</p>
                            <p className="text-xs text-muted-foreground">
                                Prebuilt: {domains.length} domains +{' '}
                                {draft.cn_rule_sets.length} lists. Editable, cannot be
                                deleted.
                            </p>
                        </div>
                    </div>
                    <label className="flex items-center gap-2">
                        <span className="text-sm text-muted-foreground">
                            {on ? 'Chinese sites go direct' : 'Chinese sites go through VPN'}
                        </span>
                        <Switch
                            checked={on}
                            onCheckedChange={(preset_enabled) =>
                                setDraft({ ...draft, preset_enabled })
                            }
                        />
                    </label>
                </CardContent>
            </Card>

            <div className="flex gap-1 rounded-lg border p-1">
                {(['sites', 'dns'] as const).map((name) => (
                    <button
                        key={name}
                        type="button"
                        onClick={() => setTab(name)}
                        className={`flex-1 rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                            tab === name
                                ? 'bg-accent text-foreground'
                                : 'text-muted-foreground hover:bg-accent/50'
                        }`}
                    >
                        {name === 'sites' ? 'Sites & lists' : 'DNS & advanced'}
                    </button>
                ))}
            </div>

            {tab === 'sites' ? (
                <div className="grid gap-4 lg:grid-cols-2">
                    <Card>
                        <CardHeader className="pb-2">
                            <div className="flex items-center justify-between">
                                <CardTitle className="text-base">Site lists</CardTitle>
                                <Badge variant="secondary">
                                    {draft.cn_rule_sets.length} selected
                                </Badge>
                            </div>
                        </CardHeader>
                        <CardContent className="flex flex-col gap-2">
                            {(options ?? []).map((option) => {
                                const checked = draft.cn_rule_sets.includes(option.tag)
                                return (
                                    <label
                                        key={option.tag}
                                        className="flex cursor-pointer items-center justify-between gap-3 rounded-md border p-2 text-sm hover:bg-accent/40"
                                    >
                                        <span>{option.label}</span>
                                        <input
                                            type="checkbox"
                                            className="size-4 accent-primary"
                                            checked={checked}
                                            onChange={() => toggleRuleSet(option.tag)}
                                        />
                                    </label>
                                )
                            })}
                            <p className="text-xs text-muted-foreground">
                                These lists already cover thousands of Chinese sites.
                            </p>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardHeader className="pb-2">
                            <div className="flex items-center justify-between">
                                <CardTitle className="text-base">Extra domains</CardTitle>
                                <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => setBulk(!bulk)}
                                >
                                    {bulk ? 'Chip editor' : 'Bulk edit'}
                                </Button>
                            </div>
                        </CardHeader>
                        <CardContent className="flex flex-col gap-3">
                            {bulk ? (
                                <textarea
                                    className="min-h-[16rem] w-full rounded-md border bg-background p-2 font-mono text-xs"
                                    value={bulkText}
                                    onChange={(event) => setBulkText(event.target.value)}
                                    placeholder={'example.cn\nschool.edu.cn'}
                                />
                            ) : (
                                <>
                                    <div className="flex flex-wrap gap-1.5">
                                        {domains.map((domain) => (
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
                                        {domains.length === 0 && (
                                            <p className="text-sm text-muted-foreground">
                                                No extra domains.
                                            </p>
                                        )}
                                    </div>
                                    <div className="flex gap-2">
                                        <Input
                                            value={newDomain}
                                            placeholder="add a domain, e.g. example.cn"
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
                        </CardContent>
                    </Card>
                </div>
            ) : (
                <div className="grid gap-4 lg:grid-cols-2">
                    <Card>
                        <CardHeader className="pb-2">
                            <CardTitle className="text-base">DNS</CardTitle>
                        </CardHeader>
                        <CardContent className="grid gap-3">
                            <div className="grid gap-1.5">
                                <Label htmlFor="dns-cn">
                                    Chinese resolver (used for CN sites)
                                </Label>
                                <Input
                                    id="dns-cn"
                                    value={draft.dns_cn}
                                    onChange={(event) =>
                                        setDraft({ ...draft, dns_cn: event.target.value })
                                    }
                                />
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="dns-remote">
                                    Remote resolver (default)
                                </Label>
                                <Input
                                    id="dns-remote"
                                    value={draft.dns_remote}
                                    onChange={(event) =>
                                        setDraft({
                                            ...draft,
                                            dns_remote: event.target.value,
                                        })
                                    }
                                />
                            </div>
                            <div className="grid gap-1.5">
                                <Label htmlFor="dns-local">Local resolver</Label>
                                <Input
                                    id="dns-local"
                                    value={draft.dns_local}
                                    onChange={(event) =>
                                        setDraft({
                                            ...draft,
                                            dns_local: event.target.value,
                                        })
                                    }
                                />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardHeader className="pb-2">
                            <CardTitle className="text-base">Routing</CardTitle>
                        </CardHeader>
                        <CardContent className="grid gap-3">
                            <div className="grid gap-1.5">
                                <Label htmlFor="strategy">Address strategy</Label>
                                <select
                                    id="strategy"
                                    className="h-9 rounded-md border bg-background px-2 text-sm"
                                    value={draft.dns_strategy}
                                    onChange={(event) =>
                                        setDraft({
                                            ...draft,
                                            dns_strategy: event.target.value,
                                        })
                                    }
                                >
                                    {STRATEGIES.map((value) => (
                                        <option key={value} value={value}>
                                            {value}
                                        </option>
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
                                        <option key={value} value={value}>
                                            {value}
                                        </option>
                                    ))}
                                </select>
                            </div>
                            <p className="text-xs text-muted-foreground">
                                Keep `proxy` unless you want the VPN to send traffic
                                direct by default.
                            </p>
                        </CardContent>
                    </Card>
                </div>
            )}

            <div className="sticky bottom-0 z-20 rounded-lg border bg-background/95 px-3 py-2 backdrop-blur">
                <div className="flex items-center justify-between gap-3">
                    <p className="text-xs text-muted-foreground">
                        {on
                            ? 'CN sites bypass the VPN.'
                            : 'All traffic goes through the VPN.'}{' '}
                        {update.isPending ? 'Saving…' : ''}
                    </p>
                    <div className="flex items-center gap-2">
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={showPreview}
                            disabled={previewing}
                        >
                            <Eye className="mr-2 size-4" />
                            Preview
                        </Button>
                        <Button size="sm" onClick={save} disabled={update.isPending}>
                            <Save className="mr-2 size-4" />
                            Save changes
                        </Button>
                    </div>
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

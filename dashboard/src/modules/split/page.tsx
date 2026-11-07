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

export const SplitPage: FC = () => {
    const { data, isLoading } = useSplitConfigQuery()
    const { data: options } = useSplitOptionsQuery()
    const update = useUpdateSplitConfigMutation()

    const [draft, setDraft] = useState<SplitSettings>(EMPTY)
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

    const toggleDomain = (value: string) =>
        setDraft({
            ...draft,
            cn_domains: draft.cn_domains.includes(value)
                ? draft.cn_domains.filter((item) => item !== value)
                : [...draft.cn_domains, value],
        })

    const toggleRuleSet = (tag: string) =>
        setDraft({
            ...draft,
            cn_rule_sets: draft.cn_rule_sets.includes(tag)
                ? draft.cn_rule_sets.filter((item) => item !== tag)
                : [...draft.cn_rule_sets, tag],
        })

    const addDomain = () => {
        const value = newDomain.trim()
        if (!value || draft.cn_domains.includes(value)) return
        setDraft({ ...draft, cn_domains: [...draft.cn_domains, value] })
        setNewDomain('')
    }

    const save = () =>
        update.mutate({
            ...draft,
            cn_domains: bulk ? bulkText.split('\n').map((d) => d.trim()).filter(Boolean) : draft.cn_domains,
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

    const active = draft.enabled && draft.preset_enabled
    const domains = bulk
        ? bulkText.split('\n').map((d) => d.trim()).filter(Boolean)
        : draft.cn_domains

    return (
        <div className="flex w-full flex-col gap-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                    <p className="max-w-2xl text-sm text-muted-foreground">
                        Decides what your device sends through the VPN. CN sites go
                        direct; everything else uses the proxy. Applied to the sing-box
                        subscription template.
                    </p>
                </div>
                <div className="flex items-center gap-2">
                    <Button variant="outline" size="sm" onClick={showPreview} disabled={previewing}>
                        <Eye className="mr-2 size-4" />
                        Preview
                    </Button>
                    <Button size="sm" onClick={save} disabled={update.isPending}>
                        <Save className="mr-2 size-4" />
                        Save
                    </Button>
                </div>
            </div>

            <Card
                className={
                    draft.preset_enabled ? 'border-primary/40' : 'border-dashed'
                }
            >
                <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex items-center gap-2">
                            <CardTitle className="text-lg">CN Direct preset</CardTitle>
                            <Badge variant={draft.preset_enabled ? 'default' : 'secondary'}>
                                {draft.preset_enabled ? 'On' : 'Off'}
                            </Badge>
                        </div>
                        <div className="flex items-center gap-4">
                            <label className="flex items-center gap-2 text-xs text-muted-foreground">
                                <Switch
                                    checked={draft.enabled}
                                    onCheckedChange={(enabled) =>
                                        setDraft({ ...draft, enabled })
                                    }
                                />
                                Split routing
                            </label>
                            <label className="flex items-center gap-2 text-sm font-medium">
                                <Switch
                                    checked={draft.preset_enabled}
                                    onCheckedChange={(preset_enabled) =>
                                        setDraft({ ...draft, preset_enabled })
                                    }
                                />
                                Preset on
                            </label>
                        </div>
                    </div>
                </CardHeader>
                <CardContent className="text-sm text-muted-foreground">
                    Prebuilt template: {domains.length} domain suffixes and{' '}
                    {draft.cn_rule_sets.length} rule-sets. Edit freely; the preset itself
                    cannot be deleted. {active
                        ? 'Matching traffic bypasses the proxy.'
                        : 'Currently off — all traffic uses the proxy.'}
                </CardContent>
            </Card>

            <div
                className={`grid gap-4 lg:grid-cols-2 ${
                    draft.preset_enabled ? "" : "opacity-70"
                }`}
            >
                <Card>
                    <CardHeader className="pb-2">
                        <div className="flex items-center justify-between">
                            <CardTitle className="text-base">Direct domains</CardTitle>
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
                                className="min-h-[18rem] w-full rounded-md border bg-background p-2 font-mono text-xs"
                                value={bulkText}
                                onChange={(event) => setBulkText(event.target.value)}
                                placeholder={'example.cn\nschool.edu.cn'}
                            />
                        ) : (
                            <>
                                <div className="flex flex-wrap gap-1.5">
                                    {draft.cn_domains.map((domain) => (
                                        <span
                                            key={domain}
                                            className="inline-flex items-center gap-1 rounded-full border bg-muted px-2 py-0.5 font-mono text-xs"
                                        >
                                            {domain}
                                            <button
                                                type="button"
                                                aria-label={`Remove ${domain}`}
                                                onClick={() => toggleDomain(domain)}
                                                className="text-muted-foreground hover:text-destructive"
                                            >
                                                <X className="size-3" />
                                            </button>
                                        </span>
                                    ))}
                                    {draft.cn_domains.length === 0 && (
                                        <p className="text-sm text-muted-foreground">
                                            No domains yet.
                                        </p>
                                    )}
                                </div>
                                <div className="flex gap-2">
                                    <Input
                                        value={newDomain}
                                        placeholder="add domain suffix, e.g. example.cn"
                                        onChange={(event) => setNewDomain(event.target.value)}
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

                <Card>
                    <CardHeader className="pb-2">
                        <CardTitle className="text-base">Direct rule-sets</CardTitle>
                    </CardHeader>
                    <CardContent className="flex flex-col gap-2">
                        {(options ?? []).map((option) => {
                            const checked = draft.cn_rule_sets.includes(option.tag)
                            return (
                                <label
                                    key={option.tag}
                                    className="flex items-center gap-3 rounded-md border p-2 text-sm hover:bg-accent/40"
                                >
                                    <input
                                        type="checkbox"
                                        className="size-4 accent-primary"
                                        checked={checked}
                                        onChange={() => toggleRuleSet(option.tag)}
                                    />
                                    <span className="flex-1">{option.label}</span>
                                    <code className="text-[10px] text-muted-foreground">
                                        {option.tag}
                                    </code>
                                </label>
                            )
                        })}
                        <p className="text-xs text-muted-foreground">
                            Rule-sets cover thousands of CN sites (geosite/geoip lists).
                        </p>
                    </CardContent>
                </Card>
            </div>

            <Card>
                <CardHeader className="pb-2">
                    <CardTitle className="text-base">DNS split</CardTitle>
                </CardHeader>
                <CardContent className="grid gap-3 md:grid-cols-3">
                    <div className="grid gap-1.5">
                        <Label htmlFor="dns-cn">CN resolver</Label>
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
                        <Label htmlFor="dns-strategy">Strategy</Label>
                        <Input
                            id="dns-strategy"
                            value={draft.dns_strategy}
                            onChange={(event) =>
                                setDraft({ ...draft, dns_strategy: event.target.value })
                            }
                        />
                    </div>
                    <div className="grid gap-1.5">
                        <Label htmlFor="split-final">Default outbound</Label>
                        <Input
                            id="split-final"
                            value={draft.final}
                            onChange={(event) =>
                                setDraft({ ...draft, final: event.target.value })
                            }
                        />
                    </div>
                </CardContent>
            </Card>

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

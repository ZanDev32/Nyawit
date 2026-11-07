import { Download, Eye, Save } from 'lucide-react'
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
    Textarea,
} from '@marzneshin/common/components'
import {
    fetchSplitPreview,
    useSplitConfigQuery,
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

const lines = (value: string) =>
    value
        .split(/[\n,]+/)
        .map((item) => item.trim())
        .filter(Boolean)

export const SplitPage: FC = () => {
    const { data, isLoading } = useSplitConfigQuery()
    const update = useUpdateSplitConfigMutation()
    const [draft, setDraft] = useState<SplitSettings>(EMPTY)
    const [domains, setDomains] = useState('')
    const [ruleSets, setRuleSets] = useState('')
    const [preview, setPreview] = useState<string | null>(null)
    const [previewOpen, setPreviewOpen] = useState(false)
    const [previewing, setPreviewing] = useState(false)

    useEffect(() => {
        if (!data) return
        setDraft(data)
        setDomains(data.cn_domains.join('\n'))
        setRuleSets(data.cn_rule_sets.join('\n'))
    }, [data])

    if (isLoading && !data) return <Loading />

    const save = () =>
        update.mutate({
            ...draft,
            cn_domains: lines(domains),
            cn_rule_sets: lines(ruleSets),
        })

    const showPreview = async () => {
        setPreviewing(true)
        try {
            const data = await fetchSplitPreview()
            setPreview(JSON.stringify(data, null, 2))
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
        <div className="flex w-full flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                    <p className="text-sm text-muted-foreground">
                        Prebuilt "CN Direct" template: toggle it on, edit the lists,
                        but it cannot be deleted. Everything else uses the proxy.
                        Applied to the sing-box subscription template.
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

            <Card>
                <CardHeader className="pb-2">
                    <div className="flex items-center justify-between gap-2">
                        <CardTitle className="text-lg">Split routing</CardTitle>
                        <div className="flex items-center gap-3">
                            <label className="flex items-center gap-2 text-xs text-muted-foreground">
                                <Switch
                                    checked={draft.enabled}
                                    onCheckedChange={(enabled) =>
                                        setDraft({ ...draft, enabled })
                                    }
                                />
                                Split on
                            </label>
                            <label className="flex items-center gap-2 text-xs text-muted-foreground">
                                <Switch
                                    checked={draft.preset_enabled}
                                    onCheckedChange={(preset_enabled) =>
                                        setDraft({ ...draft, preset_enabled })
                                    }
                                />
                                CN Direct preset
                            </label>
                        </div>
                    </div>
                </CardHeader>
                <CardContent className="grid gap-4 md:grid-cols-2">
                    <div className="grid gap-1.5">
                        <Label htmlFor="split-domains">
                            Direct domains (domain_suffix, one per line)
                        </Label>
                        <Textarea
                            id="split-domains"
                            rows={10}
                            className="font-mono text-xs"
                            value={domains}
                            onChange={(event) => setDomains(event.target.value)}
                            placeholder={'.cn\nedu.cn\nnjxzc.17gz.org'}
                        />
                        <p className="text-xs text-muted-foreground">
                            Matched suffixes bypass the proxy and use the local DNS.
                        </p>
                    </div>
                    <div className="grid gap-1.5">
                        <Label htmlFor="split-sets">
                            Direct rule-sets (one per line)
                        </Label>
                        <Textarea
                            id="split-sets"
                            rows={10}
                            className="font-mono text-xs"
                            value={ruleSets}
                            onChange={(event) => setRuleSets(event.target.value)}
                            placeholder={'geosite-cn\ngeoip-cn'}
                        />
                        <p className="text-xs text-muted-foreground">
                            Existing sing-box rule-set tags (must be defined in the
                            template).
                        </p>
                    </div>
                </CardContent>
            </Card>

            <Card>
                <CardHeader className="pb-2">
                    <CardTitle className="text-lg">DNS split</CardTitle>
                </CardHeader>
                <CardContent className="grid gap-3 md:grid-cols-2">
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
                    <div className="flex items-end">
                        <Badge variant="secondary">
                            {lines(domains).length} domains · {lines(ruleSets).length}{' '}
                            rule-sets
                        </Badge>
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

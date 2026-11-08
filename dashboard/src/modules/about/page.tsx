import type { FC } from 'react'
import {
    Badge,
    Card,
    CardContent,
    CardHeader,
    CardTitle,
} from '@marzneshin/common/components'

export const AboutPage: FC = () => (
    <div className="flex w-full max-w-3xl flex-col gap-4">
        <Card>
            <CardHeader className="pb-2">
                <div className="flex items-center gap-3">
                    <div className="flex size-10 items-center justify-center rounded-lg bg-gray-800 text-xl font-bold text-secondary dark:text-secondary-foreground">
                        N
                    </div>
                    <div>
                        <CardTitle className="text-xl">NyawitVPN</CardTitle>
                        <p className="text-sm text-muted-foreground">
                            Proxy management panel with exit routing, benchmarked
                            failover and client split presets.
                        </p>
                    </div>
                </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-muted-foreground">
                <p>
                    Exit Routing sends each service through the machine or a
                    benchmarked exit node. Client Split manages the sing-box
                    subscription presets for China, Iran and Russia.
                </p>
                <div className="flex flex-wrap gap-2">
                    <Badge variant="secondary">AGPL-3.0</Badge>
                    <Badge variant="secondary">Xray</Badge>
                    <Badge variant="secondary">sing-box 1.14</Badge>
                    <Badge variant="secondary">NyawitNode</Badge>
                </div>
            </CardContent>
        </Card>

        <Card>
            <CardHeader className="pb-2">
                <CardTitle className="text-base">Credits</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-sm text-muted-foreground">
                <p>
                    NyawitVPN runs on{' '}
                    <a
                        className="text-foreground underline"
                        href="https://github.com/ZanDev32/nyawitnode"
                        target="_blank"
                        rel="noreferrer"
                    >
                        NyawitNode
                    </a>{' '}
                    (a fork of marznode) and is built on{' '}
                    <a
                        className="text-foreground underline"
                        href="https://github.com/marzneshin/marzneshin"
                        target="_blank"
                        rel="noreferrer"
                    >
                        Marzneshin
                    </a>{' '}
                    and marznode by Mardin and Dawsh. Upstream design,
                    documentation and licensing credit belongs to them.
                </p>
                <p>
                    Repository:{' '}
                    <a
                        className="text-foreground underline"
                        href="https://github.com/ZanDev32/NyawitVPN"
                        target="_blank"
                        rel="noreferrer"
                    >
                        ZanDev32/NyawitVPN
                    </a>
                </p>
            </CardContent>
        </Card>
    </div>
)

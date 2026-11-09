import {
    geoContains,
    geoEquirectangular,
    geoPath,
    type GeoPermissibleObjects,
} from 'd3'
import { useMemo, type FC } from 'react'
import { useTranslation } from 'react-i18next'
import landRaw from './land.geojson?raw'
import type { ExitNode, ExitRoutingReport } from './api/routing.query'

const WIDTH = 960
const HEIGHT = 420
const PADDING = 12

const ONLINE = 'hsl(var(--primary))'
const OFFLINE = 'hsl(var(--destructive))'

const world = JSON.parse(landRaw) as unknown as GeoPermissibleObjects
const projection = geoEquirectangular().fitExtent(
    [
        [PADDING, PADDING],
        [WIDTH - PADDING, HEIGHT - PADDING],
    ],
    world,
)
const landPath = geoPath(projection)(world) ?? ''

// Aceternity-style dotted world: sample a grid and keep points on land.
const DOTS: [number, number][] = (() => {
    const points: [number, number][] = []
    const step = 2.8
    for (let lat = -56; lat <= 84; lat += step) {
        for (let lon = -180; lon <= 180; lon += step) {
            if (!geoContains(world, [lon, lat])) continue
            const point = projection([lon, lat])
            if (point) points.push([point[0], point[1]])
        }
    }
    return points
})()

const project = (
    lat: number | null,
    lon: number | null,
): [number, number] | null => {
    if (typeof lat !== 'number' || typeof lon !== 'number') return null
    const projected = projection([lon, lat])
    return projected ? [projected[0], projected[1]] : null
}

const arcPath = (from: [number, number], to: [number, number]) => {
    const dx = to[0] - from[0]
    const dy = to[1] - from[1]
    const dist = Math.hypot(dx, dy) || 1
    let px = -dy / dist
    let py = dx / dist
    if (py > 0) {
        px = -px
        py = -py
    }
    const lift = Math.min(58, dist * 0.18)
    const c1x = from[0] + dx * 0.3 + px * lift
    const c1y = from[1] + dy * 0.3 + py * lift
    const c2x = from[0] + dx * 0.7 + px * lift
    const c2y = from[1] + dy * 0.7 + py * lift
    return `M ${from[0]} ${from[1]} C ${c1x} ${c1y} ${c2x} ${c2y} ${to[0]} ${to[1]}`
}

type ActiveMarker = {
    node: ExitNode
    services: string[]
    at: [number, number]
    online: boolean
}

export const ExitWorldMap: FC<{ report: ExitRoutingReport }> = ({ report }) => {
    const { t } = useTranslation()
    const vps = project(report.vps.lat ?? null, report.vps.lon ?? null)

    const markers = useMemo(() => {
        const grouped = new Map<string, { node: ExitNode; services: string[] }>()
        for (const service of report.services) {
            const node = service.active
            if (!node) continue
            const existing = grouped.get(node.label)
            if (existing) existing.services.push(service.name)
            else grouped.set(node.label, { node, services: [service.name] })
        }
        return Array.from(grouped.values()).flatMap<ActiveMarker>(
            ({ node, services }) => {
                const at = project(node.lat, node.lon)
                if (!at) return []
                return [
                    {
                        node,
                        services,
                        at,
                        online:
                            node.online ||
                            Object.values(node.services).some(Boolean),
                    },
                ]
            },
        )
    }, [report.services])

    return (
        <svg
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            preserveAspectRatio="xMidYMid meet"
            className="h-auto w-full"
            role="img"
            aria-label={t('exit-routing.map-label', 'Exit routing map')}
        >
            <path d={landPath} fill="hsl(var(--muted))" fillOpacity={0.25} />

            <g fill="currentColor" className="text-muted-foreground">
                {DOTS.map(([x, y], index) => (
                    <circle key={index} cx={x} cy={y} r={0.9} fillOpacity={0.35} />
                ))}
            </g>

            {vps &&
                markers.map(({ node, services, at, online }) => {
                    const d = arcPath(vps, at)
                    const stroke = online ? ONLINE : OFFLINE
                    return (
                        <g key={`arc-${node.label}`}>
                            <path
                                d={d}
                                fill="none"
                                stroke={stroke}
                                strokeOpacity={0.12}
                                strokeWidth={4}
                                strokeLinecap="round"
                            />
                            <path
                                d={d}
                                fill="none"
                                stroke={stroke}
                                strokeOpacity={0.8}
                                strokeWidth={1.4}
                                strokeLinecap="round"
                                strokeDasharray="6 5"
                            >
                                <animate
                                    attributeName="stroke-dashoffset"
                                    from="0"
                                    to="-22"
                                    dur="1.5s"
                                    repeatCount="indefinite"
                                />
                                <title>{`${node.name || node.label}: ${services.join(', ')}`}</title>
                            </path>
                            <circle r={2.2} fill={stroke} fillOpacity={0.9}>
                                <animateMotion
                                    dur="4s"
                                    repeatCount="indefinite"
                                    path={d}
                                />
                            </circle>
                        </g>
                    )
                })}

            {markers.map(({ node, services, at, online }) => (
                <g key={`marker-${node.label}`}>
                    <title>{`${node.name || node.label} (${node.country}) — ${services.join(', ')}`}</title>
                    <circle
                        cx={at[0]}
                        cy={at[1]}
                        r={3.6}
                        fill={online ? ONLINE : OFFLINE}
                        stroke="hsl(var(--card))"
                        strokeWidth={1.5}
                    />
                </g>
            ))}

            {vps && (
                <g>
                    <title>
                        {`Gateway${report.vps.city ? ` (${report.vps.city})` : ''}`}
                    </title>
                    <circle
                        cx={vps[0]}
                        cy={vps[1]}
                        r={6}
                        fill="none"
                        stroke="hsl(var(--primary))"
                        strokeWidth={1.2}
                    >
                        <animate
                            attributeName="r"
                            values="4;11"
                            dur="2.2s"
                            repeatCount="indefinite"
                        />
                        <animate
                            attributeName="opacity"
                            values="0.7;0"
                            dur="2.2s"
                            repeatCount="indefinite"
                        />
                    </circle>
                    <circle
                        cx={vps[0]}
                        cy={vps[1]}
                        r={3}
                        fill="hsl(var(--primary))"
                    />
                    <text
                        x={vps[0] + 9}
                        y={vps[1] + 3}
                        fontSize={10}
                        fontWeight={600}
                        fill="hsl(var(--foreground))"
                    >
                        Gateway
                    </text>
                </g>
            )}
        </svg>
    )
}

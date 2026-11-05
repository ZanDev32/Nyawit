import { geoEquirectangular, geoPath, type GeoPermissibleObjects } from 'd3'
import { useMemo, type FC } from 'react'
import landRaw from './land.geojson?raw'
import type { ExitNode, ExitRoutingReport } from './api/routing.query'

const WIDTH = 960
const HEIGHT = 420
const PADDING = 10

const ONLINE = 'hsl(var(--success))'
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

const project = (lat: number | null, lon: number | null): [number, number] | null => {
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
    const lift = Math.min(64, dist * 0.2)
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
        return Array.from(grouped.values()).flatMap<ActiveMarker>(({ node, services }) => {
            const at = project(node.lat, node.lon)
            if (!at) return []
            return [
                {
                    node,
                    services,
                    at,
                    online: node.online || Object.values(node.services).some(Boolean),
                },
            ]
        })
    }, [report.services])

    return (
        <svg
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            preserveAspectRatio="xMidYMid meet"
            className="w-full h-auto"
            role="img"
            aria-label="Exit routing map"
        >
            <path
                d={landPath}
                fill="hsl(var(--muted))"
                stroke="hsl(var(--border))"
                strokeWidth={0.5}
            />

            {vps &&
                markers.map(({ node, services, at, online }) => (
                    <path
                        key={`arc-${node.label}`}
                        d={arcPath(vps, at)}
                        fill="none"
                        stroke={online ? ONLINE : OFFLINE}
                        strokeOpacity={0.12}
                        strokeWidth={5}
                        strokeLinecap="round"
                    >
                        <title>{`${node.label}: ${services.join(', ')}`}</title>
                    </path>
                ))}
            {vps &&
                markers.map(({ node, services, at, online }) => (
                    <path
                        key={`line-${node.label}`}
                        d={arcPath(vps, at)}
                        fill="none"
                        stroke={online ? ONLINE : OFFLINE}
                        strokeOpacity={0.65}
                        strokeWidth={1.3}
                        strokeLinecap="round"
                    >
                        <title>{`${node.label}: ${services.join(', ')}`}</title>
                    </path>
                ))}

            {markers.map(({ node, services, at, online }) => (
                <g key={node.label}>
                    <title>{`${node.label} (${node.country}) — ${services.join(', ')}`}</title>
                    <circle
                        cx={at[0]}
                        cy={at[1]}
                        r={4.5}
                        fill={online ? ONLINE : OFFLINE}
                        stroke="hsl(var(--card))"
                        strokeWidth={1.5}
                    />
                    <text
                        x={at[0] + 7}
                        y={at[1] + 3}
                        fontSize={9}
                        fill="hsl(var(--muted-foreground))"
                    >
                        {node.country}
                    </text>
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
                        r={7}
                        fill="none"
                        stroke="hsl(var(--primary))"
                        strokeWidth={1.5}
                    />
                    <circle cx={vps[0]} cy={vps[1]} r={3.5} fill="hsl(var(--primary))" />
                    <text
                        x={vps[0] + 10}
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

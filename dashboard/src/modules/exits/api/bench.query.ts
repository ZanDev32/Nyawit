import { useQuery } from '@tanstack/react-query'
import { fetch } from '@marzneshin/common/utils'
import { useAuth } from '@marzneshin/modules/auth'

export type ExitBenchResult = {
    label: string
    source: string
    server: string
    country: string | null
    latency_s: number | null
    checks: Record<string, number | null>
    verdict: string
}

export type ExitBenchReport = {
    generated: string | null
    report_path?: string | null
    targets: string[]
    results: ExitBenchResult[]
}

export type ExitBenchSettings = {
    enabled: boolean
    interval_hours: number
    last_run: string | null
    sources: string[]
    max_proposed: number
}

export type ExitTestResult = {
    server?: string | null
    url?: string | null
    status?: number | null
    latency_s?: number | null
    error?: string | null
}

export const ExitBenchQueryKey = 'exit-bench'

export const useExitBenchQuery = (refetchInterval = 60_000) =>
    useQuery({
        queryKey: [ExitBenchQueryKey],
        queryFn: () => fetch<ExitBenchReport>('/exits/report'),
        refetchInterval: refetchInterval > 0 ? refetchInterval : false,
    })

export const fetchExitSettings = () =>
    fetch<ExitBenchSettings>('/exits/settings')

export const saveExitSettings = (settings: ExitBenchSettings) =>
    fetch<ExitBenchSettings>('/exits/settings', { method: 'PUT', body: settings })

export const runExitBench = () =>
    fetch<{ started: boolean }>('/exits/refresh', { method: 'POST' })

export const testExitSite = (url: string) =>
    fetch<ExitTestResult>('/exits/test', { method: 'POST', body: { url } })

export const downloadExitReport = async () => {
    const token = useAuth.getState().getAuthToken()
    const response = await window.fetch('/api/exits/report/download', {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!response.ok) {
        throw new Error(`download failed: ${response.status}`)
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = 'exit-bench-latest.json'
    anchor.click()
    URL.revokeObjectURL(url)
}

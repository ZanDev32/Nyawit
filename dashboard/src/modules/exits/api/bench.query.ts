import { useQuery } from '@tanstack/react-query'
import { fetch } from '@marzneshin/common/utils'

export type ExitBenchResult = {
    label: string
    source: string
    server: string
    country: string | null
    chatgpt: number | null
    api: number | null
    gemini: number | null
    latency_s: number | null
    verdict: string
}

export type ExitBenchReport = {
    generated: string | null
    report_path?: string | null
    results: ExitBenchResult[]
}

export const ExitBenchQueryKey = 'exit-bench'

export const useExitBenchQuery = (refetchInterval = 60_000) =>
    useQuery({
        queryKey: [ExitBenchQueryKey],
        queryFn: () => fetch<ExitBenchReport>('/exits/bench'),
        refetchInterval: refetchInterval > 0 ? refetchInterval : false,
    })

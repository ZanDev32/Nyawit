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
    results: ExitBenchResult[]
}

export const ExitBenchQueryKey = 'exit-bench'

export const useExitBenchQuery = () =>
    useQuery({
        queryKey: [ExitBenchQueryKey],
        queryFn: () => fetch<ExitBenchReport>('/exits/bench'),
        refetchInterval: 60_000,
    })

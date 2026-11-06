import {
    type QueryClient,
    useMutation,
    useQuery,
    useQueryClient,
} from '@tanstack/react-query'
import { fetch } from '@marzneshin/common/utils'

export type SplitNode = {
    label: string
    name: string
    country: string
    city: string | null
    speed: number | null
    coverage: number
    online: boolean
}

export type SplitStatus = {
    enabled: boolean
    port: number
    running: boolean
    node: SplitNode | null
    verified_at: string | null
    exit_ip: string | null
    exit_country: string | null
    started_at: string | null
}

export type SplitUpdate = {
    enabled: boolean
    port: number
    node_label: string | null
}

export type SplitVerifyResult = {
    ok: boolean
    exit_ip: string | null
    country: string | null
    latency_s: number | null
    error: string | null
}

export type SplitLogs = {
    lines: string[]
}

export const SplitQueryKey = 'split'
export const SplitLogsQueryKey = 'split-logs'

const invalidateSplit = (queryClient: QueryClient) => {
    queryClient.invalidateQueries({ queryKey: [SplitQueryKey] })
    queryClient.invalidateQueries({ queryKey: [SplitLogsQueryKey] })
}

export const useSplitQuery = (refetchInterval = 15_000) =>
    useQuery({
        queryKey: [SplitQueryKey],
        queryFn: () => fetch<SplitStatus>('/split'),
        refetchInterval: refetchInterval > 0 ? refetchInterval : false,
    })

export const useUpdateSplitMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: (update: SplitUpdate) =>
            fetch<SplitStatus>('/split', { method: 'PUT', body: update }),
        onSuccess: () => invalidateSplit(queryClient),
    })
}

export const useStartSplitMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: () => fetch<SplitStatus>('/split/start', { method: 'POST' }),
        onSuccess: () => invalidateSplit(queryClient),
    })
}

export const useStopSplitMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: () => fetch<SplitStatus>('/split/stop', { method: 'POST' }),
        onSuccess: () => invalidateSplit(queryClient),
    })
}

export const useVerifySplitMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: () =>
            fetch<SplitVerifyResult>('/split/verify', { method: 'POST' }),
        onSuccess: () => invalidateSplit(queryClient),
    })
}

export const useSplitLogsQuery = (lines = 100, enabled = true) =>
    useQuery({
        queryKey: [SplitLogsQueryKey, lines],
        queryFn: () => fetch<SplitLogs>(`/split/logs?lines=${lines}`),
        enabled,
        refetchInterval: enabled ? 15_000 : false,
    })

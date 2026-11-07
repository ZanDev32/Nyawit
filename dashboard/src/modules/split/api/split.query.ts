import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fetch } from '@marzneshin/common/utils'

export type SplitSettings = {
    enabled: boolean
    preset_enabled: boolean
    cn_domains: string[]
    cn_rule_sets: string[]
    dns_cn: string
    dns_remote: string
    dns_local: string
    dns_strategy: string
    final: string
}

export const SplitQueryKey = 'split-config'

export const useSplitConfigQuery = () =>
    useQuery({
        queryKey: [SplitQueryKey],
        queryFn: () => fetch<SplitSettings>('/split/settings'),
    })

export const useUpdateSplitConfigMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: (settings: SplitSettings) =>
            fetch<SplitSettings>('/split/settings', { method: 'PUT', body: settings }),
        onSuccess: () => queryClient.invalidateQueries({ queryKey: [SplitQueryKey] }),
    })
}

export const fetchSplitPreview = () =>
    fetch<Record<string, unknown>>('/split/preview')


export type SplitOption = { tag: string; label: string }

export const useSplitOptionsQuery = () =>
    useQuery({
        queryKey: ['split-options'],
        queryFn: () => fetch<SplitOption[]>('/split/options'),
    })

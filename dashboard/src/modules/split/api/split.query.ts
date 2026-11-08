import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fetch } from '@marzneshin/common/utils'

export type SplitPreset = {
    enabled: boolean
    domains: string[]
    rule_sets: string[]
}

export type SplitSettings = {
    enabled: boolean
    presets: Record<string, SplitPreset>
    dns_cn: string
    dns_remote: string
    dns_local: string
    dns_strategy: string
    final: string
}

export type SplitRuleSet = { tag: string; region: string; label: string }
export type SplitRegion = { id: string; name: string; flag: string; rule_sets: string[] }
export type SplitOptions = { regions: SplitRegion[]; rule_sets: SplitRuleSet[] }

export const SplitQueryKey = 'split-settings'

export const useSplitConfigQuery = () =>
    useQuery({
        queryKey: [SplitQueryKey],
        queryFn: () => fetch<SplitSettings>('/split/settings'),
    })

export const useSplitOptionsQuery = () =>
    useQuery({
        queryKey: ['split-options'],
        queryFn: () => fetch<SplitOptions>('/split/options'),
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

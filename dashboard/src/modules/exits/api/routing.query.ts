import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { fetch } from '@nyawit/common/utils'

export type ExitNode = {
    label: string
    name: string
    server: string
    country: string
    google_country?: string | null
    city: string | null
    lat: number | null
    lon: number | null
    coverage: number
    speed: number | null
    online: boolean
    services: Record<string, boolean>
}

export type ExitService = {
    id: string
    name: string
    domains: string[]
    icon: string
    mode: 'oversee' | 'current'
    country?: string | null
    required_google_country?: string | null
    unsatisfiable?: boolean
    active: ExitNode | null
    backups: ExitNode[]
}

export type ExitVpsGeo = {
    ip?: string | null
    country?: string | null
    city?: string | null
    lat?: number | null
    lon?: number | null
    ts?: number | null
}

export type ExitRoutingReport = {
    updated: string | null
    last_full: string | null
    vps: ExitVpsGeo
    services: ExitService[]
    nodes: ExitNode[]
}

export type ExitSettings = {
    enabled: boolean
    interval_hours: number
    health_minutes: number
    last_run: string | null
    sources: string[]
    max_proposed: number
    backups_per_service: number
}

export const ExitRoutingQueryKey = 'exit-routing'
export const ExitSettingsQueryKey = 'exit-settings'

export const useExitRoutingQuery = (refetchInterval = 30_000) =>
    useQuery({
        queryKey: [ExitRoutingQueryKey],
        queryFn: () => fetch<ExitRoutingReport>('/exits/routing'),
        refetchInterval: refetchInterval > 0 ? refetchInterval : false,
    })

export const useExitSettingsQuery = () =>
    useQuery({
        queryKey: [ExitSettingsQueryKey],
        queryFn: () => fetch<ExitSettings>('/exits/settings'),
    })

export const useUpdateExitSettingsMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: (settings: ExitSettings) =>
            fetch<ExitSettings>('/exits/settings', { method: 'PUT', body: settings }),
        onSuccess: () =>
            queryClient.invalidateQueries({ queryKey: [ExitSettingsQueryKey] }),
    })
}

export const useRunExitRoutingMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: () => fetch<{ started: boolean }>('/exits/refresh', { method: 'POST' }),
        onSuccess: () =>
            queryClient.invalidateQueries({ queryKey: [ExitRoutingQueryKey] }),
    })
}

export const useRefreshExitNodeMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: (label: string) =>
            fetch<ExitNode>(`/exits/nodes/${encodeURIComponent(label)}/refresh`, {
                method: 'POST',
            }),
        onSuccess: () =>
            queryClient.invalidateQueries({ queryKey: [ExitRoutingQueryKey] }),
    })
}


export const useSetServiceActiveMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: ({ serviceId, label }: { serviceId: string; label: string }) =>
            fetch<ExitRoutingReport>(
                `/exits/services/${encodeURIComponent(serviceId)}/active`,
                { method: 'PUT', body: { label } },
            ),
        onSuccess: (report) =>
            queryClient.setQueryData([ExitRoutingQueryKey], report),
    })
}


export const useAddExitServiceMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: (body: { name: string; url: string; domains: string[]; icon?: string }) =>
            fetch<ExitService>('/exits/services', { method: 'POST', body }),
        onSuccess: () =>
            queryClient.invalidateQueries({ queryKey: [ExitRoutingQueryKey] }),
    })
}


export const useSetServiceModeMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: ({ serviceId, mode }: { serviceId: string; mode: string }) =>
            fetch<ExitRoutingReport>(
                `/exits/services/${encodeURIComponent(serviceId)}/mode`,
                { method: 'PUT', body: { mode } },
            ),
        onSuccess: () =>
            queryClient.invalidateQueries({ queryKey: [ExitRoutingQueryKey] }),
    })
}


export const useSetServiceCountryMutation = () => {
    const queryClient = useQueryClient()
    return useMutation({
        mutationFn: ({
            serviceId,
            country,
        }: {
            serviceId: string
            country: string | null
        }) =>
            fetch<ExitRoutingReport>(
                `/exits/services/${encodeURIComponent(serviceId)}/country`,
                { method: 'PUT', body: { country } },
            ),
        onSuccess: (report) =>
            queryClient.setQueryData([ExitRoutingQueryKey], report),
    })
}

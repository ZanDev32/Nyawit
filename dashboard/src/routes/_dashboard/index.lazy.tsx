import { createLazyFileRoute } from "@tanstack/react-router";
import { Card, CardContent, Page, Skeleton } from "@marzneshin/common/components";
import { UsersStatsWidget, UsersStatsDefault, useUsersStatsQuery } from "@marzneshin/modules/users";
import { TotalTrafficsDefault, TotalTrafficsWidget, useTotalTrafficQuery } from "@marzneshin/features/total-traffic-widget";
import { useFromNowInterval, type ChartDateInterval } from "@marzneshin/libs/stats-charts";
import { format as formatByte } from "@chbphone55/pretty-bytes";
import { Activity, Gauge, UserCheck, UsersIcon, type LucideIcon } from "lucide-react";
import { useState, type FC, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

interface MetricCardProps {
    label: string;
    value: ReactNode;
    icon: LucideIcon;
    loading?: boolean;
    context?: string;
}

const MetricCard: FC<MetricCardProps> = ({ label, value, icon: Icon, loading, context }) => (
    <Card>
        <CardContent className="flex min-h-[120px] flex-col justify-between p-5">
            <div className="flex items-center justify-between gap-3">
                <span className="text-xs text-muted-foreground">{label}</span>
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-secondary text-secondary-foreground">
                    <Icon aria-hidden="true" className="h-5 w-5" />
                </span>
            </div>
            <div className="mt-4 space-y-1">
                {loading ? (
                    <Skeleton className="h-8 w-24" />
                ) : (
                    <div className="numeric text-2xl font-semibold leading-8">{value}</div>
                )}
                {context && <div className="text-xs text-muted-foreground">{context}</div>}
            </div>
        </CardContent>
    </Card>
);

export const DashboardPage: FC = () => {
    const { t, i18n } = useTranslation();
    const [timeRange, setTimeRange] = useState("1d");
    const { start, end } = useFromNowInterval(timeRange as ChartDateInterval);
    const trafficQuery = useTotalTrafficQuery({ start, end });
    const usersQuery = useUsersStatsQuery();
    const traffic = trafficQuery.data ?? TotalTrafficsDefault;
    const users = usersQuery.data ?? UsersStatsDefault;
    const [trafficAmount, trafficMetric] = formatByte(traffic.total);
    const numberFormat = new Intl.NumberFormat(i18n.language || "en");

    return (
        <Page
            title={t("home")}
            description={t("page.home.description", "Operational summary for traffic, users, and current activity.")}
            className="flex flex-col gap-6"
        >
            <section aria-label={t("page.home.metrics-label", "Operational metrics")} className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
                <MetricCard
                    label={t("page.home.metrics.total-traffic", "Total traffic")}
                    value={trafficQuery.isError ? "—" : `${trafficAmount} ${trafficMetric}`}
                    icon={Gauge}
                    loading={trafficQuery.isPending}
                    context={timeRange.toUpperCase()}
                />
                <MetricCard
                    label={t("page.home.metrics.total-users", "Total users")}
                    value={usersQuery.isError ? "—" : numberFormat.format(users.total)}
                    icon={UsersIcon}
                    loading={usersQuery.isPending}
                />
                <MetricCard
                    label={t("page.home.metrics.online-now", "Online now")}
                    value={usersQuery.isError ? "—" : numberFormat.format(users.online)}
                    icon={Activity}
                    loading={usersQuery.isPending}
                />
                <MetricCard
                    label={t("page.home.metrics.active-users", "Active users")}
                    value={usersQuery.isError ? "—" : numberFormat.format(users.active)}
                    icon={UserCheck}
                    loading={usersQuery.isPending}
                />
            </section>
            <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
                <div className={usersQuery.isSuccess && users.total !== 0 ? "min-w-0 lg:col-span-8" : "min-w-0 lg:col-span-12"}>
                    <TotalTrafficsWidget
                        data={traffic}
                        isPending={trafficQuery.isPending}
                        timeRange={timeRange}
                        setTimeRange={setTimeRange}
                    />
                </div>
                {usersQuery.isSuccess && users.total !== 0 && (
                    <div className="min-w-0 lg:col-span-4">
                        <UsersStatsWidget {...users} />
                    </div>
                )}
            </section>
        </Page>
    );
};

export const Route = createLazyFileRoute("/_dashboard/")({
    component: () => <DashboardPage />,
});

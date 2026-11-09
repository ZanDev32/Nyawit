import { FC } from 'react';
import { UsersIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import {
    SectionWidget,
    ChartConfig,
    ChartContainer,
    ChartTooltip,
    ChartTooltipContent,
    ChartLegend,
    ChartLegendContent,
} from "@marzneshin/common/components";
import { Label, Pie, PieChart } from "recharts"

const chartConfig = {
    active: {
        label: "Active",
        color: "hsl(var(--chart-2))",
    },
    online: {
        label: "Online",
        color: "hsl(var(--chart-1))",
    },
    expired: {
        label: "Expired",
        color: "hsl(var(--chart-3))",
    },
    onHold: {
        label: "On Hold",
        color: "hsl(var(--chart-4))",
    },
    limited: {
        label: "Limited",
        color: "hsl(var(--chart-5))",
    },
} satisfies ChartConfig;

interface UsersStatsProps {
    limited: number;
    active: number;
    expired: number;
    on_hold: number;
    online: number;
    total: number;
}

export const UsersStatsWidget: FC<UsersStatsProps> = ({ total, limited, active, expired, on_hold, online }) => {
    const { t } = useTranslation();

    const stats = [
        { type: "limited", total: limited, fill: "var(--color-limited)" },
        { type: "active", total: active, fill: "var(--color-active)" },
        { type: "expired", total: expired, fill: "var(--color-expired)" },
        { type: "onHold", total: on_hold, fill: "var(--color-onHold)" },
        { type: "online", total: online, fill: "var(--color-online)" },
    ]

    return (
        <SectionWidget
            title={<> <UsersIcon className="h-5 w-5" /> {t('users')} </>}
            description={t('page.home.users-stats.desc')}
            className="h-full"
        >
            <ChartContainer
                config={chartConfig}
                className="mx-auto aspect-square min-h-[240px] w-full md:min-h-[280px]"
            >
                <PieChart>
                    <ChartTooltip
                        cursor={false}
                        content={<ChartTooltipContent hideLabel />}
                    />
                    <Pie
                        data={stats}
                        dataKey="total"
                        nameKey="type"
                        innerRadius={60}
                        strokeWidth={5}
                    >
                        <Label
                            content={({ viewBox }) => {
                                if (viewBox && "cx" in viewBox && "cy" in viewBox) {
                                    return (
                                        <text
                                            x={viewBox.cx}
                                            y={viewBox.cy}
                                            textAnchor="middle"
                                            dominantBaseline="middle"
                                        >
                                            <tspan
                                                x={viewBox.cx}
                                                y={viewBox.cy}
                                                className="fill-foreground text-3xl font-bold"
                                            >
                                                {total || 0}
                                            </tspan>
                                            <tspan
                                                x={viewBox.cx}
                                                y={(viewBox.cy || 0) + 24}
                                                className="fill-muted-foreground"
                                            >
                                                {t('users')}
                                            </tspan>
                                        </text>
                                    )
                                }
                            }}
                        />
                    </Pie>
                    <ChartLegend className="flex -translate-y-2 flex-wrap gap-2 [&>*]:basis-1/5 [&>*]:justify-center text-md" content={<ChartLegendContent />} />
                </PieChart>
            </ChartContainer>
        </SectionWidget>
    );
};


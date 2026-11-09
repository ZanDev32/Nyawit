import { type Dispatch, type FC, type SetStateAction } from "react";
import { useTranslation } from "react-i18next";
import {
    Awaiting,
    ChartConfig,
    ChartContainer,
    ChartTooltip,
    ChartTooltipContent,
    SectionWidget,
} from "@marzneshin/common/components";
import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";
import { format as formatByte } from "@chbphone55/pretty-bytes";
import { UsageGraphSkeleton } from "./components";
import type { TotalTrafficsResponse } from "./api";
import {
    ChartDateInterval,
    SelectDateView,
    dateXAxisTicks,
    useTransformDateUsageData,
} from "@marzneshin/libs/stats-charts";

const chartConfig = {
    traffic: {
        label: "Traffic",
        color: "hsl(var(--chart-1))",
    },
} satisfies ChartConfig;

interface TotalTrafficsWidgetProps {
    data: TotalTrafficsResponse;
    isPending: boolean;
    timeRange: string;
    setTimeRange: Dispatch<SetStateAction<string>>;
}

export const TotalTrafficsWidget: FC<TotalTrafficsWidgetProps> = ({
    data,
    isPending,
    timeRange,
    setTimeRange,
}) => {
    const { t } = useTranslation();
    const chartData = useTransformDateUsageData(data.usages);

    return (
        <Awaiting
            isFetching={isPending}
            Skeleton={<UsageGraphSkeleton />}
            Component={
                <SectionWidget
                    title={t("page.home.total-traffics.title")}
                    description={t("page.home.total-traffics.desc")}
                    options={<SelectDateView timeRange={timeRange} setTimeRange={setTimeRange} />}
                    className="min-w-0"
                >
                    <ChartContainer
                        config={chartConfig}
                        className="h-[256px] w-full md:h-[320px]"
                    >
                        <BarChart accessibilityLayer data={chartData} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                            <CartesianGrid vertical={false} strokeDasharray="3 3" />
                            <YAxis
                                tickLine={false}
                                axisLine={false}
                                tickMargin={8}
                                width={72}
                                tickFormatter={(value) => {
                                    const [amount, metric] = formatByte(value);
                                    return `${amount} ${metric}`;
                                }}
                            />
                            <XAxis
                                dataKey="datetime"
                                tickLine={false}
                                axisLine={false}
                                tickMargin={8}
                                tickFormatter={(value) => dateXAxisTicks(value, timeRange as ChartDateInterval)}
                            />
                            <ChartTooltip
                                cursor={{ fill: "hsl(var(--accent))", opacity: 0.45 }}
                                content={<ChartTooltipContent />}
                            />
                            <Bar dataKey="traffic" fill="var(--color-traffic)" radius={[4, 4, 0, 0]} />
                        </BarChart>
                    </ChartContainer>
                </SectionWidget>
            }
        />
    );
};

export { TotalTrafficsDefault, useTotalTrafficQuery } from "./api";

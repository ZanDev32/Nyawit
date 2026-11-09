import i18n from "@marzneshin/features/i18n";
import { ChartDateInterval } from "../types";

export const dateXAxisTicks = (value: string, timeRange: ChartDateInterval) => {
    const date = new Date(value);
    const locale = i18n.language || "en";
    const format = {
        "90d": { day: "numeric", month: "short" },
        "30d": { day: "numeric", month: "short" },
        "7d": { day: "numeric", hour: "numeric" },
        "1d": { minute: "numeric", hour: "numeric" },
    }[timeRange as ChartDateInterval] as Intl.DateTimeFormatOptions;

    return timeRange === "1d"
        ? date.toLocaleTimeString(locale, format)
        : date.toLocaleDateString(locale, format);
};

import { Page } from "@marzneshin/common/components";
import { SplitPage as SplitDashboard } from "@marzneshin/modules/split";
import { SudoRoute } from "@marzneshin/libs/sudo-routes";
import { createLazyFileRoute } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";

export const SplitPage = () => {
    const { t } = useTranslation();
    return (
        <Page
            title={t("split")}
            description={t("page.split.description", "Choose regional traffic that bypasses the VPN; everything else stays on the subscription route.")}
        >
            <SplitDashboard />
        </Page>
    );
};

export const Route = createLazyFileRoute("/_dashboard/split")({
    component: () => (
        <SudoRoute>
            <SplitPage />
        </SudoRoute>
    ),
});

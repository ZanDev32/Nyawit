import { AlertCard, Loading, Page } from "@marzneshin/common/components";
import { SudoRoute } from "@marzneshin/libs/sudo-routes";
import { NodesTable } from "@marzneshin/modules/nodes";
import { Link, Outlet, createLazyFileRoute } from "@tanstack/react-router";
import { Suspense, type FC } from "react";
import { useTranslation } from "react-i18next";

export const NodesPage: FC = () => {
    const { t } = useTranslation();
    return (
        <Page
            title={t("nodes")}
            description={t("page.nodes.description", "Monitor node health, usage, and connection configuration.")}
            className="flex flex-col gap-4"
        >
            <AlertCard
                title={t("page.nodes.certificate-alert.title")}
                desc={
                    <>
                        {t("page.nodes.certificate-alert.desc")}
                        <Link className="m-1 font-semibold text-primary" to="/settings">
                            {t("page.nodes.certificate-alert.click")}
                        </Link>
                    </>
                }
            />
            <NodesTable />
            <Suspense fallback={<Loading />}>
                <Outlet />
            </Suspense>
        </Page>
    );
};

export const Route = createLazyFileRoute("/_dashboard/nodes")({
    component: () => (
        <SudoRoute>
            <NodesPage />
        </SudoRoute>
    ),
});

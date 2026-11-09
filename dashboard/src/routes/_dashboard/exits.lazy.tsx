import { ExitsPage as ExitsDashboard } from "@marzneshin/modules/exits";
import { SudoRoute } from "@marzneshin/libs/sudo-routes";
import { createLazyFileRoute } from "@tanstack/react-router";

export const ExitsPage = () => <ExitsDashboard />;

export const Route = createLazyFileRoute("/_dashboard/exits")({
    component: () => (
        <SudoRoute>
            <ExitsPage />
        </SudoRoute>
    ),
});

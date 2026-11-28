import { ExitsPage as ExitsDashboard } from "@nyawit/modules/exits";
import { SudoRoute } from "@nyawit/libs/sudo-routes";
import { createLazyFileRoute } from "@tanstack/react-router";

export const ExitsPage = () => <ExitsDashboard />;

export const Route = createLazyFileRoute("/_dashboard/exits")({
    component: () => (
        <SudoRoute>
            <ExitsPage />
        </SudoRoute>
    ),
});

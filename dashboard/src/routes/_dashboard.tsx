import {
    Header,
    HeaderLogo,
    HeaderMenu,
    Loading,
    ResizableHandle,
    ResizablePanel,
    ResizablePanelGroup,
    Toaster,
} from "@nyawit/common/components";
import { useAuth } from "@nyawit/modules/auth";
import { DashboardSidebar, ToggleButton } from "@nyawit/features/sidebar";
import { usePanelToggle } from "@nyawit/features/sidebar/use-panel-toggle";
import { useScreenBreakpoint } from "@nyawit/common/hooks/use-screen-breakpoint";
import { cn } from "@nyawit/common/utils";
import { Suspense } from "react";
import { useTranslation } from "react-i18next";
import { Link, Outlet, createFileRoute, redirect } from "@tanstack/react-router";
import { CommandBox } from "@nyawit/features/search-command";
import { DashboardBottomMenu } from "@nyawit/features/bottom-menu";

export const DashboardLayout = () => {
    const { t } = useTranslation();
    const isDesktop = useScreenBreakpoint("lg");
    const isRail = useScreenBreakpoint("md") && !isDesktop;
    const { collapsed, panelRef, setCollapsed, toggleCollapse } = usePanelToggle(isDesktop);
    const { isSudo } = useAuth();

    const workspace = (
        <main id="main-content" className="min-w-0 flex-1 overflow-hidden bg-background pb-16 md:pb-0">
            <Suspense fallback={<Loading />}>
                <Outlet />
            </Suspense>
        </main>
    );

    return (
        <div className="flex h-dvh w-screen flex-col overflow-hidden bg-background">
            <Header
                start={
                    <>
                        <Link to="/" aria-label={t("navigation.home-label", "Nyawit home")} className="flex items-center gap-2 md:hidden">
                            <HeaderLogo />
                            <span className="text-base font-semibold">Nyawit</span>
                        </Link>
                        {isDesktop && <ToggleButton collapsed={collapsed} onToggle={toggleCollapse} />}
                    </>
                }
                center={<CommandBox />}
                end={<HeaderMenu />}
            />
            <div className="flex min-h-0 flex-1 overflow-hidden">
                {isRail && (
                    <div className="w-[72px] shrink-0 border-r border-sidebar-border bg-sidebar">
                        <DashboardSidebar collapsed setCollapsed={setCollapsed} />
                    </div>
                )}
                {isDesktop ? (
                    <ResizablePanelGroup direction="horizontal" className="flex h-full w-full">
                        <ResizablePanel
                            collapsible
                            collapsedSize={5}
                            onCollapse={() => setCollapsed(true)}
                            onExpand={() => setCollapsed(false)}
                            minSize={15}
                            defaultSize={18}
                            maxSize={26}
                            ref={panelRef}
                            className={cn("min-w-[72px] bg-sidebar", collapsed && "max-w-[72px]")}
                        >
                            <DashboardSidebar collapsed={collapsed} setCollapsed={setCollapsed} />
                        </ResizablePanel>
                        <ResizableHandle withHandle className="w-px bg-border hover:bg-ring" />
                        <ResizablePanel className="flex min-w-0 flex-col">
                            {workspace}
                        </ResizablePanel>
                    </ResizablePanelGroup>
                ) : (
                    !isRail && workspace
                )}
                {isRail && workspace}
            </div>
            {!isRail && !isDesktop && <DashboardBottomMenu variant={isSudo() ? "sudo-admin" : "admin"} />}
            <Toaster position="top-center" />
        </div>
    );
};

export const Route = createFileRoute("/_dashboard")({
    component: () => <DashboardLayout />,
    beforeLoad: async () => {
        const loggedIn = await useAuth.getState().isLoggedIn();
        if (!loggedIn) {
            throw redirect({ to: "/login" });
        }
    },
});

import { HeaderLogo } from "@marzneshin/common/components";
import { useIsCurrentRoute } from "@marzneshin/common/hooks";
import { cn } from "@marzneshin/common/utils";
import { VersionIndicator } from "@marzneshin/features/version-indicator";
import { useAuth } from "@marzneshin/modules/auth";
import { Link } from "@tanstack/react-router";
import type { FC } from "react";
import { useTranslation } from "react-i18next";
import { sidebarItems, sidebarItemsNonSudoAdmin } from "./items";

interface DashboardSidebarProps {
    collapsed: boolean;
    setCollapsed: (state: boolean) => void;
    open?: boolean;
    setOpen?: (state: boolean) => void;
}

const itemKey = (to: string) => (to === "/" ? "home" : to.slice(1));

export const DashboardSidebar: FC<DashboardSidebarProps> = ({
    collapsed,
    setOpen,
}) => {
    const { isSudo } = useAuth();
    const { isCurrentRouteActive } = useIsCurrentRoute();
    const { t } = useTranslation();
    const groups = isSudo() ? sidebarItems : sidebarItemsNonSudoAdmin;

    return (
        <aside className="flex h-full min-h-0 flex-col overflow-hidden bg-sidebar text-sidebar-foreground">
            <div className={cn("flex h-14 shrink-0 items-center border-b border-sidebar-border px-4 md:h-16", collapsed && "justify-center px-2")}>
                <Link to="/" aria-label={t("navigation.home-label", "NyawitVPN home")} className="flex min-w-0 items-center gap-2 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                    <HeaderLogo />
                    {!collapsed && <span className="truncate text-base font-semibold">NyawitVPN</span>}
                </Link>
            </div>
            <nav aria-label={t("navigation.primary", "Primary navigation")} className="min-h-0 flex-1 overflow-y-auto px-3 py-4">
                {Object.entries(groups).map(([group, items]) => (
                    <div key={group} className="mb-5 last:mb-0">
                        {!collapsed && (
                            <div className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-sidebar-muted">
                                {t(`navigation.groups.${group.toLowerCase()}`, group)}
                            </div>
                        )}
                        <ul className="space-y-1">
                            {items.map((item) => {
                                const active = isCurrentRouteActive(item.to);
                                const label = t(itemKey(item.to), item.title);
                                return (
                                    <li key={item.to}>
                                        <Link
                                            to={item.to}
                                            aria-label={label}
                                            title={collapsed ? label : undefined}
                                            onClick={() => setOpen?.(false)}
                                            className={cn(
                                                "relative flex h-11 items-center gap-2 rounded-lg px-3 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                                                collapsed && "h-11 w-11 justify-center px-0 mx-auto",
                                                active
                                                    ? "bg-sidebar-active text-sidebar-active-foreground before:absolute before:inset-y-2 before:left-0 before:w-[3px] before:rounded-full before:bg-primary"
                                                    : "text-sidebar-muted hover:bg-sidebar-active hover:text-sidebar-foreground",
                                            )}
                                        >
                                            <span aria-hidden="true" className="[&_svg]:h-5 [&_svg]:w-5">{item.icon}</span>
                                            {!collapsed && <span className="truncate">{label}</span>}
                                        </Link>
                                    </li>
                                );
                            })}
                        </ul>
                    </div>
                ))}
            </nav>
            <div className={cn("border-t border-sidebar-border p-3", collapsed && "hidden")}>
                <VersionIndicator />
            </div>
        </aside>
    );
};

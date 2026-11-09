import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@marzneshin/common/components";
import { useIsCurrentRoute } from "@marzneshin/common/hooks";
import { cn } from "@marzneshin/common/utils";
import { sidebarItems, sidebarItemsNonSudoAdmin } from "@marzneshin/features/sidebar/items";
import { Link } from "@tanstack/react-router";
import { MoreHorizontal } from "lucide-react";
import { useState, type FC, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

type MenuItem = { title: string; to: string; icon: ReactNode };
type Props = { variant: "sudo-admin" | "admin" };

const itemKey = (to: string) => (to === "/" ? "home" : to.slice(1));

const flatten = (groups: Record<string, MenuItem[]>) => Object.values(groups).flat();

export const DashboardBottomMenu: FC<Props> = ({ variant }) => {
    const [open, setOpen] = useState(false);
    const { isCurrentRouteActive } = useIsCurrentRoute();
    const { t } = useTranslation();
    const allItems = flatten(variant === "sudo-admin" ? sidebarItems : sidebarItemsNonSudoAdmin);
    const primaryRoutes = variant === "sudo-admin" ? ["/", "/users", "/exits"] : ["/", "/users"];
    const primary = primaryRoutes.map((route) => allItems.find((item) => item.to === route)).filter(Boolean) as MenuItem[];
    const overflow = allItems.filter((item) => !primaryRoutes.includes(item.to));
    const moreActive = overflow.some((item) => isCurrentRouteActive(item.to));

    const renderLink = (item: MenuItem, compact = true) => {
        const active = isCurrentRouteActive(item.to);
        const label = t(itemKey(item.to), item.title);
        return (
            <Link
                key={item.to}
                to={item.to}
                aria-label={label}
                onClick={() => setOpen(false)}
                className={cn(
                    compact
                        ? "flex h-full min-w-0 flex-1 flex-col items-center justify-center gap-1 px-1 text-[11px] font-semibold"
                        : "flex h-12 items-center gap-3 rounded-lg px-3 text-sm font-semibold",
                    active ? "text-primary" : "text-muted-foreground hover:text-foreground",
                    !compact && active && "bg-accent text-foreground",
                    !compact && "hover:bg-accent",
                )}
            >
                <span aria-hidden="true" className="[&_svg]:h-5 [&_svg]:w-5">{item.icon}</span>
                <span className="truncate">{label}</span>
            </Link>
        );
    };

    return (
        <nav aria-label={t("navigation.mobile", "Mobile navigation")} className="fixed inset-x-0 bottom-0 z-40 h-16 border-t bg-card pb-[env(safe-area-inset-bottom)] md:hidden">
            <div className="grid h-16 grid-flow-col">
                {primary.map((item) => renderLink(item))}
                <Sheet open={open} onOpenChange={setOpen}>
                    <SheetTrigger asChild>
                        <button
                            type="button"
                            aria-label={t("navigation.more", "More")}
                            className={cn(
                                "flex h-full min-w-0 flex-col items-center justify-center gap-1 px-1 text-[11px] font-semibold",
                                moreActive ? "text-primary" : "text-muted-foreground hover:text-foreground",
                            )}
                        >
                            <MoreHorizontal aria-hidden="true" className="h-5 w-5" />
                            <span>{t("navigation.more", "More")}</span>
                        </button>
                    </SheetTrigger>
                    <SheetContent side="bottom" className="max-h-[70dvh] overflow-y-auto p-0 pb-[env(safe-area-inset-bottom)]">
                        <SheetHeader className="border-b p-4 text-left">
                            <SheetTitle>{t("navigation.more", "More")}</SheetTitle>
                        </SheetHeader>
                        <div className="grid gap-1 p-3">
                            {overflow.map((item) => renderLink(item, false))}
                        </div>
                    </SheetContent>
                </Sheet>
            </div>
        </nav>
    );
};

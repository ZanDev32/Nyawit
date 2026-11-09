import type { FC, ButtonHTMLAttributes } from "react";
import { SearchIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { cn } from "@marzneshin/common/utils";

export const SearchBox: FC<ButtonHTMLAttributes<HTMLButtonElement>> = ({ className, ...props }) => {
    const { t } = useTranslation();

    return (
        <button
            type="button"
            className={cn(
                "hidden h-10 w-full max-w-[480px] items-center justify-between rounded-md border bg-background px-3 text-sm text-muted-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring md:flex",
                className,
            )}
            {...props}
        >
            <span className="flex items-center gap-2">
                <SearchIcon aria-hidden="true" className="h-4 w-4" />
                <span>{t("search.label", "Search")}</span>
            </span>
            <kbd className="pointer-events-none hidden h-5 items-center gap-1 rounded border bg-secondary px-1.5 font-code text-[10px] font-semibold text-muted-foreground md:inline-flex">
                CTRL K
            </kbd>
        </button>
    );
};

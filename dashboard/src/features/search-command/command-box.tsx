import { useEffect, useState } from "react";
import { SearchIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import {
    CommandDialog,
    CommandEmpty,
    CommandInput,
    CommandList,
    ScrollArea,
} from "@marzneshin/common/components";
import { SearchBox } from "./search-box";
import { useAuth } from "@marzneshin/modules/auth";
import { CommandItems } from "./command-items";
import { commandItems } from "./commands";

export function CommandBox() {
    const [open, setOpen] = useState(false);
    const { isSudo } = useAuth();
    const { t } = useTranslation();

    useEffect(() => {
        const down = (e: KeyboardEvent) => {
            if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
                e.preventDefault();
                setOpen((open) => !open);
            }
        };
        document.addEventListener("keydown", down);
        return () => document.removeEventListener("keydown", down);
    }, []);

    return (
        <>
            <SearchBox onClick={() => setOpen(true)} />
            <button
                type="button"
                aria-label={t("search.open", "Search commands")}
                onClick={() => setOpen(true)}
                className="flex h-10 w-10 items-center justify-center rounded-md border bg-background text-muted-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring md:hidden"
            >
                <SearchIcon aria-hidden="true" className="h-4 w-4" />
            </button>
            <CommandDialog open={open} onOpenChange={setOpen}>
                <CommandInput
                    placeholder={t("search.placeholder", "Type a command or search...")}
                    className="m-1 border-none ring-0 focus:ring-0"
                />
                <ScrollArea className="max-h-100">
                    <CommandList>
                        <CommandEmpty>{t("search.no-results", "No results found.")}</CommandEmpty>
                        <CommandItems items={commandItems} isSudo={isSudo} setOpen={setOpen} />
                    </CommandList>
                </ScrollArea>
            </CommandDialog>
        </>
    );
}

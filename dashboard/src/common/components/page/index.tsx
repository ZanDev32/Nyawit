import { FC, PropsWithChildren, HTMLAttributes, ReactNode } from "react";
import { ScrollArea } from "@marzneshin/common/components";
import { cn } from "@marzneshin/common/utils";

interface PageProps {
    title: ReactNode;
    description?: ReactNode;
    actions?: ReactNode;
    content?: ReactNode;
    footer?: ReactNode;
}

export const Page: FC<PageProps & PropsWithChildren & HTMLAttributes<HTMLDivElement>> = ({
    footer,
    content,
    children,
    title,
    description,
    actions,
    className,
}) => {
    return (
        <ScrollArea className="h-full w-full overflow-auto">
            <div className="mx-auto flex min-h-full w-full max-w-[1600px] flex-col p-4 md:p-6 xl:p-8">
                <header className="mb-6 flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
                    <div className="min-w-0 space-y-1">
                        <h1 className="text-2xl font-semibold leading-8 tracking-tight">
                            {title}
                        </h1>
                        {description && (
                            <p className="max-w-3xl text-sm leading-5 text-muted-foreground">
                                {description}
                            </p>
                        )}
                    </div>
                    {actions && (
                        <div className="flex shrink-0 flex-wrap items-center gap-2">
                            {actions}
                        </div>
                    )}
                </header>
                <div className={cn("flex w-full min-w-0 max-w-full flex-1", className)}>
                    {content || children}
                </div>
                {footer && <footer className="mt-6">{footer}</footer>}
            </div>
        </ScrollArea>
    );
};

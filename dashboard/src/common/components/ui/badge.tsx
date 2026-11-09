import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@marzneshin/common/utils";

const badgeVariants = cva(
    "inline-flex h-6 items-center gap-1.5 rounded-full border border-transparent px-2 text-xs font-semibold leading-4 transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2",
    {
        variants: {
            variant: {
                default: "bg-status-info-bg text-status-info-fg",
                secondary: "bg-status-neutral-bg text-status-neutral-fg",
                destructive: "bg-status-danger-bg text-status-danger-fg",
                royal: "bg-status-info-bg text-status-info-fg",
                positive: "bg-status-success-bg text-status-success-fg",
                disabled: "bg-status-neutral-bg text-status-neutral-fg",
                warning: "bg-status-warning-bg text-status-warning-fg",
                outline: "border-border bg-card text-foreground",
            },
        },
        defaultVariants: {
            variant: "default",
        },
    },
);

export interface BadgeProps
    extends React.HTMLAttributes<HTMLDivElement>,
        VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
    return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

type BadgeVariantKeys =
    | "default"
    | "secondary"
    | "destructive"
    | "royal"
    | "positive"
    | "disabled"
    | "warning"
    | "outline";

export { Badge, badgeVariants, type BadgeVariantKeys };

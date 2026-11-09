import { Alert, AlertDescription, AlertTitle } from "@marzneshin/common/components"
import { cn } from "@marzneshin/common/utils";

interface FormErrorProps {
    className?: string;
    title: string;
    desc: string;
}

export const FormError = ({ className, title, desc }: FormErrorProps) => {
    return (
        <Alert variant='destructive' className={cn(className, "p-3")}>
            <AlertTitle className="text-sm font-semibold">{title}</AlertTitle>
            <AlertDescription>{desc}</AlertDescription>
        </Alert>
    )
}

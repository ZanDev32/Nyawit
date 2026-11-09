import {
    Card,
    CardContent,
    CardDescription,
    CardFooter,
    CardHeader,
    CardTitle,
} from '@marzneshin/common/components';
import type { FC, PropsWithChildren } from 'react';

export interface SectionWidgetProps {
    title: any;
    description: any;
    content?: any;
    footer?: any;
    options?: any;
    className?: string;
}

export const SectionWidget: FC<SectionWidgetProps & PropsWithChildren> = ({
    options, footer, content, children, title, description, className
}) => {
    return (
        <Card className={className}>
            <CardHeader className="flex flex-col items-stretch space-y-0 border-b p-0 md:flex-row md:items-center">
                <div className="flex flex-1 flex-col justify-center gap-1 px-5 py-5 md:px-6">
                    <CardTitle className="flex flex-row justify-start items-center gap-3">
                        {title}
                    </CardTitle>
                    <CardDescription>
                        {description}
                    </CardDescription>
                </div>
                {options &&
                    <div className="flex items-center justify-end gap-2 px-5 pb-5 md:px-6 md:py-5">
                        {options}
                    </div>
                }
            </CardHeader>
            <CardContent className="flex min-w-0 justify-center p-5 md:p-6">
                {content || children}
            </CardContent>
            {footer && <CardFooter className="flex w-full justify-center border-t p-4"> {footer} </CardFooter>}
        </Card>
    )
}

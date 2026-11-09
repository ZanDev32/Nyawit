import type { FC, ReactNode } from "react";

interface HeaderProps {
    start?: ReactNode;
    center?: ReactNode;
    end?: ReactNode;
}

export const Header: FC<HeaderProps> = ({ start, center, end }) => (
    <header className="sticky top-0 z-40 h-14 shrink-0 border-b bg-card md:h-16">
        <div className="grid h-full grid-cols-[auto_1fr_auto] items-center gap-3 px-4 md:gap-4 md:px-6">
            <div className="flex min-w-0 items-center gap-2">{start}</div>
            <div className="flex min-w-0 justify-center">{center}</div>
            <div className="flex items-center justify-end gap-2">{end}</div>
        </div>
    </header>
);

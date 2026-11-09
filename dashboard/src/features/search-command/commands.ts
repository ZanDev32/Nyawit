import {
    ActivityIcon,
    BoxIcon,
    HomeIcon,
    InfoIcon,
    LucideIcon,
    ServerIcon,
    ServerCogIcon,
    SettingsIcon,
    ShieldIcon,
    SplitIcon,
    UsersIcon,
} from "lucide-react";

export interface CommandItemConfig {
    icon: LucideIcon;
    label: string;
    path: string;
    sudo: boolean;
}

export interface CommandGroupConfig {
    group: string;
    items: CommandItemConfig[];
}

export const commandItems: CommandGroupConfig[] = [
    {
        group: "Pages",
        items: [
            {
                icon: HomeIcon,
                label: "home",
                path: "/",
                sudo: false,
            },
            {
                icon: UsersIcon,
                label: "users",
                path: "/users",
                sudo: false,
            },
            {
                icon: ServerIcon,
                label: "services",
                path: "/services",
                sudo: true,
            },
            {
                icon: BoxIcon,
                label: "nodes",
                path: "/nodes",
                sudo: true,
            },
            {
                icon: ActivityIcon,
                label: "exits",
                path: "/exits",
                sudo: true,
            },
            {
                icon: SplitIcon,
                label: "split",
                path: "/split",
                sudo: true,
            },
            {
                icon: ServerCogIcon,
                label: "hosts",
                path: "/hosts",
                sudo: true,
            },
            {
                icon: ShieldIcon,
                label: "admins",
                path: "/admins",
                sudo: true,
            },
        ],
    },
    {
        group: "Actions",
        items: [
            {
                icon: UsersIcon,
                label: "page.users.dialogs.creation.title",
                path: "/users/create",
                sudo: false,
            },
            {
                icon: ServerIcon,
                label: "page.services.dialogs.creation.title",
                path: "/services/create",
                sudo: true,
            },
            {
                icon: BoxIcon,
                label: "page.nodes.dialogs.creation.title",
                path: "/nodes/create",
                sudo: true,
            },
            {
                icon: ShieldIcon,
                label: "page.admins.dialogs.creation.title",
                path: "/admins/create",
                sudo: true,
            },
        ],
    },
    {
        group: "Settings",
        items: [
            {
                icon: SettingsIcon,
                label: "settings",
                path: "/settings",
                sudo: true,
            },
            {
                icon: InfoIcon,
                label: "about",
                path: "/about",
                sudo: false,
            },
        ],
    },
];

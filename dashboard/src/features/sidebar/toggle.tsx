import { Button } from "@marzneshin/common/components";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { FC } from "react";
import { useTranslation } from "react-i18next";

interface ToggleButtonProps {
    collapsed: boolean;
    onToggle: () => void;
}

export const ToggleButton: FC<ToggleButtonProps> = ({ collapsed, onToggle }) => {
    const Icon = collapsed ? PanelLeftOpen : PanelLeftClose;
    const { t } = useTranslation();

    return (
        <Button
            type="button"
            variant="outline"
            size="icon"
            aria-label={collapsed ? t("navigation.expand", "Expand navigation") : t("navigation.collapse", "Collapse navigation")}
            onClick={onToggle}
        >
            <Icon aria-hidden="true" className="h-4 w-4" />
        </Button>
    );
};

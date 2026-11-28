import { type FC } from "react";
import { BooleanPill } from "@nyawit/common/components";
import { useTranslation } from "react-i18next";
import { AdminProp } from "@nyawit/modules/admins";

export const AdminEnabledPill: FC<AdminProp> = ({ admin }) => {
    const { t } = useTranslation();
    return (
        <BooleanPill
            active={admin.enabled}
            activeLabel={t('enabled')}
            inactiveLabel={t('disabled')}
        />
    )
}
